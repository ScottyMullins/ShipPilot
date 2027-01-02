"""Enterprise original ledger and reversible migration. No physical deletion on a request thread."""

import hashlib
import shutil
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from core.common import Problem, require
from pilot import object_store as objects, persist_archive as archive
from pilot.trade_schema import layout

TABLES = ("vault_store", "vault_asset", "vault_case", "vault_event")
DDL = """
create schema ship_media_store;
revoke all on schema ship_media_store from public;
create table ship_media_store.vault_store (
 version int primary key check(version=1), script text not null, layout text not null,
 site text not null, namespace text not null, orders bigint not null check(orders>=0)
);
create table ship_media_store.vault_asset(
 id text primary key, ref text not null,
 status text not null check(status in ('queued','stored','retiring','removed')),
 legacy boolean not null, attempts int not null default 0, retry_at timestamptz not null default now(),
 error text not null default '', created timestamptz not null default now(), changed timestamptz not null default now()
);
create index vault_jobs on ship_media_store.vault_asset(retry_at,id) where status in ('queued','retiring');
create index vault_refs on ship_media_store.vault_asset(ref);
create table ship_media_store.vault_case(
 ref text primary key, frozen boolean not null default false,
 reason text not null default '', request jsonb, closed boolean not null default false, version int not null default 0
);
create table ship_media_store.vault_event(
 id uuid primary key, ref text not null, action text not null, operator text not null,
 detail jsonb not null, at timestamptz not null default clock_timestamp()
);
create index vault_history on ship_media_store.vault_event(ref,at desc);
"""
SCRIPT = hashlib.sha256(DDL.encode()).hexdigest()
MIB = 1024**2


def exists(c):
    return c.execute("select to_regnamespace('ship_media_store') is not null").fetchone()[0]


def audit(c, ref, action, user, **details):
    c.execute(
        "insert into ship_media_store.vault_event(id,ref,action,operator,detail) values(%s,%s,%s,%s,%s)",
        (uuid4(), ref, action, user, Jsonb(details)),
    )


def create(c, *, blank=False):
    c.execute(DDL)
    if blank:
        return
    store = objects.bound(c)
    objects.check(store)
    cfg = store.cfg
    c.execute(
        "insert into ship_media_store.vault_store values(1,%s,%s,%s,%s,(select count(*) from ship_business.biz_order))",
        (SCRIPT, layout(c, "ship_media_store"), cfg["site"], cfg["namespace"]),
    )
    c.execute("""insert into ship_media_store.vault_asset(id,ref,status,legacy)
                 select id,ref,'queued',true from ship_business.biz_upload where sealed""")
    audit(c, "", "enabled", "operator", backend=cfg["kind"], days=cfg["days"])


def reconcile(c):
    store = objects.bound(c)
    objects.check(store)
    row = c.execute("select script,layout,site,namespace from ship_media_store.vault_store").fetchall()
    objects.check(row == [(SCRIPT, layout(c, "ship_media_store"), store.cfg["site"], store.cfg["namespace"])])
    objects.check(
        c.execute(
            "select orders=(select count(*) from ship_business.biz_order) from ship_media_store.vault_store"
        ).fetchone()
        == (True,)
    )
    invalid = c.execute("""select 1 from ship_business.biz_upload u
        left join ship_media_store.vault_asset a on a.id=u.id
        left join ship_media_store.vault_case k on k.ref=u.ref
        where u.sealed is distinct from (a.id is not null)
           or u.ref<>a.ref or (a.status in ('removed','retiring') and
             (a.legacy or not coalesce(k.closed,false) or k.frozen))
           or (a.status='stored' and exists(select 1 from ship_business.biz_part p where p.upload=u.id))
        limit 1""").fetchone()
    objects.check(not invalid)
    objects.check(
        not c.execute("""select 1 from ship_media_store.vault_asset a
        left join ship_business.biz_upload u on u.id=a.id where u.id is null
        union all select 1 from ship_media_store.vault_case k
        left join ship_business.biz_order o on o.ref=k.ref where o.ref is null limit 1""").fetchone()
    )


def enable(repo, cfg):
    """Call under the exclusive site lock after taking a verified backup."""
    from pilot.business_store import exists as business_exists

    objects.check(repo.enterprise and cfg["site"] == repo.enterprise["site_id"])
    folder = repo.generations / repo.data["active"]
    policy = folder / "objects.bin"
    objects.validate(cfg)
    internal_path = (folder / "objects").resolve()
    recovered = False
    if cfg["kind"] != "s3":
        from pathlib import Path

        root = Path(cfg["path"])
        recovered = (
            root == internal_path
            and policy.exists()
            and archive.read(policy, repo.key, "vault/1").get("path") == "@generation"
        )
        if not recovered:
            for other in (repo.home, repo.base):
                objects.check(not root.is_relative_to(other) and not other.is_relative_to(root))
    with psycopg.connect(repo.env.owner) as c:
        objects.check(business_exists(c))
        old = objects.bound(c)
        if exists(c):
            reconcile(c)
            objects.check(all(old.cfg[k] == cfg[k] for k in cfg if k not in ("quota", "reserve", "days")))
            audit(c, "", "policy", "operator", days=cfg["days"], quota=cfg["quota"], reserve=cfg["reserve"])
            c.execute(
                "update ship_media_store.vault_case set request=null,version=version+1 where request is not null"
            )
            archive.store(policy, repo.key, "vault/1", dict(cfg, path="@generation") if recovered else cfg)
            old.cfg.update(cfg)
        else:
            objects.check(not policy.exists() and old is None)
            store = objects.Store(cfg, repo.key)
            store.prepare()
            objects.attach(c, store)
            archive.store(policy, repo.key, "vault/1", cfg)
            create(c)
        repo.change()
    repo.vault_active = True


def start(repo, env):
    with psycopg.connect(env.owner) as c:
        store = objects.bound(c)
        if not store:
            objects.check(not exists(c))
            return False
        objects.check(repo.enterprise and store.cfg["site"] == repo.enterprise["site_id"])
        if not exists(c):
            # A power failure may have interrupted the initial configuration before DDL commit.
            create(c)
        reconcile(c)
        return True


def location(c, uid):
    store = objects.bound(c)
    if not store:
        return None
    row = c.execute("select status from ship_media_store.vault_asset where id=%s", (uid,)).fetchone()
    if not row or row[0] == "queued":
        return None
    require(row[0] == "stored", 410, "VAULT_EXPIRED")
    return store


def expired(c, uid):
    return objects.bound(c) is not None and bool(
        c.execute(
            "select 1 from ship_media_store.vault_asset where id=%s and status in ('retiring','removed')",
            (uid,),
        ).fetchone()
    )


def queue(c, uid, ref):
    if objects.bound(c):
        c.execute(
            "insert into ship_media_store.vault_asset(id,ref,status,legacy) values(%s,%s,'queued',false)",
            (uid, ref),
        )


def reserve(c, size):
    store = objects.bound(c)
    if not store:
        return
    c.execute("select pg_advisory_xact_lock(260,0)")
    used = c.execute("""select coalesce(sum(u.bytes),0) from ship_business.biz_upload u
        left join ship_media_store.vault_asset a on a.id=u.id where a.status is distinct from 'removed'""").fetchone()[
        0
    ]
    require(used + size <= store.cfg["quota"], 507, "VAULT_QUOTA")
    pending = c.execute("""select coalesce(sum(u.bytes),0) from ship_business.biz_upload u
        left join ship_media_store.vault_asset a on u.id=a.id where not u.sealed or a.status='queued'""").fetchone()[
        0
    ]
    store.space(size + pending)
    available = shutil.disk_usage(c.execute("show data_directory").fetchone()[0]).free
    require(available >= store.cfg["reserve"] + size + pending, 507, "VAULT_SPACE")


def summary(c, repo):
    store = objects.bound(c)
    if not store:
        return {"enabled": False}
    used, reserved, growth, queued, failed, retired, oldest = c.execute("""
        select coalesce(sum(u.bytes) filter(where u.sealed and a.status<>'removed'),0),
        coalesce(sum(u.bytes) filter(where not u.sealed),0),
        coalesce(sum(u.bytes) filter(where a.created>=now()-interval '7 days' and not a.legacy and a.status<>'removed'),0),
        count(*) filter(where a.status in ('queued','retiring')),count(*) filter(where a.error<>''),
        count(*) filter(where a.status='removed'),
        extract(epoch from now()-min(a.created) filter(where a.status='queued'))::bigint
        from ship_business.biz_upload u left join ship_media_store.vault_asset a on a.id=u.id""").fetchone()
    cfg = store.cfg
    remaining = max(0, cfg["quota"] - used - reserved)
    alerts = []
    try:
        free = store.free()
    except Exception:
        free = 0
        alerts.append("OFFLINE")
    if free is not None:
        remaining = min(remaining, max(0, free - cfg["reserve"] - reserved))
    staging = max(
        0, shutil.disk_usage(c.execute("show data_directory").fetchone()[0]).free - cfg["reserve"] - reserved
    )
    if staging < objects.MAXIMUM:
        alerts.append("STAGING")
    days = remaining * 7 // growth if growth else None
    if remaining <= cfg["quota"] // 10 or days is not None and days < 7:
        alerts.append("CAPACITY")
    if failed or (oldest or 0) > 300:
        alerts.append("QUEUE")
    from pilot.persist_service import _recent

    if repo.data["last_error"] or not _recent(repo.data["last_auto"], 5):
        alerts.append("BACKUP")
    return dict(
        enabled=True,
        backend=cfg["kind"],
        used=used,
        reserved=reserved,
        quota=cfg["quota"],
        available=remaining,
        staging=staging,
        days_left=days,
        weekly_bytes=growth,
        pending=queued,
        failed=failed,
        removed=retired,
        retention_days=cfg["days"],
        alerts=alerts,
        last_backup=repo.data["last_auto"],
    )


def migration(c, row):
    from pilot.business_media import original

    uid, ref, status, size, sha = row
    store = objects.bound(c)
    if status == "queued":
        with original(c, uid, size, sha) as src:
            store.put(uid, size, sha, src)
        c.execute("delete from ship_business.biz_part where upload=%s", (uid,))
        change = "stored"
    else:
        objects.check(status == "retiring")
        # Recheck the committed approval at the point of destruction, including retries.
        check = c.execute(
            """select 1 from ship_media_store.vault_case k
          join ship_media_store.vault_asset a on k.ref=a.ref
          join ship_media_store.vault_event e on e.ref=k.ref and e.action='approve'
          where a.id=%s and k.ref=%s and k.closed and not k.frozen and not a.legacy
            and (e.detail->>'version')::int=k.version and jsonb_array_length(e.detail->'approvers')=2
            and (e.detail->'approvers'->>0)<>(e.detail->'approvers'->>1)
            and (e.detail->'approvers'->>1)=e.operator""",
            (uid, ref),
        ).fetchone()
        objects.check(check and store.cfg["days"] > 0)
        store.remove(uid)
        change = "removed"
    c.execute(
        "update ship_media_store.vault_asset set status=%s,error='',changed=clock_timestamp() where id=%s",
        (change, uid),
    )
    audit(c, ref, change, "worker", asset=uid, sha256=sha, bytes=size)


def process(repo):
    """One short, restartable lease. A rollback keeps all staged bytes and the last receipt."""
    with psycopg.connect(repo.env.owner) as c:
        row = c.execute("""select a.id,a.ref,a.status,u.bytes,u.sha from ship_media_store.vault_asset a
            join ship_business.biz_upload u on a.id=u.id
            where a.status in ('queued','retiring') and a.retry_at<=now()
            order by a.retry_at,a.id limit 1 for update of a skip locked""").fetchone()
        if not row:
            return False
        try:
            with c.transaction():
                migration(c, row)
        except Exception:
            c.execute(
                """update ship_media_store.vault_asset set attempts=attempts+1,error='IO',
             retry_at=clock_timestamp()+make_interval(secs=>least(900,2^least(10,attempts+1)))
             where id=%s""",
                (row[0],),
            )
        repo.change()
        return True


def monitor(repo):
    import json
    import os
    from pilot.persist_service import stamp

    with psycopg.connect(repo.env.owner) as c:
        data = summary(c, repo)
    report = dict(at=stamp(), **data)
    path = repo.home / "media-health.json"
    temp = repo.home / ("status-" + uuid4().hex + ".tmp")
    try:
        with temp.open("x", encoding="utf8") as out:
            json.dump(report, out, sort_keys=True)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return report


def run(repo):
    from time import monotonic

    next_report = 0
    while not repo.stopped.wait(0.1):
        try:
            with repo.env.freeze.shared():
                if repo.stopped.is_set():
                    return
                active = not repo.data.get("protection") and not repo.pending() and process(repo)
                if monotonic() >= next_report:
                    try:
                        monitor(repo)
                    finally:
                        next_report = monotonic() + 30
            if not active:
                repo.stopped.wait(2)
        except Exception:
            repo.stopped.wait(5)


def snapshot(c, dest):
    store = objects.bound(c)
    if not store:
        return
    dest.mkdir(mode=0o700)
    cfg = {k: store.cfg[k] for k in ("site", "namespace", "quota", "reserve")}
    archive.store(dest / "policy", store.key, "vault-recovery/1", cfg)
    with c.cursor(name="inventory_to_snapshot") as cursor:
        cursor.execute("""select a.id,u.bytes,u.sha from ship_media_store.vault_asset a
            join ship_business.biz_upload u on a.id=u.id where a.status='stored'""")
        for uid, size, sha in cursor:
            with (dest / uid).open("xb") as out:
                store.decode(uid, size, sha, None, encrypted=out)


def backup_space(repo):
    with psycopg.connect(repo.env.owner) as c:
        store = objects.bound(c)
        database = c.execute("select pg_database_size(current_database())").fetchone()[0]
        original = c.execute("""select coalesce(sum(bytes),0) from ship_business.biz_upload u
            join ship_media_store.vault_asset a on a.id=u.id where a.status='stored'""").fetchone()[0]
    budget = (database + original) * 11 // 10 + repo.accounts.stat().st_size + 8 * MIB
    paths = (repo.home, repo.base)
    factor = 2 if paths[0].stat().st_dev == paths[1].stat().st_dev else 1
    for path in paths:
        require(shutil.disk_usage(path).free >= factor * budget + store.cfg["reserve"], 507, "VAULT_SPACE")


def policy(c, ref):
    if not objects.bound(c):
        return None
    row = c.execute(
        """select frozen,reason,request,closed,version from ship_media_store.vault_case
        where ref=%s""",
        (ref,),
    ).fetchone() or (False, "", None, False, 0)
    return dict(zip(("frozen", "reason", "request", "closed", "version"), row))


def manage(c, env, user, rights, cmd, data):
    from pilot.business_orders import get, fields, allowed, state, sheet

    fields(data, "ref operation reason revision version")
    allowed({"manage", "approve"} <= rights or (data["operation"] == "propose" and "service" in rights))
    cfg = objects.bound(c)
    require(cfg is not None, 409, "VAULT_DISABLED")
    ref = sheet.identifier(data["ref"])
    why = sheet.text(data["reason"], 250)
    op = data["operation"]
    doc = get(c, ref, data["revision"])
    current = policy(c, ref)
    state(not current["closed"] and type(data["version"]) is int and data["version"] == current["version"])
    state(type(data["revision"]) is int and doc["revision"] == data["revision"])
    pending = current["request"]
    if op in ("freeze", "unfreeze"):
        state(current["frozen"] != (op == "freeze"))
        current.update(frozen=op == "freeze", reason=why, request=None)
    elif op == "cancel":
        state(pending is not None)
        current["request"] = None
    elif op in ("propose", "approve"):
        days = cfg.cfg["days"]
        require(days and not current["frozen"], 409, "VAULT_HELD")
        cases = [doc.get("shipment_review", {}), *doc["claims"].values()]
        require(
            doc["state"] == "SHIPPED" and all(x.get("state") == "APPROVED" for x in cases), 409, "VAULT_OPEN"
        )
        eligible = c.execute(
            """select changed<=now()-make_interval(days=>%s)
            from ship_business.biz_order where ref=%s""",
            (days, ref),
        ).fetchone()[0]
        rows = c.execute(
            """select status,legacy from ship_media_store.vault_asset
            where ref=%s for update""",
            (ref,),
        ).fetchall()
        require(
            eligible and rows and all(status == "stored" and not legacy for status, legacy in rows),
            409,
            "VAULT_RETAINED",
        )
        scope = c.execute("select revision from ship_business.biz_config").fetchone()[0]
        if op == "propose":
            state(not pending)
            current["request"] = dict(
                user=user, reason=why, revision=doc["revision"], scope=scope, approvers=[]
            )
        else:
            state(pending and pending["revision"] == doc["revision"] and pending["scope"] == scope)
            allowed(user != pending["user"] and user not in pending["approvers"])
            from pilot.business_store import config
            from core.common import now, utc

            grants = config(c)[2]
            directory = {
                r["username"]: r
                for r in env.accounts.directory()
                if r["enabled"]
                and not r["must_change"]
                and grants.get(r["username"]) == r["revision"]
                and (not r["expires_at"] or r["expires_at"] > utc(now()))
            }
            allowed(
                pending["user"] in directory
                and all(
                    who in directory and {"manage", "approve"} <= set(directory[who]["permissions"])
                    for who in pending["approvers"]
                )
            )
            pending["approvers"].append(user)
            if len(pending["approvers"]) == 2:
                current.update(closed=True, request=None, reason=why)
                c.execute(
                    """update ship_media_store.vault_asset set status='retiring',retry_at=now(),attempts=0,
                    changed=clock_timestamp() where ref=%s""",
                    (ref,),
                )
    else:
        raise Problem(422, "BIZ_FIELDS")
    version = current["version"] + 1
    c.execute(
        """insert into ship_media_store.vault_case(ref,frozen,reason,request,closed,version)
                 values(%s,%s,%s,%s,%s,%s) on conflict(ref) do update set
                 frozen=excluded.frozen,reason=excluded.reason,request=excluded.request,
                 closed=excluded.closed,version=excluded.version""",
        (
            ref,
            current["frozen"],
            current["reason"],
            Jsonb(current["request"]) if current["request"] else None,
            current["closed"],
            version,
        ),
    )
    audit(
        c,
        ref,
        op,
        user,
        reason=why,
        revision=doc["revision"],
        version=version,
        command=cmd,
        approvers=pending["approvers"] if pending else [],
    )
    return dict(ref=ref, version=version, closed=current["closed"])
