"""Warehouse settings stored with the business command journal and its signed audit trail."""

import json
import re
from functools import lru_cache
from uuid import uuid4
from zoneinfo import available_timezones

from psycopg.types.json import Jsonb

from core import audit, uow
from core.common import Problem, require
from core.db import ROOT
from core.evidence.register import uuid_text
from pilot import persist_archive as archive, site_names

CATALOG = json.loads((ROOT / "config/regions.json").read_text(encoding="utf8"))
PRESETS = {row["country"]: row for row in CATALOG["presets"]}
LOCALES = {row["locale"] for row in PRESETS.values()}


def preset(country):
    row = PRESETS[country]
    return dict(
        revision=0, country=country, locale=row["locale"], time_zone=row["time_zone"], currency=row["currency"],
        carriers=row["carriers"][:], platforms=row["platforms"][:],
        warehouse=row["warehouses"][0], factory=row["factories"][0],
    )


DEFAULT = preset("US")
# Money remains in hundredths throughout the ledger. Whole-unit currencies use multiples of 100.
WHOLE = ("JPY", "KRW")
CURRENCIES = sorted(set(
    "AED ARS AUD BDT BRL CAD CHF CNY COP CZK DKK EGP EUR GBP HKD HUF IDR ILS INR JPY KES KRW MXN MYR NOK "
    "NZD PEN PHP PKR PLN QAR RON RUB SAR SEK SGD THB TRY TWD UAH USD ZAR".split()
))
CODE = re.compile("[A-Z][A-Z0-9_-]{0,31}")
OP = "setWarehouseRegion"
MAX_REVISION = 2147483647


@lru_cache(maxsize=1)
def zones():
    regions = {"Africa", "America", "Antarctica", "Arctic", "Asia", "Atlantic", "Australia", "Europe", "Indian", "Pacific"}
    return sorted({"UTC"} | {z for z in available_timezones() if z.split("/")[0] in regions})


def validate(body):
    def valid(test):
        require(test, 422, "REGION_FIELDS")

    valid(type(body) is dict and set(body) == set(DEFAULT))
    valid(type(body["revision"]) is int and 0 <= body["revision"] <= MAX_REVISION)
    valid(body["currency"] in CURRENCIES and body["time_zone"] in zones())
    valid(isinstance(body["country"], str) and body["country"] in PRESETS)
    valid(isinstance(body["locale"], str) and body["locale"] in LOCALES)
    for key in ("warehouse", "factory"):
        value = body[key]
        valid(isinstance(value, str) and 0 < len(value) <= 80 and value[0].isalnum() and value.isprintable()
              and value.strip() == value and not set("<>").intersection(value))
    for key in ("carriers", "platforms"):
        items = body[key]
        valid(isinstance(items, list) and 1 <= len(items) <= 24)
        valid(all(isinstance(s, str) and CODE.fullmatch(s) for s in items))
        valid(len(set(items)) == len(items))
    return body


def current(c):
    row = c.execute(
        """select result_ref from ship_p1.command_log
           where tenant_id='DEMO' and operation=%s and status_code=200
           order by (result_ref->>'revision')::integer desc limit 1""", (OP,)
    ).fetchone()
    if row is None:
        return DEFAULT
    return validate(row["result_ref"] if isinstance(row, dict) else row[0])


def localize(c):
    # Standalone generators can also operate in an empty disposable database.
    settings = current(c) if c.execute("select to_regclass('ship_p1.command_log')").fetchone()[0] else DEFAULT
    c.execute("select set_config('TimeZone',%s,true)", (settings["time_zone"],))
    return settings


def guard(c, revision):
    """Pin the reviewed settings until commit. Check replay receipts before calling."""
    require(type(revision) is int and 0 <= revision <= MAX_REVISION, 422, "REGION_FIELDS")
    c.execute("select pg_advisory_xact_lock_shared(580223,131)")
    # The transaction might have waited for another writer since its initial read.
    settings = localize(c)
    require(settings["revision"] == revision, 409, "STALE_REGION")
    return settings


FILE = "region.json"


def read_copy(path):
    try:
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= 8192:
            return validate(json.loads(path.read_bytes()))
    except (OSError, ValueError, TypeError, RecursionError, Problem):
        pass
    return None


def publish(home, settings):
    if home and home.is_dir() and read_copy(home / FILE) != settings:
        path = home / FILE
        if path.is_symlink():
            return
        try:
            site_names.patient(lambda: archive.atomic(path, archive.encode(validate(settings))))
        except OSError:
            # The database owns the committed setting. Retry this optional projection on refresh.
            return


def link(env, settings):
    repo = getattr(env, "repo", None)
    node = getattr(repo, "node_home", None)
    if node:
        settings = read_copy(node / FILE) or settings
    else:
        publish(getattr(repo, "network_home", None), settings)
    env.local.time_zone = settings["time_zone"]
    return settings


def handle(env, request, user, body):
    post = request.method == "POST"
    receipt = "x-operation-digest" in request.headers
    require(
        request.method in ("GET", "POST") and not request.query_params
        and (user.get("tenant"), user.get("shop"), user.get("warehouse")) == ("DEMO", "SHOP-A", "WH1")
        and (not (post or receipt) or "manage" in user["permissions"]),
        403, "REGION_DENIED",
    )
    if receipt:
        from pilot.operation_status import proof

        key, expected = proof(request)

    def confirmed(saved, replayed):
        return dict(action="region", status="committed", command_id=key, fingerprint=expected,
                    revision=saved["revision"], replayed=replayed)

    repo = getattr(env, "repo", None)
    with env.app.state.db.transaction("DEMO") as c:
        if not post and receipt:
            row = c.execute(
                """select result_ref from command_log where tenant_id='DEMO' and actor_id=%s
                   and operation=%s and idem_key=%s and digest=%s and status_code=200""",
                (user["username"], OP, key, expected),
            ).fetchone()
            if not row:
                return {"status": "unconfirmed"}
            return confirmed(validate(row["result_ref"]), True)
        if post:
            require(not site_names.central(env), 409, "REGION_CENTRAL")
            from pilot import operation_status
            if receipt and "close_missing" in body:
                return operation_status.close_missing(c, repo, request, user, "region", body)
            validate(body)
            keys = request.headers.getlist("idempotency-key")
            require(len(keys) == 1, 422, "REGION_FIELDS")
            ctx = uow.Context("DEMO", user["username"], str(uuid4()))
            ident, fp = uow.command_key(ctx, OP, uuid_text(keys[0]), body)
            if receipt:
                require(fp == expected, 422, "REGION_FIELDS")
            operation_status.reserve(c, user["username"], "region", ident[3])
            prior = uow.committed(c, ident, fp)
            if prior:
                if receipt:
                    return confirmed(prior["result_ref"], True)
                return dict(prior["result_ref"], zones=zones(), currencies=CURRENCIES, **CATALOG)
            if repo:
                from pilot.continuity import enforce
                from pilot.switch_policy import enforce as gate

                require(not repo.data.get("protection"), 409, "RECONCILIATION_HOLD")
                enforce(repo, None, "/region", "POST", action=None)
                gate(repo, None, "/region", "POST", None)
                require(not repo.data.get("switching", {}).get("paused"), 409, "SWITCH_PAUSED")
        saved = current(c)
        if post:
            require(saved["revision"] == body["revision"], 409, "STALE_REGION")
            require(c.execute("select 1 from pg_timezone_names where name=%s", (body["time_zone"],)).fetchone(),
                    422, "REGION_FIELDS")
            if body != saved:
                require(saved["revision"] < MAX_REVISION, 409, "REGION_REVISION_LIMIT")
                saved = dict(body, revision=saved["revision"] + 1)
                audit.append(c, ctx, "WAREHOUSE_REGION", "SHOP-A", saved)
            c.execute(
                """insert into command_log(tenant_id,actor_id,operation,idem_key,command_id,digest,
                   status_code,result_ref) values(%s,%s,%s,%s,%s,%s,200,%s)""",
                (*ident, ctx.command_id, fp, Jsonb(saved)),
            )
            if repo:
                repo.change()
    linked = link(env, saved)
    if receipt:
        return confirmed(linked, False)
    return dict(linked, zones=zones(), currencies=CURRENCIES, **CATALOG)
