"""Business-only authorizations. Every dispatch rechecks the site, actor, scope and exact visual input."""

import base64
import hmac
import secrets
import sqlite3
import time

from core.common import Problem, digest, now, require, utc
from pilot import advice_api, switch_policy, vault
from pilot import advice_model as model
from pilot import inspection_media as media
from pilot import inspection_risk as risk
from pilot import inspection_store as store
from pilot.business_orders import allowed, fields, get, sheet, uuid_text, valid

MANAGER = {"manage", "approve"}
COMMANDS = {"inspect-policy", "inspect-send", "inspect-review", "inspect-cancel"}
TTL = 600
QUEUE_LIMIT = 8


def binding(repo):
    return digest([repo.data["install"], repo.data["active"], repo.enterprise])


def enabled(policy, cfg, repo):
    return policy["enabled"] and policy["scope"] == cfg[0] and policy["binding"] == binding(repo)


def available(repo):
    return (
        not repo.stopped.is_set()
        and not repo.data.get("protection")
        and not repo.data.get("last_error")
        and not switch_policy.suspended(repo.env, "service")
        and not switch_policy.suspended(repo.env, "exports")
        and advice_api.allowed(repo)
    )


def manager(rights):
    return MANAGER <= rights


def authorize(repo, rights):
    allowed(manager(rights) or "risk" in rights)
    require(getattr(repo, "site", None) and getattr(repo, "meter", None), 409, "INSPECT_HOST")


def actor_ok(repo, cfg, name, revision):
    allowed(cfg[1] and cfg[2].get(name) == revision)
    row = next((u for u in repo.env.accounts.directory() if u["username"] == name), None)
    allowed(
        row
        and row["revision"] == revision
        and row["enabled"]
        and not row["must_change"]
        and not row["locked_until"]
        and (not row["expires_at"] or row["expires_at"] > utc(now()))
        and manager(set(row["permissions"]))
    )


def budget(repo, daily, enforce=False):
    try:
        meter = repo.meter
        total = meter.summary()
        cfg = model.settings()
        limit = min(daily, cfg["limit"])
        if enforce:
            require(cfg["enabled"], 409, "AI_DISABLED")
            require(not total["blocked"], 429, "AI_COST")
            require(total["today"] < limit, 429, "AI_BUDGET")
        alerts = []
        if not cfg["enabled"]:
            alerts.append("AI_DISABLED")
        if not total["currency"]:
            alerts.append("UNPRICED")
        if total["blocked"] or total["warning"]:
            alerts.append("AI_COST" if total["blocked"] else "COST_WARNING")
        if total["today"] * 5 >= limit * 4:
            alerts.append("AI_BUDGET" if total["today"] >= limit else "CALL_WARNING")
        if total["failures"]:
            alerts.append("CALL_FAILURE")
        if total["unknown"] and total["currency"]:
            alerts.append("UNSETTLED")
        with meter.connection() as db:
            row = db.execute(
                """select count(*),coalesce(sum(total),0),sum(fee),coalesce(sum(state='FAILED'),0)
                from calls where id like 'business:%' and substr(day,1,7)=?""",
                (total["day"][:7],),
            ).fetchone()
        return dict(
            **total,
            limit=limit,
            site_limit=cfg["limit"],
            alerts=alerts,
            business=dict(calls=row[0], tokens=row[1], fee=row[2], failed=row[3]),
        )
    except sqlite3.Error as exc:
        raise Problem(503, "INSPECT_LEDGER") from exc


def order(c, ref, claim, version):
    valid(
        type(ref) is str
        and sheet.identifier(ref) == ref
        and type(claim) is str
        and (not claim or sheet.identifier(claim) == claim)
        and type(version) is int
    )
    doc = get(c, ref, version)
    require(not claim or claim in doc["claims"], 404, "BIZ_MISSING")
    info = vault.policy(c, ref) or {}
    require(not info.get("closed"), 410, "VAULT_EXPIRED")
    return doc, info


def read(c, repo, user, rights, cfg, q):
    authorize(repo, rights)
    policy = store.policy(c)
    active = enabled(policy, cfg, repo)
    output = dict(
        enabled=active,
        revision=policy["seq"],
        available=available(repo),
        jobs=[],
        inbox=[],
        model=model.MODEL,
        effort=model.EFFORT,
        can_manage=manager(rights),
    )
    if manager(rights):
        from pilot.business_api import policy as access

        output.update(
            owner=access(repo.env, user, cfg)["owner"],
            daily=policy["daily"],
            spend=budget(repo, policy["daily"]),
        )
        if repo.inspection_fault.is_set():
            output["spend"]["alerts"].append("INSPECT_WORKER")
    if not q:
        if policy["seq"]:
            output["inbox"] = [
                dict(ref=ref, claim=claim, status=status, at=utc(stamp), job=job)
                for ref, claim, status, stamp, job in c.execute("""
                 select j.ref,j.claim,e.state,j.stamp,j.id::text from ship_inspection.inspection_job j
                 join ship_business.biz_order o on o.ref=j.ref and o.revision=j.version
                 cross join lateral (select state from ship_inspection.inspection_event
                  where job=j.id order by seq desc limit 1) e
                 where e.state in ('QUEUED','SENDING','DONE','INTERRUPTED','FAILED','WITHHELD')
                 order by j.stamp desc limit 50""")
            ]
        return output
    fields(q, "ref claim revision")
    doc, info = order(c, q["ref"], q["claim"], sheet.integer(q["revision"], 1, 999999999))
    output["available"] &= not (info.get("frozen") or info.get("request") or doc["state"] == "CANCELLED")
    if policy["seq"]:
        for body, stamp in c.execute(
            """select payload,stamp from ship_inspection.inspection_job
                       where ref=%s and claim=%s order by stamp desc limit 30""",
            (q["ref"], q["claim"]),
        ):
            t = body["permit"]
            events = store.history(c, body["job"])
            last = events[-1]
            stale = (
                t["revision"] != doc["revision"]
                or t["scope"] != cfg[0]
                or t["policy"] != policy["seq"]
                or t["vault"] != info.get("version", 0)
                or t["binding"] != binding(repo)
            )
            outcome = next((e["result"] for e in events if e["state"] == "DONE"), None)
            output["jobs"].append(
                dict(
                    job=body["job"],
                    actor=body["actor"],
                    at=utc(stamp),
                    status=last["state"],
                    issue=last.get("issue"),
                    revision=t["revision"],
                    stale=stale,
                    views=t["views"],
                    result=outcome,
                    review=last.get("review"),
                    reviewer=last["actor"] if last["state"] == "REVIEWED" else None,
                    can_review="risk" in rights
                    and user["username"] != body["actor"]
                    and not stale
                    and active
                    and output["available"]
                    and last["state"] == "DONE",
                )
            )
    return output


def scope(c, repo, cfg, ref, claim, revision):
    p = store.policy(c)
    require(enabled(p, cfg, repo), 409, "INSPECT_OFF")
    doc, info = order(c, ref, claim, revision)
    require(
        available(repo)
        and not info.get("frozen")
        and not info.get("request")
        and doc["state"] != "CANCELLED",
        409,
        "BIZ_HOLD",
    )
    return doc, dict(
        ref=ref,
        claim=claim,
        revision=revision,
        scope=cfg[0],
        policy=p["seq"],
        binding=binding(repo),
        vault=info.get("version", 0),
        prompt=risk.VERSION,
        model=model.MODEL,
        effort=model.EFFORT,
    )


def check_scope(c, repo, cfg, t):
    doc, current = scope(c, repo, cfg, t["ref"], t["claim"], t["revision"])
    require(all(t[k] == v for k, v in current.items()), 409, "INSPECT_CHANGED")
    return doc


def render(repo, c, doc, claim, selection):
    require(repo.inspection_slot.acquire(blocking=False), 429, "INSPECT_BUSY")
    try:
        return media.render(c, doc, claim, selection)
    finally:
        repo.inspection_slot.release()


def previews(images):
    return [base64.b64encode(i).decode("ascii") for i in images]


def signature(repo, t):
    return hmac.digest(repo.inspection_key, digest(t).encode(), "sha256").hex()


def review_key(repo, user, body, expires):
    # A self-contained, short-lived receipt for this job and this reader only.
    return signature(
        repo,
        dict(
            purpose="review",
            job=body["job"],
            basis=body["basis"],
            actor=user["username"],
            account=user["revision"],
            expires=expires,
        ),
    )


def preview(c, repo, user, rights, cfg, b, reopen):
    authorize(repo, rights)
    if reopen:
        fields(b, "job ref claim revision")
        body, events = store.load(c, uuid_text(b["job"]))
        t = body["permit"]
        owner_scope(t, b)
        require(events[-1]["state"] in ("DONE", "REVIEWED"), 409, "INSPECT_CHANGED")
        doc = check_scope(c, repo, cfg, t)
        photos, views = render(repo, c, doc, b["claim"], t["selection"])
        require(views == t["views"], 409, "BIZ_DIGEST")
        expires = int(time.time()) + TTL
        return dict(images=previews(photos), expires=expires, receipt=review_key(repo, user, body, expires))
    allowed(manager(rights))
    fields(b, "ref claim revision selection")
    doc, t = scope(c, repo, cfg, b["ref"], b["claim"], b["revision"])
    actor_ok(repo, cfg, user["username"], user["revision"])
    photos, views = render(repo, c, doc, b["claim"], b["selection"])
    t.update(
        selection=b["selection"],
        views=views,
        actor=user["username"],
        account=user["revision"],
        expires=int(time.time()) + TTL,
        nonce=secrets.token_hex(16),
    )
    return dict(images=previews(photos), permit=t, signature=signature(repo, t))


def owner_scope(t, b):
    require(
        type(b["revision"]) is int and all(t[k] == b[k] for k in ("ref", "claim", "revision")),
        409,
        "INSPECT_CHANGED",
    )


def command(c, repo, user, rights, cfg, op, b, cmd):
    authorize(repo, rights)
    name = user["username"]
    if op == "inspect-policy":
        from pilot.business_api import policy as access

        allowed(access(repo.env, user, cfg)["owner"])
        fields(b, "revision enabled daily")
        valid(
            type(b["revision"]) is int
            and type(b["enabled"]) is bool
            and type(b["daily"]) is int
            and 1 <= b["daily"] <= 200
        )
        require(store.policy(c)["seq"] == b["revision"], 409, "INSPECT_CHANGED")
        if b["enabled"]:
            valid(b["daily"] <= model.settings()["limit"])
        return store.configure(c, name, cmd, cfg, b["enabled"], b["daily"], binding(repo))
    if op == "inspect-send":
        allowed(manager(rights))
        fields(b, "ref claim revision permit signature confirm privacy")
        require(b["confirm"] is True and b["privacy"] is True, 422, "AI_CONSENT")
        t = b["permit"]
        require(
            type(t) is dict
            and type(b["signature"]) is str
            and secrets.compare_digest(b["signature"], signature(repo, t)),
            409,
            "AI_PREVIEW",
        )
        owner_scope(t, b)
        allowed(t["actor"] == name and t["account"] == user["revision"])
        require(t["expires"] > time.time(), 409, "INSPECT_EXPIRED")
        check_scope(c, repo, cfg, t)
        require(not repo.inspection_fault.is_set(), 503, "INSPECT_WORKER")
        budget(repo, store.policy(c)["daily"], True)
        # A lost HTTP response never authorizes a second charge, even with another command ID.
        basis = digest(
            [t[k] for k in ("ref", "claim", "revision", "policy", "vault", "prompt", "binding")]
            + [sorted(digest(v) for v in t["views"])]
        )
        previous = c.execute(
            """select j.id::text,j.scope,e.state from ship_inspection.inspection_job j
            cross join lateral (select state from ship_inspection.inspection_event where job=j.id
            order by seq desc limit 1) e where j.ref=%s and j.claim=%s and j.version=%s
            and (e.state in ('QUEUED','SENDING') or
                 (j.scope=%s and e.state in ('DONE','REVIEWED'))) limit 1""",
            (t["ref"], t["claim"], t["revision"], basis),
        ).fetchone()
        require(not previous, 409, "INSPECT_DUPLICATE")
        require(len(store.active(c)) < QUEUE_LIMIT, 429, "INSPECT_BUSY")
        store.insert(c, dict(job=cmd, permit=t, actor=name, basis=basis, consent=utc(now()), privacy=True))
        return dict(job=cmd)
    fields(
        b,
        "ref claim revision job decision note expires receipt"
        if op == "inspect-review"
        else "ref claim revision job",
    )
    job = uuid_text(b["job"])
    body, events = store.load(c, job)
    t = body["permit"]
    owner_scope(t, b)
    if op == "inspect-cancel":
        allowed(manager(rights))
        require(events[-1]["state"] == "QUEUED", 409, "INSPECT_SENT")
        store.record(c, job, "CANCELLED", name, command=cmd)
    else:
        allowed("risk" in rights and name != body["actor"])
        check_scope(c, repo, cfg, t)
        expiry = b["expires"]
        require(
            type(expiry) is int
            and expiry > time.time()
            and type(b["receipt"]) is str
            and secrets.compare_digest(b["receipt"], review_key(repo, user, body, expiry)),
            409,
            "INSPECT_VIEW",
        )
        valid(b["decision"] in ("AGREE", "DISAGREE", "MORE_EVIDENCE"))
        note = sheet.text(b["note"], 500)
        store.record(c, job, "REVIEWED", name, command=cmd, review=dict(decision=b["decision"], note=note))
    return dict(job=job)
