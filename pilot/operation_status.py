"""Read back only the caller's original committed intent. Never retry a mutation."""

import re
from uuid import uuid4

from core.common import digest, require
from pilot import dossier_store, trade_schema
from pilot.trade_write import RIGHTS, valid

COMMAND = re.compile(r"[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}")


def proof(req):
    keys = req.headers.getlist("idempotency-key")
    fingerprints = req.headers.getlist("x-operation-digest")
    valid(len(keys) == len(fingerprints) == 1 and COMMAND.fullmatch(keys[0])
          and re.fullmatch("[a-f0-9]{64}", fingerprints[0]))
    return keys[0], fingerprints[0]


def validate_intent(req, data):
    if "x-operation-digest" not in req.headers:
        return {}  # Preserve the original response for older clients.
    key, fingerprint = proof(req)
    valid("region_revision" in data and isinstance(data.get("action"), str)
          and key == data.get("command_id") and fingerprint == digest(data))
    return dict(command_id=key, fingerprint=fingerprint, action=data["action"], status="committed")


def reserve(c, actor, area, key, closing=None):
    """Serialize a missing-request closure with its original write, even across processes."""
    c.execute("select pg_advisory_xact_lock(580223,131)" if area == "region"
              else "select pg_advisory_xact_lock(580223,130)")
    ident = (actor, "closeMissing/" + area, key)
    prior = c.execute(
        """select digest from ship_p1.command_log where tenant_id='DEMO'
           and actor_id=%s and operation=%s and idem_key=%s""", ident
    ).fetchone()
    if prior:
        require(closing is not None and (prior["digest"] if isinstance(prior, dict) else prior[0]) == closing,
                409, "RECEIPT_CLOSED")
    return ident, bool(prior)


def close_missing(c, repo, req, user, area, data):
    """An operator may retire an absent request, never discard a committed receipt."""
    valid(not req.query_params and data == {"close_missing": True} and data["close_missing"] is True)
    require(not repo or not (repo.data.get("protection") or repo.data.get("switching", {}).get("paused")),
            409, "RECONCILIATION_HOLD")
    key, fingerprint = proof(req)
    actor = user["username"]
    ident, closed = reserve(c, actor, area, key, fingerprint)
    if area == "orders":
        found = trade_schema.exists(c) and c.execute(
            "select 1 from ship_trade.trade_event where command=%s", (key,)).fetchone()
    elif area == "dossier":
        found = dossier_store.exists(c) and c.execute(
            "select 1 from ship_dossier.dossier_event where command=%s", (key,)).fetchone()
    else:
        from pilot.region import OP
        found = c.execute(
            """select 1 from ship_p1.command_log where tenant_id='DEMO' and actor_id=%s
               and operation=%s and idem_key=%s""", (actor, OP, key)).fetchone()
    require(not found, 409, "RECEIPT_EXISTS")
    if not closed:
        c.execute(
            """insert into ship_p1.command_log(tenant_id,actor_id,operation,idem_key,command_id,digest,
               status_code,result_ref) values('DEMO',%s,%s,%s,%s,%s,200,'{"status":"closed"}')""",
            (*ident, uuid4(), fingerprint),
        )
        if repo:
            repo.change()
    return dict(status="closed", command_id=key, fingerprint=fingerprint)


def read(c, req, user, area):
    valid(not req.query_params)
    key, fingerprint = proof(req)
    params = key, user["username"], fingerprint
    unknown = {"status": "unconfirmed"}
    rights = set(user["permissions"])
    if area == "orders":
        if not trade_schema.exists(c):
            return unknown
        row = c.execute(
            """select action,oid,cid,result from ship_trade.trade_event
               where command=%s and actor=%s and digest=%s""", params
        ).fetchone()
        if not row:
            return unknown
        action, oid, cid, result = row
        require(rights & RIGHTS.get(action, set()), 403, "ORDER_DENIED")
        require(result.get("oid") == oid and result.get("cid") == cid, 409, "ORDER_STORAGE")
        fields = {k: result[k] for k in ("oid", "cid", "revision") if k in result}
        if action == "generate":
            fields.update({k: result.get(k) for k in ("volume", "seed", "end_day")})
    else:
        from pilot.dossier_actions import JOBS, RIGHTS as PROOF_RIGHTS
        if not dossier_store.exists(c):
            return unknown
        row = c.execute(
            """select action,source,oid,cid,version from ship_dossier.dossier_event
               where command=%s and actor=%s and request_hash=%s""", params
        ).fetchone()
        if not row:
            return unknown
        action, source, oid, cid, version = row
        lane = {"returns"} if cid else {"shipping"}
        needed = lane if action in JOBS else PROOF_RIGHTS.get(action, set())
        require(rights & needed and (action not in ("approve", "reject", "withdraw", "export")
                                     or "manage" in rights), 403, "DOSSIER_DENIED")
        # Validate the event chain before acknowledging a version. Return no event content.
        ledger = dossier_store.history(c, source, oid)
        require(0 < version <= len(ledger) and ledger[version - 1]["command"] == key,
                409, "DOSSIER_STORAGE")
        fields = dict(source=source, oid=oid, cid=cid, version=version)
    return dict(fields, status="committed", command_id=key, fingerprint=fingerprint,
                action=action, replayed=True)
