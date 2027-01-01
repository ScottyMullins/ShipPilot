"""Cross-check committed results against the ledger, including a lost response."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest

from core.common import digest
from tests.dossier_flow import env_home, lab  # noqa: F401


def pending(**kwargs):
    return dict(command_id=str(uuid4()), region_revision=0, **kwargs)


def order():
    return pending(action="create", shop=1, buyer=1, lines=[dict(quantity=1, sku=1)])


def headers(body):
    return {"Idempotency-Key": body["command_id"], "X-Operation-Digest": digest(body)}


def verify(client, body, area="orders", status=200):
    r = client.get(f"/{area}/receipt", headers=headers(body))
    assert r.status_code == status, r.text[:100]
    assert "no-store" in r.headers["cache-control"]
    return r.json()


def send(client, body, area="orders", status=200):
    r = client.post(f"/{area}/actions", json=body, headers=headers(body))
    assert r.status_code == status, r.text[:120]
    return r.json()


def ledger(lab, body):
    with psycopg.connect(lab.repo.env.owner) as c:
        return c.execute("select oid,actor,digest,result from ship_trade.trade_event where command=%s",
                         (body["command_id"],)).fetchall()


def test_absent_is_not_a_retry(lab):
    body = order()
    for _ in range(2):
        assert verify(lab.c["service"], body)["status"] == "unconfirmed"
    assert not ledger(lab, body)

    client = lab.c["service"]
    for _ in range(2):
        response = client.post("/orders/close-missing", headers=headers(body), json={"close_missing": True})
        assert response.status_code == 200
        closed = response.json()
        assert closed["status"] == "closed" and closed["command_id"] == body["command_id"]
        assert closed["fingerprint"] == digest(body)
    assert client.post("/orders/close-missing", headers=headers(dict(body, buyer=2)),
                       json={"close_missing": True}).status_code == 409
    send(client, body, status=409)
    assert not ledger(lab, body)


def test_committed_once_after_response_loss(lab):
    client, body = lab.c["service"], order()
    send(client, body)
    first, = ledger(lab, body)
    assert first[1:3] == (client.headers["X-User"], digest(body))
    original = verify(client, body)
    assert original["oid"] == first[0] and original["revision"] == 1 and original["replayed"]
    assert original["status"] == "committed" and original["action"] == body["action"]
    assert original["command_id"] == body["command_id"] and original["fingerprint"] == digest(body)
    assert send(client, dict(reversed(list(body.items()))))["replayed"]
    assert verify(lab.c["manage"], body)["status"] == "unconfirmed"
    assert verify(client, dict(body, buyer=2))["status"] == "unconfirmed"
    assert send(client, dict(body, buyer=2), status=409)["code"] == "ORDER_CONFLICT"
    assert ledger(lab, body) == [first]
    with lab.repo.env.accounts._db() as db:
        rows = db.execute("select actor,reason from audit where action='command_conflict' and target=?",
                          (body["command_id"],)).fetchall()
        assert [tuple(row) for row in rows] == [(first[1], "ORDER_CONFLICT")]

    # Older workstations staged the original request without a region revision.
    legacy = order()
    del legacy["region_revision"]
    response = client.post("/orders/actions", headers={"Idempotency-Key": legacy["command_id"]},
                           json=legacy)
    assert response.status_code == 200
    assert verify(client, legacy)["oid"] == response.json()["oid"]
    assert verify(client, dict(legacy, region_revision=0))["status"] == "unconfirmed"
    assert len(ledger(lab, legacy)) == 1
    for committed in (body, legacy):
        assert client.post("/orders/close-missing", headers=headers(committed),
                           json={"close_missing": True}).status_code == 409
        assert verify(client, committed)["status"] == "committed"
        assert len(ledger(lab, committed)) == 1


def test_dossier_confirmation_is_bound_to_snapshot(lab):
    client = lab.c["service"]
    with psycopg.connect(lab.repo.env.owner) as c:
        oid, cid = c.execute("select oid,id from ship_trade.trade_case order by id limit 1").fetchone()
    state = lab.state(oid=oid)
    body = pending(action="submit", source="SIM", oid=str(oid), cid=str(cid),
                   version=state["version"], revision=state["revision"], note="Café 日本語 한국어 你好", image="")
    assert verify(client, body, "dossier")["status"] == "unconfirmed"
    # Keep the same live revision so a stale case cannot explain the rejected late write.
    missing = dict(body, command_id=str(uuid4()))
    for _ in range(2):
        response = client.post("/dossier/close-missing", headers=headers(missing), json={"close_missing": True})
        assert response.status_code == 200
        closed = response.json()
        assert closed["status"] == "closed" and closed["command_id"] == missing["command_id"]
        assert closed["fingerprint"] == digest(missing)
    assert client.post("/dossier/close-missing", headers=headers(dict(missing, note="different text")),
                       json={"close_missing": True}).status_code == 409
    send(client, missing, "dossier", status=409)
    assert lab.state(oid=oid)["events"] == state["events"]
    saved = send(client, body, "dossier")
    assert (saved["source"], saved["oid"], saved["cid"]) == ("SIM", str(oid), str(cid))
    assert client.post("/dossier/close-missing", headers=headers(body), json={"close_missing": True}).status_code == 409
    assert send(client, dict(body, command_id=str(uuid4()), note="next version",
                             version=saved["version"]), "dossier")["version"] == saved["version"] + 1
    original = verify(client, body, "dossier")
    assert original["version"] == saved["version"] and original["cid"] == str(cid)
    assert original["oid"] == str(oid) and original["action"] == "submit"
    assert {"note", "actor", "events", "image"}.isdisjoint(original)
    assert verify(client, dict(body, cid="999"), "dossier")["status"] == "unconfirmed"
    assert verify(lab.c["manage"], body, "dossier")["status"] == "unconfirmed"
    assert verify(client, body)["status"] == "unconfirmed"
    assert send(client, dict(body, note="wrong snapshot"), "dossier", 409)["code"] == "DOSSIER_CONFLICT"
    assert len(lab.state(oid=oid)["events"]) == state["version"] + 2


def test_two_operators_one_revision(lab):
    body = order()
    oid = send(lab.c["service"], body)["oid"]
    jobs = [(lab.c[role], pending(action="dispatch", oid=oid, revision=1)) for role in ("shipping", "manage")]
    def race(job):
        client, data = job
        return client.post("/orders/actions", headers=headers(data), json=data)
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(race, jobs))
    assert sorted(r.status_code for r in replies) == [200, 409]
    assert sum(len(ledger(lab, data)) for _, data in jobs) == 1
    assert verify(lab.c["service"], body)["revision"] == 1
    with psycopg.connect(lab.repo.env.owner) as c:
        assert c.execute("select revision from ship_trade.trade_order where id=%s", (oid,)).fetchone() == (2,)


def test_rollback_has_no_confirmation(lab, monkeypatch):
    from core.common import Problem
    body = order()
    def stop():
        raise Problem(409, "ORDER_STORAGE")
    with monkeypatch.context() as patch:
        patch.setattr(lab.repo, "change", stop)
        assert send(lab.c["service"], body, status=409)["code"] == "ORDER_STORAGE"
    assert verify(lab.c["service"], body)["status"] == "unconfirmed"
    assert not ledger(lab, body)


@pytest.mark.parametrize("area", ["orders", "dossier"])
def test_reject_ambiguous_or_malformed_lookup(lab, area):
    client = lab.c["service"]
    body = order()
    for values in ({}, {"Idempotency-Key": body["command_id"]},
                   dict(headers(body), **{"X-Operation-Digest": "x"*64}),
                   [*headers(body).items(), ("Idempotency-Key", body["command_id"])]):
        assert client.get(f"/{area}/receipt", headers=values).status_code == 422
    assert client.get(f"/{area}/receipt?extra=1", headers=headers(body)).status_code == 422
    assert client.post(f"/{area}/receipt", json=body, headers=headers(body)).status_code in (403, 404)
    assert not ledger(lab, body)


def test_invalid_digest_cannot_write(lab):
    body = order()
    r = lab.c["service"].post("/orders/actions", json=body, headers=headers(dict(body, buyer=2)))
    assert r.status_code == 422 and not ledger(lab, body)


def test_reauthenticate_before_reading(lab):
    client = lab.c["service"]
    body = order()
    send(client, body)
    assert client.post("/identity/logout", json={}).status_code == 200
    assert verify(client, body, status=401)["code"] == "LOGIN_REQUIRED"
