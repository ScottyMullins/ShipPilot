"""Fault injection for the hosted desk. No service credentials or live records."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as Obj
from uuid import uuid4
import os

import pytest

from core.common import Problem
from pilot import recovery
from pilot.link_health import LinkHealth


def test_bounded_anonymous_probe_history():
    clock = [0.]
    service = LinkHealth(lambda: clock[0])
    service.observe("fake", 200, 1)
    assert set(service.report()) == {"android", "windows", "ios"}
    assert service.report()["android"]["state"] == "unknown"
    for _ in range(130):
        service.observe("android", 200, .512)
    service.observe("android", 503, 9)
    snapshot = service.report()["android"]
    assert (snapshot["probes"], snapshot["successful"], snapshot["p95_ms"]) == (120, 119, 512)
    assert snapshot["state"] == "warning"
    service.observe("ios", 200, 2)
    assert service.report()["ios"]["state"] == "warning"
    service.observe("android", 200, .3)
    clock[0] += 150
    assert service.report()["android"]["state"] == "ok"
    clock[0] += .1
    assert service.report()["android"]["state"] == "unknown"
    clock[0] += 3600
    assert service.report()["android"]["probes"] == 0


@pytest.fixture
def desk(tmp_path):
    repo = Obj(home=tmp_path / "data", key=os.urandom(32), data=dict(install="sample"))
    user = dict(permissions=["manage"], username="worker", revision=1,
                tenant="work", shop="shop", warehouse="north")

    def send(data=None, slot="orders", **changes):
        request = Obj(method="POST" if data is not None else "GET",
                      query_params={} if data is not None else dict(slot=slot))
        return recovery.pending(repo, request, user | changes, data)["pending"]
    return send


def command():
    key = str(uuid4())
    return dict(op="stage", slot="orders", key=key, ref="",
                body=dict(action="sign", command_id=key, oid=1, revision=2))


def test_first_intent_prevents_other_window_overwriting_or_clearing(desk, tmp_path):
    a, b = command(), command()
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [pool.submit(desk, item) for item in [a, b]]
    assert sorted(t.exception().code if t.exception() else "accepted" for t in tasks) == [
        "RECOVERY_BUSY", "accepted"]
    saved = desk()
    assert saved["key"].encode() not in next((tmp_path / "pending-v1").iterdir()).read_bytes()
    assert desk(saved | dict(op="stage", slot="orders")) == saved
    with pytest.raises(Problem, match="RECOVERY_BUSY"):
        desk(dict(op="clear", key=str(uuid4()), slot="orders"))
    with pytest.raises(Problem, match="RECOVERY_BUSY"):
        desk(saved | dict(op="stage", slot="orders", body=saved["body"] | {"oid": 3}))
    clear = dict(op="clear", key=saved["key"], slot="orders")
    assert desk(clear) is desk(clear) is desk() is None


@pytest.mark.parametrize("key", ["username", "tenant", "shop", "warehouse"])
def test_cross_identity_isolation(desk, key):
    saved = desk(command())
    assert desk(**{key: "someone_else"}) is None
    assert desk(slot="manage") is None
    assert desk() == saved
    assert desk(revision=2) is None


def test_regional_order_snapshot_and_invalid_replacements(desk):
    stage = command()
    stage["body"]["region_revision"] = 0
    saved = desk(stage)
    assert saved["body"]["region_revision"] == 0
    for invalid in (-1, 2147483648, True, "0", None):
        with pytest.raises(Problem, match="RECOVERY_FIELDS"):
            desk(stage | {"body": stage["body"] | {"region_revision": invalid}})
        assert desk() == saved


def test_rollback_and_expiration(desk, monkeypatch):
    clock = [datetime.now(timezone.utc)]
    monkeypatch.setattr(recovery, "now", lambda: clock[0])
    saved = desk(command())
    clock[0] -= timedelta(seconds=61)
    with pytest.raises(Problem, match="RECOVERY_CLOCK"):
        desk()
    clock[0] += timedelta(seconds=60 + recovery.TTL)
    assert desk() == saved
    clock[0] += timedelta(seconds=1)
    assert desk() is None


def test_handoff_scope_and_permissions(desk):
    body = dict(desk="manage", action="RECEIVE", id="receipt")
    stage = dict(op="stage", slot="manage", key=str(uuid4()), ref="sample", body=body)
    with pytest.raises(Problem, match="ACCESS_DENIED"):
        desk(stage, permissions=["risk"])
    with pytest.raises(Problem, match="ORDER_DENIED"):
        desk(command(), permissions=["risk"])
    assert desk(stage) == desk(slot="manage")
    assert desk() is None


@pytest.mark.parametrize("bad", [None, [], {"action": []}, {"action": "unsupported"},
                                 {"password": "never-store"}, {"oid": {"nested": True}},
                                 {"oid": "x" * 17000}])
def test_reject_malformed_payload(desk, bad):
    stage = command()
    stage["body"] = stage["body"] | bad if isinstance(bad, dict) else bad
    with pytest.raises(Problem, match="RECOVERY_FIELDS"):
        desk(stage)
    assert desk() is None
