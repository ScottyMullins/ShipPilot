"""One encrypted write intent per signed-in operator and desk. Nothing executes here."""

import hashlib
import re
from threading import Lock

from core.common import digest, now, require
from pilot import persist_archive as ar
from pilot.trade_write import RIGHTS

LOCK = Lock()
TTL = 7 * 86400
KEY = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def validate(value):
    require(value, 422, "RECOVERY_FIELDS")


def pending(repo, req, user, data):
    """Authenticated gateway already checked X-User, CSRF, host and account state."""
    if req.method == "GET":
        validate(set(req.query_params) == {"slot"})
        slot = req.query_params["slot"]
    else:
        validate(req.method == "POST" and not req.query_params and isinstance(data, dict))
        slot = data.get("slot")
    rights = set(user["permissions"])
    desks = {"shipping", "returns", "risk", "service", "manage"}
    validate(isinstance(slot, str) and slot in desks | {"orders"})
    require(bool(rights & desks) if slot == "orders" else slot in rights, 403, "ACCESS_DENIED")
    owner = [repo.data["install"], user["tenant"], user["shop"], user["warehouse"],
             user["username"], slot]
    folder = repo.home.parent / "pending-v1"
    path = folder / hashlib.sha256(ar.encode(owner)).hexdigest()
    context = "pending-v1/" + path.name
    with LOCK:
        stamp = int(now().timestamp())
        existing = None
        if path.exists():
            old = ar.read(path, repo.key, context)
            require(stamp >= old["time"] - 60, 409, "RECOVERY_CLOCK")
            if stamp - old["time"] < TTL and user["revision"] == old["revision"]:
                existing = old["item"]
            else:
                path.unlink()
        if req.method == "GET":
            return dict(pending=existing)
        key = data.get("key")
        validate(isinstance(key, str) and KEY.fullmatch(key))
        if data.get("op") == "clear":
            validate(set(data) == {"key", "slot", "op"})
            if existing:
                require(existing["key"] == key, 409, "RECOVERY_BUSY")
                path.unlink()
            return dict(pending=None)
        validate(data.get("op") == "stage" and set(data) == {"key", "slot", "op", "body", "ref"})
        body, ref = data["body"], data["ref"]
        validate(isinstance(body, dict) and isinstance(ref, str) and len(ref) <= 180)
        action = body.get("action")
        validate(isinstance(action, str))
        if slot == "orders":
            validate(action in RIGHTS and body.get("command_id") == key and ref == "")
            require(bool(rights & RIGHTS[action]), 403, "ORDER_DENIED")
            fields = {
                "generate": {"seed", "end_day"}, "create": {"shop", "buyer", "lines"},
                "dispatch": {"oid", "revision", "carrier"}, "sign": {"oid", "revision"},
                "claim": {"oid", "revision", "scenario", "cents"},
                "receive": {"oid", "revision", "cid", "gross", "wrap", "other", "condition"},
                "review": {"oid", "revision", "cid"},
            }[action]
            if action == "dispatch" and "carrier" not in body:
                fields.remove("carrier")
            if "region_revision" in body:
                revision = body["region_revision"]
                validate(type(revision) is int and 0 <= revision <= 2147483647)
                fields.add("region_revision")
            validate(set(body) == fields | {"action", "command_id"})
            if action == "create":
                lines = body["lines"]
                validate(isinstance(lines, list) and 1 <= len(lines) <= 8 and all(
                    isinstance(line, dict) and set(line) == {"sku", "quantity"} and
                    all(type(v) is int for v in line.values()) for line in lines))
        else:
            validate(body.get("desk") == slot and action in ("SEND", "RECEIVE") and ref)
            if action == "SEND":
                validate(set(body) == {"action", "desk", "target", "ref", "revision"})
                validate(body["ref"] == ref and isinstance(body["target"], str) and body["target"] in desks)
            else:
                validate(set(body) == {"action", "desk", "id"})
        validate(all(type(v) in (str, int) for k, v in body.items() if k != "lines"))
        validate(len(ar.encode(body)) <= 16384)
        item = dict(key=key, body=body, ref=ref)
        if existing:
            require(digest(item) == digest(existing), 409, "RECOVERY_BUSY")
        else:
            folder.mkdir(mode=0o700, exist_ok=True)
            ar.store(path, repo.key, context, dict(time=stamp, revision=user["revision"], item=item))
        return dict(pending=item)
