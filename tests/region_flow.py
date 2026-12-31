"""Regional configuration through the authenticated HTTP boundary with a disposable warehouse."""

from contextlib import ExitStack
from datetime import datetime
from uuid import uuid4

import httpx
import psycopg
import pytest

from core.common import Problem
from lab.server import serve
from pilot import region
from pilot.hosting_cost import Ledger
from pilot.persist_service import Repository, locked
from tools.trade_walk import team

WEST = dict(region.preset("US"),
    revision=0, time_zone="America/New_York", currency="USD",
    carriers=["UPS", "DHL"], platforms=["SHOPIFY", "EBAY"],
)


@pytest.mark.parametrize("field,bad", [
    ("revision", False), ("revision", -1), ("revision", 1.0),
    ("time_zone", "../etc"), ("time_zone", "Not/AZone"), ("time_zone", "UTC';--"),
    ("currency", "usd"), ("currency", "ZZZ"), ("currency", "XYZ"), ("currency", None),
    ("platforms", "AMAZON"), ("platforms", ["HELLO", "HELLO"]), ("platforms", ["=100"]),
    ("carriers", ["a"]), ("carriers", ["UPS\n"]), ("carriers", ["A" * 33]),
    ("carriers", []), ("carriers", [{}]), ("carriers", ["C" + str(i) for i in range(25)]),
    ("country", "ZZ"), ("country", {}), ("warehouse", "=IMPORT()"), ("warehouse", "X" * 81),
    ("factory", "X\nY"), ("factory", " <X>"), ("locale", "en-XY"), ("shop", "SHOP-B"),
])
def test_bad_region(field, bad):
    with pytest.raises(Problem, match="REGION_FIELDS"):
        region.validate({**WEST, field: bad})


def signed(stack, url, info):
    client = stack.enter_context(httpx.Client(
        base_url=url, trust_env=False, timeout=120,
        headers={"X-Workbench": "1", "Origin": url, "Sec-Fetch-Site": "same-origin"},
    ))
    assert client.post("/identity/login", json=info).status_code == 200
    client.headers["X-User"] = info["username"]
    return client


def submit(client, body, status=200, key=None):
    response = client.post("/region", json=body, headers={"Idempotency-Key": key or str(uuid4())})
    assert response.status_code == status, response.text[:150]
    return response.json()


def action(client, action, status=200, **kw):
    key = str(uuid4())
    response = client.post("/orders/actions", json=dict(action=action, command_id=key, **kw),
                           headers={"Idempotency-Key": key})
    assert response.status_code == status, response.text[:150]
    return response.json()


def test_regional_warehouse(tmp_path):
    with locked(tmp_path), Repository(tmp_path).live() as env, serve(env.app) as url, ExitStack() as stack:
        users = team(env, with_admin=True)
        m, s = (signed(stack, url, users[k]) for k in ("manage", "shipping"))
        with httpx.Client(base_url=url, trust_env=False) as guest:
            assert guest.get("/region").status_code == 401
        initial = s.get("/region").json()
        assert all(initial[k] == v for k, v in region.DEFAULT.items())
        assert {"UTC", "America/New_York", "Asia/Kathmandu"} <= set(initial["zones"])
        assert {"USD", "EUR", "CNY"} <= set(initial["currencies"])
        assert submit(s, WEST, 403)["code"] == "REGION_DENIED"
        submit(signed(stack, url, users["admin"]), WEST, 403)
        submit(m, dict(WEST, time_zone="bad"), 422)
        assert m.post("/region", json=WEST).status_code == 422
        key = str(uuid4())
        saved = submit(m, WEST, key=key)
        assert saved["revision"] == 1 and saved["time_zone"] == WEST["time_zone"]
        assert submit(m, WEST, key=key) == saved
        assert submit(m, dict(WEST, currency="EUR"), 409, key)["code"] == "IDEMPOTENCY_CONFLICT"
        assert submit(m, WEST, 409)["code"] == "STALE_REGION"
        assert s.get("/region").json() == saved
        assert env.local.time_zone == WEST["time_zone"]
        with psycopg.connect(env.owner) as c:
            assert c.execute("""select count(*) from ship_p1.source_scope
                where actor_id=%s and platform='SHOPIFY' and source='SYNTHETIC'""",
                (users["shipping"]["username"],)).fetchone() == (1,)
            assert region.localize(c) == dict(WEST, revision=1)
            assert c.execute("""select ('2026-03-08 07:00:00+00'::timestamptz)::time::text,
                ('2026-03-08 06:59:59+00'::timestamptz)::time::text""").fetchone() == ("03:00:00", "01:59:59")
        assert m.get("/orders/summary").json()["currency"] == "USD"
        action(m, "generate", seed=27, end_day="2026-04-15")
        oid = action(m, "create", shop=1, buyer=1, lines=[dict(sku=1, quantity=2)])["oid"]
        action(s, "dispatch", 422, oid=oid, revision=1, carrier="BAD")
        action(s, "dispatch", oid=oid, revision=1, carrier="DHL")
        params = dict(source="SIM", id=str(oid))
        before = m.get("/orders/detail", params=params).json()
        assert before["carrier"] == "DHL" and before["currency"] == "USD"
        submit(m, dict(WEST, revision=1, currency="EUR", time_zone="Asia/Kathmandu", carriers=["DPD"]))
        after = m.get("/orders/detail", params=params).json()
        assert after["cents"] == before["cents"] and after["currency"] == "USD" and after["carrier"] == "DHL"
        assert datetime.fromisoformat(before["ordered"]) == datetime.fromisoformat(after["ordered"])
        assert after["ordered"].endswith("+05:45")
        assert m.get("/orders/summary").json()["currency"] == "USD"
        from pilot import advice_facts

        with psycopg.connect(env.owner) as c:
            scope = ("SIM", "1", "1")
            region.localize(c)
            basis = advice_facts.load(c, scope)["basis"]
            c.execute("set local time zone 'America/Los_Angeles'")
            assert advice_facts.load(c, scope)["basis"] == basis
    with locked(tmp_path), Repository(tmp_path).live() as env, serve(env.app) as url, ExitStack() as stack:
        m = signed(stack, url, users["manage"])
        reopened = m.get("/region").json()
        assert reopened["revision"] == 2 and reopened["currency"] == "EUR"
        assert m.get("/orders/summary").json()["currency"] == "USD"
        assert env.local.time_zone == "Asia/Kathmandu"


def test_provider_calendar(tmp_path, monkeypatch):
    from datetime import timezone
    from pilot import hosting_cost

    rate = dict(currency="EUR", in_rate=1, out_rate=1, month_limit=200, reserve=1)
    monkeypatch.setattr(hosting_cost, "now", lambda: datetime(2026, 7, 1, 6, 59, tzinfo=timezone.utc))
    ledger = Ledger(tmp_path, rate)
    assert ledger.summary()["billing_zone"] == "America/Los_Angeles"
    ledger.book("test", 1)
    assert ledger.summary()["day"] == "2026-06-30"
    with pytest.raises(ValueError, match="BILLING_ZONE_CHANGED"):
        Ledger(tmp_path, dict(rate, billing_zone="Europe/Berlin"))
    monkeypatch.setattr(hosting_cost, "now", lambda: datetime(2026, 7, 1, 7, 0, tzinfo=timezone.utc))
    assert ledger.summary()["today"] == 0
    with ledger.connection() as c:
        c.execute("drop table billing_calendar")
    assert Ledger(tmp_path, rate).summary()["billing_zone"] == "Asia/Shanghai"
