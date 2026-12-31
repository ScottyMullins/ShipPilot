"""Exercise regional catalogs against a disposable ledger. No carrier or shop is contacted."""

import json
from collections import Counter
from datetime import date, timedelta
from zoneinfo import ZoneInfo

import psycopg
import pytest
from psycopg.types.json import Jsonb

from core.common import Problem
from core.db import ROOT
from lab.cluster import temporary
from pilot import region, trade_schema, trade_write

MARKETS = json.loads((ROOT / "config/markets.json").read_text("utf8"))
COUNTRIES = {
    "US": ("en-US", "America/Los_Angeles", "USD"),
    "GB": ("en-GB", "Europe/London", "GBP"),
    "CA": ("en-CA", "America/Toronto", "CAD"),
    "AU": ("en-AU", "Australia/Sydney", "AUD"),
    "JP": ("ja-JP", "Asia/Tokyo", "JPY"),
    "SG": ("en-SG", "Asia/Singapore", "SGD"),
    "FR": ("fr-FR", "Europe/Paris", "EUR"),
    "DE": ("de-DE", "Europe/Berlin", "EUR"),
    "CN": ("zh-CN", "Asia/Shanghai", "CNY"),
    "RU": ("ru-RU", "Europe/Moscow", "RUB"),
    "KR": ("ko-KR", "Asia/Seoul", "KRW"),
    "HK": ("zh-HK", "Asia/Hong_Kong", "HKD"),
}
END_DAY = date(2025, 6, 30)


@pytest.fixture(scope="module")
def cluster():
    with temporary() as dsn, psycopg.connect(dsn, autocommit=True) as db:
        db.execute("create schema ship_p1")
        db.execute("""create table ship_p1.command_log(
            tenant_id text, operation text, status_code integer, result_ref jsonb)""")
        yield db


@pytest.fixture
def ledger(cluster):
    with cluster.transaction(force_rollback=True):
        assert not trade_schema.exists(cluster)
        assert region.current(cluster) == region.DEFAULT
        yield cluster


def configure(db, country, revision=1):
    selected = dict(region.preset(country), revision=revision)
    db.execute(
        "insert into ship_p1.command_log values ('DEMO', %s, 200, %s)",
        (region.OP, Jsonb(selected)),
    )
    assert region.current(db) == selected
    return selected


def generate(db, country):
    selected = configure(db, country)
    result = trade_write.generate(db, 7307, END_DAY.isoformat(), volume=1000)
    assert db.execute("select result from trade_event where action='generate'").fetchall() == [(result,)]
    assert trade_write.currency(db) == selected["currency"]
    for key in ("country", "time_zone", "warehouse", "factory"):
        assert result[key] == selected[key]
    assert result["platform"] == selected["platforms"][0]
    return selected


def test_available_markets_and_default():
    assert [p["country"] for p in region.CATALOG["presets"]] == list(COUNTRIES)
    assert MARKETS.keys() == COUNTRIES.keys()
    assert region.DEFAULT == region.preset("US")
    assert region.DEFAULT["carriers"] == ["UPS", "FEDEX", "USPS", "DHL", "ONTRAC"]
    assert region.DEFAULT["platforms"] == ["AMAZON", "EBAY", "WALMART", "SAMS_CLUB", "SHOPIFY", "ETSY", "TARGET"]
    assert MARKETS["US"]["products"][0][:2] == ["Red Fuji apple", "Washington"]


@pytest.mark.parametrize("country", COUNTRIES)
def test_preset_and_catalog(country):
    preset, market = region.PRESETS[country], MARKETS[country]
    assert (preset["locale"], preset["time_zone"], preset["currency"]) == COUNTRIES[country]
    assert preset["name"] and preset["local_language"]
    settings = region.preset(country)
    region.validate(settings)
    for field in ("warehouse", "factory"):
        choices = preset["warehouses" if field == "warehouse" else "factories"]
        assert len(set(choices)) == len(choices) >= 3
        for name in choices:
            region.validate(dict(settings, **{field: name}))
    for field in ("carrier", "platform"):
        labels = region.CATALOG[field + "_names"]
        assert all(labels[key].strip() for key in settings[field + "s"])
    assert len(market["shops"]) == len(set(market["shops"])) == 5
    assert len(market["regions"]) == len(set(market["regions"])) == 7
    products = market["products"]
    assert len(products) == len({row[0] for row in products}) == len({row[1] for row in products}) == 20
    for name, origin, price in products:
        assert name.strip() and origin.strip() and type(price) is int and 10 <= price <= 9999999
        if country in ("JP", "KR"):
            assert price % 100 == 0


@pytest.mark.parametrize("country", COUNTRIES)
def test_local_ledger(ledger, country):
    settings = generate(ledger, country)
    market = MARKETS[country]
    assert ledger.execute("show timezone").fetchone() == (settings["time_zone"],)
    zone = ZoneInfo(settings["time_zone"])
    days = dict(ledger.execute("select ordered::date, count(*) from trade_order group by 1"))
    assert set(days) == {END_DAY - timedelta(days=i) for i in range(180)}
    instants = ledger.execute("select ordered from trade_order").fetchall()
    assert len(instants) == 1000
    assert days == Counter(instant.astimezone(zone).date() for (instant,) in instants)
    assert ledger.execute("select distinct carrier from trade_shipment").fetchall() == [(settings["carriers"][0],)]
    shops = [s for (s,) in ledger.execute("select name from trade_shop order by id")]
    areas = {s for (s,) in ledger.execute("select distinct region from trade_buyer")}
    items = ledger.execute("select id, name, origin, cents, chilled from trade_sku order by id").fetchall()
    assert len(items) == 200
    if country == "CN":
        # Existing Chinese rehearsals use the original names and pricing.
        assert shops[0] == "果园直发店" and "华东" in areas
        assert items[0][1:3] == ("红富士苹果", "陕西洛川")
    else:
        assert shops == market["shops"]
        assert areas == set(market["regions"])
        for sku, name, origin, price, cold in items:
            product = (sku - 1) // 10
            assert [name, origin] == market["products"][product][:2]
            assert cold == (product + 1 in {6, 8, 19})
            if sku % 10 == 2:  # One-kilogram presentation.
                assert price == market["products"][product][2]
    claims = ledger.execute("""select a.cents, o.cents from trade_case a
        join trade_order o on a.oid=o.id""").fetchall()
    assert len(claims) == 100 and all(0 < paid <= value for paid, value in claims)
    if country in ("JP", "KR"):
        assert all(row[3] % 100 == 0 for row in items)
        assert all(paid % 100 == value % 100 == 0 for paid, value in claims)
        assert ledger.execute("select count(*) from trade_order where cents % 100 <> 0").fetchone() == (0,)
    ledger.execute("set local search_path=ship_p1,pg_catalog")
    trade_schema.reconcile(ledger)


@pytest.mark.parametrize("country", ["JP", "KR"])
def test_whole_unit_claim_limits_survive_site_change(ledger, country):
    settings = generate(ledger, country)
    configure(ledger, "US", revision=2)
    assert trade_write.currency(ledger) == settings["currency"]
    oid, total = ledger.execute("""select id,cents from trade_order o where state='SIGNED'
        and not exists(select 1 from trade_case where oid=o.id) order by cents desc limit 1""").fetchone()

    def claim(amount, revision=1):
        return trade_write.advance(
            ledger, "claim", dict(oid=oid, revision=revision, scenario="ONLY", cents=amount)
        )

    with pytest.raises(Problem, match="ORDER_FIELDS"):
        claim(101)
    with pytest.raises(Problem, match="ORDER_AMOUNT"):
        claim(total + 100)
    assert claim(100)["revision"] == 2
    with pytest.raises(Problem, match="ORDER_AMOUNT"):
        claim(total, revision=2)
    assert claim(total - 100, revision=2)["revision"] == 3
    assert ledger.execute("select sum(cents) from trade_case where oid=%s", (oid,)).fetchone() == (total,)
    ledger.execute("set local search_path=ship_p1,pg_catalog")
    trade_schema.reconcile(ledger)


def test_los_angeles_daylight_transitions(ledger):
    configure(ledger, "US")
    region.localize(ledger)
    times = ledger.execute("""select to_char(t, 'YYYY-MM-DD HH24:MI OF')
        from unnest(array['2025-03-09 09:59Z','2025-03-09 10:00Z',
                          '2025-11-02 08:30Z','2025-11-02 09:30Z']::timestamptz[]) as times(t)""")
    assert [label for (label,) in times] == [
        "2025-03-09 01:59 -08", "2025-03-09 03:00 -07",
        "2025-11-02 01:30 -07", "2025-11-02 01:30 -08",
    ]
