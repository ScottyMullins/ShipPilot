"""Private case workspace for native clients. No change to evidence, money or case decisions."""

import re
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from core import audit, db, uow
from core.common import Problem, digest, require
from pilot import mobile_store as store
from pilot import region, trade_schema
from pilot.dossier_book import get_order
from pilot.switch_policy import enforce

SCOPE = "DEMO/SHOP-A/WH1"
OP = "mobile.annotation.v1"
PAGE = 20
MARK = {"returns", "manage"}
NOTE = {"service", "risk", "manage"}
COMMAND = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}")


def check(valid):
    require(valid, 422, "MOBILE_FIELDS")


def readable(value):
    return type(value) is str and 0 < len(value) <= 128 and value.isprintable()


def scope(data):
    src, oid, cid = (data.get(k) for k in ("source", "oid", "cid"))
    check(src in ("SIM", "DESK") and readable(oid) and readable(cid))
    if src == "SIM":
        check(all(re.fullmatch(r"[1-9][0-9]{0,7}", s) for s in (oid, cid)))
    return src, oid, cid


def live_weight(items, outbound):
    # Multiple matches, incomplete material or a hold must never be guessed away.
    readings = [x for x in items if (x["purpose"] == "SHIPMENT") == outbound]
    if len(readings) != 1:
        return None
    row = readings[0]
    if row["held"] or row["integrity"] != "VERIFIED" or row["completeness"] != "COMPLETE":
        return None
    raw = str(row["net"])
    # Do not turn a fractional measurement into a different whole-gram reading.
    whole = re.fullmatch(r"([0-9]{1,9})(?:[.]0{1,3})?", raw)
    return int(whole.group(1)) if whole else None


def item(c, key, rights, installed, writing=False, region_rev=None):
    src, oid, cid = key
    if src == "SIM":
        require(trade_schema.exists(c), 404, "MOBILE_MISSING")
        row = c.execute(
            """select s.net,i.net,a.state,o.revision
            from ship_trade.trade_case a join ship_trade.trade_order o on o.id=a.oid
            left join ship_trade.trade_shipment s on s.oid=a.oid
            left join ship_trade.trade_intake i on i.cid=a.id
            where a.oid=%s and a.id=%s""",
            (int(oid), int(cid)),
        ).fetchone()
        require(row, 404, "MOBILE_MISSING")
        sent, returned, stage, basis = row
        ref = f"MO-{int(oid):08d} / MA-{int(cid):08d}"
    else:
        order = get_order(c, src, oid)
        require(not writing or order["writable"], 409, "DOSSIER_HOLD")
        case = next((x for x in order["cases"] if x["id"] == cid), None)
        require(case, 404, "MOBILE_MISSING")
        if writing:
            require(case["state"] != "CANCELLED" and not any(e["held"] for e in case["existing"]),
                    409, "MOBILE_CONFLICT")
        sent = live_weight(case["existing"], True)
        returned = live_weight(case["existing"], False)
        stage, basis = case["state"], [order["revision"], order["gate_revision"], case]
        ref = oid + " / " + cid
    last = None
    if installed:
        last = c.execute(
            """select revision,portion,note from ship_mobile.mobile_event
            where scope=%s and source=%s and oid=%s and cid=%s order by revision desc limit 1""",
            (SCOPE, *key),
        ).fetchone()
    rev, portion, note = last or (0, None, "")
    if region_rev is None:
        region_rev = region.current(c)["revision"]
    version = digest([SCOPE, list(key), basis, stage, sent, returned, rev, portion, region_rev])
    return dict(
        source=src,
        oid=oid,
        cid=cid,
        reference=ref,
        stage=stage,
        sent=sent,
        returned=returned,
        portion=portion,
        note=note if rights & NOTE else "",
        version=version,
    ), rev


def listing(c, query, rights):
    check(set(query) <= {"source", "q", "page"})
    source = query.get("source")
    page = query.get("page", "1")
    q = query.get("q", "").strip()
    check(source in ("DESK", "SIM") and re.fullmatch("[1-9][0-9]{0,5}", page))
    check(not q or len(q) <= 128 and q.isprintable())
    page = int(page)
    result = dict(page=page, size=PAGE, total=0, items=[], source=source)
    if source == "SIM":
        if not trade_schema.exists(c):
            return result
        base = " from ship_trade.trade_case a where true"
        cols = "a.oid,a.id"
        sort = "a.opened desc,a.id desc"
        params = []
        if q:
            term = q.upper().replace(" ", "")
            pair = re.fullmatch(r"MO-?([0-9]{1,8})/MA-?([0-9]{1,8})", term)
            match = re.fullmatch(r"(?:(MO|MA)-?)?([0-9]{1,8})", term)
            if pair:
                base += " and a.oid=%s and a.id=%s"
                params = [int(x) for x in pair.groups()]
            elif not match:
                return result
            else:
                prefix, ident = match.groups()
                if prefix:
                    base += " and a.oid=%s" if prefix == "MO" else " and a.id=%s"
                    params = [int(ident)]
                else:
                    base += " and (a.oid=%s or a.id=%s)"
                    params = [int(ident), int(ident)]
    else:
        base = " from ship_p1.return_case a where tenant_id='DEMO' and shop_id='SHOP-A'"
        cols = "a.order_id,a.return_id"
        sort = "a.return_id desc"
        params = []
        if q:
            base += " and (a.order_id=%s or a.return_id=%s or a.order_id || ' / ' || a.return_id=%s)"
            params = [q, q, q]
    result["total"] = c.execute("select count(*)" + base, params).fetchone()[0]
    ids = c.execute(
        "select " + cols + base + " order by " + sort + " limit %s offset %s",
        [*params, PAGE, (page - 1) * PAGE],
    ).fetchall()
    installed = store.exists(c)
    revision = region.current(c)["revision"]
    result["items"] = [
        item(c, (source, str(o), str(k)), rights, installed, region_rev=revision)[0] for o, k in ids
    ]
    return result


def authorize(data, rights):
    key = scope(data)
    action = data.get("action")
    check(action in ("mark", "note"))
    require(rights & (MARK if action == "mark" else NOTE), 403, "MOBILE_DENIED")
    check(type(data.get("command_id")) is str and COMMAND.fullmatch(data["command_id"]))
    check(type(data.get("version")) is str and re.fullmatch("[0-9a-f]{64}", data["version"]))
    return key, action


def receipt(c, actor, key, rights, data):
    """Only the original actor can read a receipt. Never substitute today's annotation."""
    cmd = data["command_id"]
    row = c.execute(
        """select e.request_hash,e.note,e.portion,l.digest,l.result_ref
           from ship_mobile.mobile_event e join ship_p1.command_log l
             on l.tenant_id='DEMO' and l.operation=%s and l.actor_id=e.actor
             and l.idem_key=e.command::text and l.status_code=200
           where e.command=%s and e.actor=%s and e.scope=%s and e.source=%s and e.oid=%s
             and e.cid=%s and e.action=%s""", (OP, cmd, actor, SCOPE, *key, data["action"])
    ).fetchone()
    if not row:
        return None
    fp, note, portion, saved_fp, ref = row
    if ref.get("base_version") != data["version"]:
        return None
    # Reconstruct the exact command from immutable columns and verify its binding.
    extra = dict(note=note) if data["action"] == "note" else dict(portion=portion)
    require(fp == saved_fp == digest(dict(data, **extra)), 503, "MOBILE_STORAGE")
    return dict(ref, command_id=cmd, action=data["action"], source=key[0], oid=key[1], cid=key[2],
                portion=portion, note=note if rights & NOTE else "")


def journal(c, actor, cmd, action, key, fp):
    ctx = uow.Context("DEMO", actor, str(uuid4()))
    with c.cursor(row_factory=dict_row) as cur:
        audit.append(cur, ctx, action, digest([SCOPE, *key]), dict(operation=cmd, fingerprint=fp))
    return ctx.command_id


def write(c, repo, user, req, data, rights):
    key, action = authorize(data, rights)
    extra = "portion" if action == "mark" else "note"
    check(set(data) == {"source", "oid", "cid", "command_id", "action", "version", extra})
    cmd = data["command_id"]
    check(req.headers.getlist("idempotency-key") == [cmd])
    value = data[extra]
    if action == "mark":
        check(
            value is None
            or (
                type(value) is list
                and len(value) == 4
                and all(type(x) is int for x in value)
                and 0 <= value[0] <= value[2] < 4
                and 0 <= value[1] <= value[3] < 3
            )
        )
    else:
        check(
            type(value) is str
            and value == value.strip()
            and len(value) <= 500
            and all(x.isprintable() or x == "\n" for x in value)
        )
    actor, fp = user["username"], digest(data)
    fingerprints = req.headers.getlist("x-operation-digest")
    check(not fingerprints or fingerprints == [fp])
    c.execute("select pg_advisory_xact_lock(580223,130)")
    installed = store.exists(c)
    if installed:
        prev = c.execute(
            "select actor,request_hash,revision from ship_mobile.mobile_event where command=%s", (cmd,)
        ).fetchone()
        if prev:
            if prev[:2] != (actor, fp):
                journal(c, actor, cmd, "MOBILE_COLLISION", key, fp)
                repo.change()
                # The rejection audit must commit even though this request returns 409.
                return Problem(409, "MOBILE_CONFLICT")
            current, rev = item(c, key, rights, True)
            original = receipt(c, actor, key, rights, data)
            if original:
                # A v1 client displays the POST response as today's row. Only a
                # digest-bound replay explicitly requests the historical result.
                require(fingerprints or original["version"] == current["version"], 409, "MOBILE_CONFLICT")
                return dict(original, replayed=True)
            # A pre-upgrade event had no frozen response. Never invent a historical receipt.
            require(prev[2] == rev, 409, "MOBILE_CONFLICT")
            return dict(current, replayed=True)
    require(not repo.data.get("protection"), 409, "RECONCILIATION_HOLD")
    require(not repo.data.get("switching", {}).get("paused"), 409, "SWITCH_PAUSED")
    enforce(repo, None, "/v1/orders/events", "POST", action)
    c.execute("select pg_advisory_xact_lock(580223,131)")
    doc, rev = item(c, key, NOTE, installed, writing=True)
    require(data["version"] == doc["version"], 409, "MOBILE_CONFLICT")
    if not installed:
        store.create(c)
    doc[extra] = value
    c.execute(
        """insert into ship_mobile.mobile_event
          (command,scope,source,oid,cid,revision,actor,action,request_hash,portion,note)
          values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (cmd, SCOPE, *key, rev + 1, actor, action, fp,
         Jsonb(doc["portion"]) if doc["portion"] else None, doc["note"]),
    )
    result = item(c, key, rights, True)[0]
    command_id = journal(c, actor, cmd, "MOBILE_" + action.upper(), key, fp)
    ref = {k: result[k] for k in ("reference", "stage", "sent", "returned", "version")}
    ref["base_version"] = data["version"]
    c.execute(
        """insert into ship_p1.command_log
           (tenant_id,actor_id,operation,idem_key,command_id,digest,status_code,result_ref)
           values('DEMO',%s,%s,%s,%s,%s,200,%s)""",
        (actor, OP, cmd, command_id, fp, Jsonb(ref)),
    )
    repo.change()
    return dict(result, command_id=cmd, action=action, base_version=data["version"], replayed=False)


def handle(repo, req, user, data):
    rights = set(user["permissions"])
    require(
        user.get("tenant") == "DEMO"
        and user.get("shop") == "SHOP-A"
        and user.get("warehouse") == "WH1"
        and not user["must_change"]
        and not getattr(repo, "node_station", None)
        and rights & (MARK | NOTE),
        403,
        "MOBILE_DENIED",
    )
    path, query = req.url.path, dict(req.query_params)
    require(
        (req.method, path)
        in {("GET", "/mobile/v1/cases"), ("GET", "/mobile/v1/case"),
            ("GET", "/mobile/v1/actions"), ("POST", "/mobile/v1/actions")},
        404,
        "MOBILE_ROUTE",
    )
    try:
        with psycopg.connect(repo.env.owner) as c:
            if req.method == "GET":
                c.execute("set transaction isolation level repeatable read,read only")
            db.scope(c, "DEMO")
            c.execute("set local statement_timeout='10s'")
            c.execute("set local lock_timeout='4s'")
            if req.method == "POST":
                check(not query)
                result = write(c, repo, user, req, data, rights)
            elif path.endswith("actions"):
                check(set(query) == {"source", "oid", "cid", "command_id", "version", "action"})
                key, _ = authorize(query, rights)
                installed = store.exists(c)
                current = item(c, key, rights, installed)[0]
                saved = receipt(c, user["username"], key, rights, query) if installed else None
                if not saved:
                    return dict(status="PENDING")
                return dict(status="CONFIRMED", receipt=saved, current=current)
            elif path.endswith("cases"):
                return listing(c, query, rights)
            else:
                check(set(query) == {"source", "oid", "cid"})
                return item(c, scope(query), rights, store.exists(c))[0]
        if isinstance(result, Problem):
            raise result
        return result
    except (psycopg.Error, RuntimeError) as exc:
        raise Problem(503, "MOBILE_STORAGE") from exc
