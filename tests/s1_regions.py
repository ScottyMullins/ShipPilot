"""Region review across sessions, immutable signed evidence and stale command barriers."""

import io
import json
from contextlib import ExitStack
from datetime import datetime, timedelta
from uuid import uuid4
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import psycopg
import pytest

from core import uow
from core.common import Problem
from lab.server import serve
from pilot import region, site_names
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tests.dossier_flow import NOTE, Session
from tests.region_flow import submit
from tests.trade_center import action, detail, get, listing
from tools.trade_walk import team

INSTANT = datetime.fromisoformat("2026-07-01T03:00:00+00:00")
RETURN_TO = dict(region.DEFAULT, time_zone="UTC", warehouse="Example workplace")
LINES = [dict(sku=1, quantity=10)]


@pytest.fixture(scope="module")
def rooms(tmp_path_factory):
    home = tmp_path_factory.mktemp("s1-region")
    with locked(home), Repository(home).live() as env, serve(env.app) as url, ExitStack() as stack:
        users = team(env)
        with env.freeze, psycopg.connect(env.owner) as c:
            generate(c, 773, "2026-06-01", 1000)
            env.repo.change()
        lab = Session(env, url, stack, users)
        lab.oid = action(lab.c["service"], "create", shop=2, buyer=17, lines=LINES, region_revision=0)["oid"]
        # A fixed instant, signed only after arranging the example. No mutation after collection.
        with env.freeze, psycopg.connect(env.owner) as c:
            c.execute("update ship_trade.trade_order set ordered=%s where id=%s", (INSTANT, lab.oid))
        lab.collect()
        action(lab.c["shipping"], "sign", oid=lab.oid, revision=2, region_revision=0)
        submit(lab.c["manage"], RETURN_TO)
        yield lab, users["service"]


def test_preset_inventory():
    assert len(region.PRESETS) == len(region.CATALOG["presets"]) >= 12
    for code in region.PRESETS:
        assert region.validate(region.preset(code))


@pytest.mark.parametrize("code", region.PRESETS)
def test_two_sessions_and_export(rooms, code):
    lab, user = rooms
    manager, other = lab.c["manage"], lab.c["service"]
    initial = manager.get("/region").json()
    before = detail(other, lab.oid)
    # New independent authorization per export. Keep the original shipment for all presets.
    cid = action(other, "claim", oid=lab.oid, revision=before["revision"], region_revision=initial["revision"],
                 scenario="ONLY", cents=1)["cid"]
    lab.post("service", "submit", cid, note=NOTE, image="")
    lab.post("risk", "judge", cid, confirmed=True, decision="AGREE", note=NOTE)
    lab.post("service", "request", cid, note=NOTE)
    lab.post("manage", "approve", cid, note=NOTE)
    original = lab.state()
    target = dict(region.preset(code), revision=initial["revision"])
    saved = submit(manager, target)
    expected = dict(target, revision=initial["revision"] + 1)
    assert {k: saved[k] for k in expected} == expected
    assert other.get("/region").json() == saved
    assert other.post("/identity/logout", json={}).status_code == 200
    assert other.get("/region").status_code == 401
    assert other.post("/identity/login", json=user).status_code == 200
    assert other.get("/region").json() == saved
    local = INSTANT.astimezone(ZoneInfo(saved["time_zone"]))
    day = local.date().isoformat()
    current = detail(other, lab.oid)
    assert current["region_revision"] == saved["revision"]
    assert datetime.fromisoformat(current["ordered"]).isoformat() == local.isoformat()
    assert current["cents"] == before["cents"] and current["currency"] == before["currency"] == "USD"
    assert current["net"] == before["net"]
    row, = listing(other, q=str(lab.oid), begin=day, end=day)["items"]
    assert row["id"] == lab.oid and row["cents"] == before["cents"]
    tomorrow = (local.date() + timedelta(days=1)).isoformat()
    assert not listing(other, q=str(lab.oid), begin=tomorrow, end=tomorrow)["items"]
    assert "cents" not in detail(lab.c["shipping"], lab.oid)
    assert lab.state()["events"] == original["events"]
    version = lab.post("manage", "export", cid)["version"]
    package = lab.file("manage", version, "dossier.zip")
    with ZipFile(io.BytesIO(package)) as z:
        assert z.testzip() is None
        record = json.loads(z.read("case.json"))
        assert record["currency"] == "USD"
        assert "USD 0.01" in z.read("review.html").decode()
        assert "USD 0.01" in z.read("review.txt").decode("utf-8-sig")
        assert record["oid"] == str(lab.oid) and record["cid"] == str(cid)
        assert datetime.fromisoformat(record["order"]["ordered"]) == INSTANT
        assert record["order"]["cents"] == before["cents"] and record["order"]["case"]["cents"] == 1
    back = submit(manager, dict(RETURN_TO, revision=saved["revision"]))
    assert back["revision"] == saved["revision"] + 1 and back["time_zone"] == "UTC"
    assert other.get("/region").json() == back
    assert detail(other, lab.oid)["ordered"] == before["ordered"]
    assert lab.file("manage", version, "dossier.zip") == package


def test_receipt_precedes_region_guard(rooms):
    lab, _ = rooms
    manager = lab.c["manage"]
    revision = manager.get("/region").json()["revision"]
    key = str(uuid4())
    data = dict(command=key, shop=2, buyer=1, lines=LINES, region_revision=revision)
    original = action(manager, "create", **data)
    new = submit(manager, dict(region.preset("JP"), revision=revision))
    assert action(manager, "create", **data) == dict(original, replayed=True)
    assert action(manager, "create", 409, **dict(data, region_revision=new["revision"]))["code"] == "ORDER_CONFLICT"
    fields = dict(oid=original["oid"], revision=1)
    assert action(manager, "dispatch", 409, region_revision=revision, **fields)["code"] == "STALE_REGION"
    assert detail(manager, fields["oid"])["state"] == "WAIT"
    assert action(manager, "dispatch", region_revision=new["revision"], **fields)["revision"] == 2
    assert action(manager, "sign", 409, region_revision=new["revision"], **fields)["code"] == "ORDER_CHANGED"
    assert detail(manager, fields["oid"])["carrier"] == new["carriers"][0]
    submit(manager, dict(RETURN_TO, revision=new["revision"]))


@pytest.mark.parametrize("value", [True, False, None, 1.0, "0", -1, 2147483648, [], {}])
def test_malformed_revision_rejected(rooms, value):
    m = rooms[0].c["manage"]
    count = get(m, "summary")["orders"]
    assert action(m, "create", 422, shop=1, buyer=1, lines=LINES, region_revision=value)["code"] == "REGION_FIELDS"
    assert get(m, "summary")["orders"] == count


def test_guard_holds_settings_until_commit(rooms):
    with psycopg.connect(rooms[0].repo.env.owner) as a, psycopg.connect(rooms[0].repo.env.owner) as b:
        current = region.current(a)
        assert region.guard(a, current["revision"]) == current
        assert b.execute("select pg_try_advisory_xact_lock(580223,131)").fetchone() == (False,)
        a.commit()
        assert b.execute("select pg_try_advisory_xact_lock(580223,131)").fetchone() == (True,)


def test_read_only_confirmation(rooms):
    lab, _ = rooms
    manager = lab.c["manage"]
    revision = manager.get("/region").json()["revision"]
    key = str(uuid4())
    target = dict(region.preset("DE"), revision=revision)
    _, fingerprint = uow.command_key(uow.Context("DEMO", "manager", "request"), region.OP, key, target)
    headers = {"Idempotency-Key": key, "X-Operation-Digest": fingerprint}
    assert manager.get("/region", headers=headers).json() == {"status": "unconfirmed"}
    wrong = {**headers, "X-Operation-Digest": "a" * 64}
    assert manager.post("/region", headers=wrong, json=target).status_code == 422
    assert manager.get("/region").json()["revision"] == revision
    # The region digest covers the operation and settings. A new key can use
    # the same body after the previous request has been explicitly closed.
    missing = {**headers, "Idempotency-Key": str(uuid4())}
    for _ in range(2):
        response = manager.post("/region", headers=missing, json={"close_missing": True})
        assert response.status_code == 200
        closed = response.json()
        assert closed["status"] == "closed" and closed["command_id"] == missing["Idempotency-Key"]
        assert closed["fingerprint"] == fingerprint
    assert manager.post("/region", headers={**missing, "X-Operation-Digest": "a" * 64},
                        json={"close_missing": True}).status_code == 409
    assert manager.post("/region", headers=missing, json=target).status_code == 409
    assert manager.get("/region").json()["revision"] == revision
    reply = manager.post("/region", headers=headers, json=target).json()
    assert reply == dict(command_id=key, action="region", status="committed", replayed=False,
                         fingerprint=fingerprint, revision=revision + 1)
    assert manager.post("/region", headers=headers, json={"close_missing": True}).status_code == 409
    assert manager.get("/region", headers=wrong).json() == {"status": "unconfirmed"}
    assert lab.c["service"].get("/region", headers=headers).status_code == 403
    back = submit(manager, dict(RETURN_TO, revision=reply["revision"]))
    assert manager.get("/region", headers=headers).json() == dict(reply, replayed=True)
    assert manager.get("/region").json() == back


def test_region_conflict_audited(rooms):
    lab, _ = rooms
    manager = lab.c["manage"]
    key = str(uuid4())
    revision = manager.get("/region").json()["revision"]
    target = dict(region.preset("DE"), revision=revision)
    saved = submit(manager, target, key=key)
    assert submit(manager, target, key=key) == saved
    changed = dict(target, warehouse="Changed warehouse")
    _, fingerprint = uow.command_key(uow.Context("DEMO", manager.headers["X-User"], "request"),
                                     region.OP, key, changed)
    response = manager.post("/region", json=changed, headers={
        "Idempotency-Key": key, "X-Operation-Digest": fingerprint,
    })
    assert response.status_code == 409 and response.json()["code"] == "IDEMPOTENCY_CONFLICT"
    assert manager.get("/region").json() == saved
    submit(manager, dict(RETURN_TO, revision=saved["revision"]))
    with lab.repo.env.accounts._db() as db:
        rows = db.execute("select actor,reason from audit where action='command_conflict' and target=?",
                          (key,)).fetchall()
        assert [tuple(row) for row in rows] == [(manager.headers["X-User"], "IDEMPOTENCY_CONFLICT")]


@pytest.mark.parametrize("country, expected", [("US", "2026-06-30 20:00"), ("JP", "2026-07-01 12:00"),
                                               ("DE", "2026-07-01 05:00")])
def test_wall_clock_reference(country, expected):
    assert INSTANT.astimezone(ZoneInfo(region.preset(country)["time_zone"])).strftime("%Y-%m-%d %H:%M") == expected


def test_location_and_document_name_are_distinct():
    full = dict(region.DEFAULT, warehouse="N" * 80, factory="서울 물류센터")
    assert region.validate(full) == full
    for name, reason in [(full["warehouse"], "NAME_LONG"), (full["factory"], "NAME_MARKS")]:
        with pytest.raises(Problem, match=reason):
            site_names.clean({"WH1": name})
    assert site_names.clean({"WH1": "West Hub"}) == {"WH1": "West Hub"}


def browser_walk():
    """Run explicitly on a host with the browser dependencies and current web bundle."""
    import os
    import subprocess
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="s1-regional-") as directory:
        home = Path(directory)
        with locked(home), Repository(home).live() as env, serve(env.app) as url:
            users = team(env)
            with env.freeze, psycopg.connect(env.owner) as c:
                generate(c, 773, "2026-06-01", 1000)
                env.repo.change()
            operators = {k: users[k] for k in ("manage", "service")}
            subprocess.run(
                ["node", "tests/s1-region-ui.cjs"], check=True, timeout=480,
                env=dict(os.environ, TRADE_USERS=json.dumps(operators), TRADE_URL=url),
            )


if __name__ == "__main__":
    browser_walk()
