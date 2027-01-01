"""Exercise the mobile gateway with simulated orders, temporary databases and loopback HTTP."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from uuid import uuid4

import httpx
import psycopg
import pytest

from core.common import digest
from lab.cluster import temporary
from lab.server import serve
from pilot import persist_pg as pg
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tools.trade_walk import team

BASE = "/mobile/v1/"
FIELDS = {"source", "oid", "cid", "reference", "stage", "sent", "returned", "portion", "note", "version"}
NOTE = "模拟退件的左上角有压痕，请复核。"
MARK = [0, 0, 3, 2]


@pytest.fixture(scope="module")
def lab(tmp_path_factory):
    root = tmp_path_factory.mktemp("mobile")
    with locked(root), Repository(root).live() as env, serve(env.app) as url, ExitStack() as stack:
        users = team(env, with_admin=True)
        with env.freeze, psycopg.connect(env.owner) as c:
            generate(c, 773, "2026-06-01", volume=1000)
            # Use overlapping order IDs for SIM, DESK and another tenant.
            c.execute("""
                insert into ship_p1.sale_order values
                    ('DEMO','1','DEMO','SHOP-A','P1',1,now()),
                    ('DEMO','OTHER','DEMO','SHOP-B','P2',1,now()),
                    ('T2','1','DEMO','SHOP-A','P3',1,now());
                insert into ship_p1.return_case
                    (tenant_id,return_id,platform,shop_id,external_return_no,order_id,
                     kind,status,expected_tracking,reason_code) values
                    ('DEMO','1','DEMO','SHOP-A','R1','1','RETURN_REFUND','IN_REVIEW','[]','S1'),
                    ('DEMO','C2','DEMO','SHOP-B','R2','OTHER','RETURN_REFUND','IN_REVIEW','[]','S1'),
                    ('T2','C3','DEMO','SHOP-A','R3','1','RETURN_REFUND','IN_REVIEW','[]','S1')
            """)
            env.repo.change()
        clients = {}
        for role, info in users.items():
            client = stack.enter_context(
                httpx.Client(
                    base_url=url,
                    trust_env=False,
                    timeout=90,
                    headers={"X-Workbench": "1", "Origin": url, "Sec-Fetch-Site": "same-origin"},
                )
            )
            assert client.post("/identity/login", json=info).status_code == 200
            client.headers["X-User"] = info["username"]
            clients[role] = client
        yield clients, env


def get(client, path, status=200, **query):
    response = client.get(BASE + path, params=query)
    assert response.status_code == status, (path, response.status_code, response.text[:200])
    return response.json()


def case(client, oid, cid=None, source="SIM", status=200):
    return get(client, "case", status, source=source, oid=str(oid), cid=str(oid if cid is None else cid))


def command(row, action, **values):
    key = {k: row[k] for k in ("source", "oid", "cid", "version")}
    return dict(key, command_id=str(uuid4()), action=action, **values)


def post(client, body, status=200, *, exact=False):
    headers = {"Idempotency-Key": body["command_id"]}
    if exact:
        headers["X-Operation-Digest"] = digest(body)
    response = client.post(BASE + "actions", json=body, headers=headers)
    assert response.status_code == status, (body["action"], response.status_code, response.text[:200])
    return response.json()


def test_authenticated_session(lab):
    clients, _ = lab
    m = clients["manage"]
    body = command(case(m, 1), "mark", portion=MARK)
    with httpx.Client(base_url=m.base_url, trust_env=False, headers={"X-Workbench": "1"}) as guest:
        get(guest, "cases", 401, source="SIM", page=1)
        case(guest, 1, status=401)
        post(guest, body, 401)
    url = BASE + "cases?source=SIM&page=1"
    assert m.get(url, headers={"X-User": "other"}).status_code == 401
    assert m.get(url, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert m.post(BASE + "actions", json=body, headers={"X-Workbench": "0"}).status_code == 403


@pytest.mark.parametrize("role", ["admin", "ops", "shipping"])
def test_non_review_staff_denied(lab, role):
    clients, _ = lab
    row = case(clients["manage"], 1)
    get(clients[role], "cases", 403, source="SIM", page=1)
    case(clients[role], 1, status=403)
    post(clients[role], command(row, "mark", portion=MARK), 403)
    post(clients[role], command(row, "note", note=NOTE), 403)


@pytest.mark.parametrize("role", ["returns", "service", "risk", "manage"])
def test_case_pages_and_grams(lab, role):
    clients, _ = lab
    client = clients[role]
    pages = [get(client, "cases", source="SIM", page=i) for i in (1, 2)]
    for i, page in enumerate(pages, 1):
        assert page["page"] == i and page["total"] == 100 and page["size"] == len(page["items"]) == 20
    rows = pages[0]["items"] + pages[1]["items"]
    assert len({(r["oid"], r["cid"]) for r in rows}) == 40
    for row in rows:
        assert FIELDS <= row.keys() and row["source"] == "SIM"
        assert all(isinstance(row[k], str) and row[k] for k in ("oid", "cid", "version", "reference"))
        assert all(row[k] is None or type(row[k]) is int for k in ("sent", "returned"))
    first = case(client, 1)
    assert (first["sent"], first["returned"]) == (2500, 1500)
    assert case(client, 4)["returned"] is None
    for identifier in ("MO-00000001", "MA-00000001", first["reference"], "mo 00000001 / ma 00000001"):
        found = get(client, "cases", source="SIM", page=1, q=identifier)
        assert found["total"] == 1 and found["items"] == [first]


def test_mark_and_note_visibility(lab):
    clients, _ = lab
    intake, reviewer, manager = (clients[k] for k in ("returns", "risk", "manage"))
    initial = case(intake, 2)
    post(intake, command(initial, "note", note=NOTE), 403)
    for role in ("risk", "service"):
        post(clients[role], command(initial, "mark", portion=MARK), 403)
    marked = post(intake, command(initial, "mark", portion=MARK))
    assert marked["portion"] == MARK and marked["version"] != initial["version"]
    saved = post(reviewer, command(case(reviewer, 2), "note", note=NOTE))
    assert saved["note"] == NOTE and saved["portion"] == MARK
    for role in ("manage", "risk", "service"):
        assert case(clients[role], 2)["note"] == NOTE
    private = case(intake, 2)
    assert private["note"] == ""
    listing = get(intake, "cases", source="SIM", page=1, q=private["reference"])
    assert private in listing["items"] and NOTE not in str(listing)
    cleared = post(intake, command(private, "mark", portion=None))
    assert cleared["portion"] is None and cleared["note"] == ""
    assert case(manager, 2)["note"] == NOTE


def test_retries_and_stale_version(lab):
    clients, _ = lab
    client = clients["manage"]
    original = case(client, 3)
    body = command(original, "mark", portion=[3, 2, 3, 2])
    saved = post(client, body)
    assert saved["replayed"] is False and saved["portion"] == body["portion"]
    replay = post(client, body)
    assert replay["replayed"] is True and replay["version"] == saved["version"]
    post(clients["returns"], body, 409)
    post(client, body | {"portion": MARK}, 409)
    post(client, command(original, "note", note=NOTE), 409)
    assert case(client, 3)["version"] == saved["version"]


def test_sibling_claim_and_mismatched_order(lab):
    clients, _ = lab
    client = clients["service"]
    sibling = case(client, 8, 9)
    body = command(case(client, 8), "note", note="验" * 500)
    assert post(client, body)["note"] == body["note"]
    assert case(client, 8, 9)["note"] == sibling["note"] == ""
    case(client, 8, 7, status=404)
    post(client, command(sibling, "note", note=NOTE) | {"cid": "7"}, 404)
    assert case(client, 7)["note"] == ""


def test_scoped_desk_and_source_isolation(lab):
    clients, _ = lab
    m = clients["manage"]
    sim = case(m, 1)
    page = get(m, "cases", source="DESK", page=1)
    assert page["total"] == len(page["items"]) == 1
    desk = case(m, 1, source="DESK")
    assert page["items"] == [desk] and desk["source"] == "DESK"
    assert desk["sent"] is None and desk["returned"] is None
    for oid, cid in (("OTHER", "C2"), ("1", "C3")):
        case(m, oid, cid, source="DESK", status=404)
        post(m, command(desk, "note", note=NOTE) | dict(oid=oid, cid=cid), 404)
    post(m, command(desk, "note", note=NOTE))
    assert case(m, 1, source="DESK")["note"] == NOTE
    assert case(m, 1) == sim


def test_strict_parameters_and_idempotency_key(lab):
    clients, _ = lab
    m = clients["manage"]
    assert m.get(BASE + "cases?source=SIM&source=DESK&page=1").status_code == 422
    for change in (dict(source="unknown"), dict(page=0), dict(tenant="T2")):
        get(m, "cases", 422, **(dict(source="SIM", page=1) | change))
    original = case(m, 10)
    body = command(original, "mark", portion=MARK)
    for headers in ({}, {"Idempotency-Key": str(uuid4())}):
        assert m.post(BASE + "actions", json=body, headers=headers).status_code == 422
    for change in (dict(oid=10), dict(cid=True), dict(version=1), dict(note=NOTE), dict(command_id="x")):
        post(m, body | change, 422)
    for note in ("验" * 501, " leading", "trailing ", "a\rb", False, []):
        post(m, command(original, "note", note=note), 422)
    assert case(m, 10) == original


@pytest.mark.parametrize(
    "portion",
    [
        [-1, 0, 1, 1],
        [0, 0, 4, 2],
        [0, 0, 3, 3],
        [2, 0, 1, 1],
        [0, 2, 2, 1],
        [0, 1, 2],
        [False, 0, 2, 1],
        [0, 0, 1.5, 2],
        "0,0,1,1",
    ],
)
def test_invalid_rectangle(lab, portion):
    clients, _ = lab
    client = clients["returns"]
    post(client, command(case(client, 11), "mark", portion=portion), 422)


def test_competing_reviewers(lab):
    clients, _ = lab
    row = case(clients["manage"], 12)

    def write(role):
        body = command(row, "note", note=NOTE + role)
        headers = {"Idempotency-Key": body["command_id"]}
        return clients[role].post(BASE + "actions", json=body, headers=headers).status_code

    roles = ["service", "risk"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(write, roles))
    assert sorted(outcomes) == [200, 409]
    assert case(clients["manage"], 12)["note"] == NOTE + roles[outcomes.index(200)]


def test_mobile_events_round_trip(lab, tmp_path):
    clients, env = lab
    m = clients["manage"]
    post(m, command(case(m, 13), "note", note=NOTE))
    backup = tmp_path / "mobile-backup"
    query = "select to_jsonb(e) from ship_mobile.mobile_event e order by to_jsonb(e)"
    with env.freeze:
        with psycopg.connect(env.owner) as c:
            expected = c.execute(query).fetchall()
        summary = pg.dump(env.owner, backup)
    assert summary["mobile"]["mobile_event"] == len(expected) > 0
    with temporary() as owner:
        pg.migrate(owner)
        assert pg.restore(owner, backup) == summary
        with psycopg.connect(owner) as c:
            assert c.execute(query).fetchall() == expected


@pytest.mark.parametrize("raw,grams", [("1800.000", 1800), ("0.0", 0), ("23.42", None), ("-1", None)])
def test_verified_whole_grams(raw, grams):
    from pilot.mobile_api import live_weight

    row = dict(purpose="SHIPMENT", integrity="VERIFIED", completeness="COMPLETE", held=False, net=raw)
    assert live_weight([row], True) == grams
    assert live_weight([row], False) is None
    assert live_weight([row, row], True) is None
    assert live_weight([dict(row, held=True)], True) is None


def lookup(client, body, status=200):
    return get(client, "actions", status, **{k: v for k, v in body.items() if k not in ("note", "portion")})


@pytest.fixture(scope="module")
def guarded_cases(tmp_path_factory):
    from tests.dossier_flow import Session
    from tests.s1_cases import bind_return
    from tests.storage_service import order

    root = tmp_path_factory.mktemp("guarded")
    with locked(root), Repository(root).live() as env, serve(env.app) as url, ExitStack() as stack:
        clients = Session(env, url, stack, team(env)).c
        service = clients["service"]
        order(service)
        row, = get(service, "cases", source="DESK")["items"]
        body = command(row, "note", note=NOTE)
        saved = post(service, body)
        oid, cid = row["oid"], row["cid"]
        with env.freeze, psycopg.connect(env.owner) as c:
            c.execute("set local search_path=ship_p1,pg_catalog")
            for sibling, state in (("0031", "CANCELLED"), ("31", "OPEN")):
                c.execute("""insert into return_case(tenant_id,return_id,platform,shop_id,external_return_no,
                    order_id,kind,status,expected_tracking,reason_code)
                    select tenant_id,%s,platform,shop_id,%s,order_id,'REFUND_ONLY',%s,expected_tracking,reason_code
                    from return_case where tenant_id='DEMO' and return_id=%s""", (sibling, sibling, state, cid))
            eid = bind_return(c, oid, cid)
            c.execute("insert into hold values ('DEMO',%s,%s,'sample','operator',now(),now(),null,null)",
                      (uuid4(), eid))
        yield clients, env, body, saved


@pytest.mark.parametrize("reason", ["cancelled", "held"])
@pytest.mark.parametrize("action", ["mark", "note"])
def test_mobile_write_guard(guarded_cases, reason, action):
    clients, env, original, _ = guarded_cases
    client = clients["returns" if action == "mark" else "service"]
    cid = "0031" if reason == "cancelled" else original["cid"]
    # Read after the transition, so a stale-version check alone cannot pass.
    row = case(client, original["oid"], cid, "DESK")
    assert (row["stage"] == "CANCELLED") == (reason == "cancelled")
    data = command(row, action, **(dict(portion=MARK) if action == "mark" else dict(note="invalid update")))
    assert post(client, data, 409)["code"] == "MOBILE_CONFLICT"
    assert lookup(client, data) == {"status": "PENDING"}
    assert case(client, original["oid"], cid, "DESK") == row
    with psycopg.connect(env.owner) as c:
        for table, key in (("ship_mobile.mobile_event", "command"), ("ship_p1.command_log", "idem_key")):
            assert not c.execute(f"select 1 from {table} where {key}=%s", (data["command_id"],)).fetchone()


def test_mobile_guard_preserves_prior_receipt_and_sibling(guarded_cases):
    clients, _, original, saved = guarded_cases
    client = clients["service"]
    current = case(client, original["oid"], original["cid"], "DESK")
    assert current["version"] != saved["version"]
    receipt = {k: v for k, v in saved.items() if k != "replayed"}
    assert lookup(client, original) == dict(status="CONFIRMED", receipt=receipt, current=current)
    assert post(client, original, 409)["code"] == "MOBILE_CONFLICT"
    assert post(client, original, exact=True) == dict(saved, replayed=True)
    valid = case(client, original["oid"], "31", "DESK")
    assert post(client, command(valid, "note", note="still writable"))["note"] == "still writable"


def test_mobile_legacy_replay_after_new_annotation(lab):
    clients, _ = lab
    client = clients["service"]
    body = command(case(client, 18), "note", note="first")
    proof = ("X-Operation-Digest", digest(body))
    for fields in ([("X-Operation-Digest", "a" * 64)], [proof, proof]):
        headers = [("Idempotency-Key", body["command_id"]), *fields]
        assert client.post(BASE + "actions", json=body, headers=headers).status_code == 422
    assert lookup(client, body) == {"status": "PENDING"}
    saved = post(client, body)
    latest = post(clients["risk"], command(saved, "note", note="latest"))
    # Legacy clients display a successful POST directly as the latest row.
    assert post(client, body, 409)["code"] == "MOBILE_CONFLICT"
    assert lookup(client, body) == dict(
        status="CONFIRMED",
        receipt={k: v for k, v in saved.items() if k != "replayed"},
        current={k: latest[k] for k in FIELDS},
    )


def test_annotation_receipt_after_lost_response(lab):
    clients, env = lab
    client = clients["service"]
    row = case(client, 14)
    body = command(row, "note", note="a" * 490 + "🙂\n你好한글かなe\u0301")
    assert len(body["note"]) == 500
    assert lookup(client, body) == {"status": "PENDING"}
    assert case(client, 14) == row
    # Lose the first HTTP response. A later writer must not mask this result.
    client.post(BASE + "actions", json=body, headers={"Idempotency-Key": body["command_id"]})
    first = lookup(client, body)
    assert first["status"] == "CONFIRMED"
    saved = first["receipt"]
    assert saved["note"] == body["note"] and saved["command_id"] == body["command_id"]
    assert saved["base_version"] == row["version"] != saved["version"]
    assert first["current"] == {k: saved[k] for k in FIELDS}
    post(clients["risk"], command(first["current"], "note", note="Later"))
    latest = case(client, 14)
    assert lookup(client, body) == dict(status="CONFIRMED", receipt=saved, current=latest)
    assert post(client, body, exact=True) == dict(saved, replayed=True)
    post(client, dict(body, note="Another"), 409)
    assert case(client, 14) == latest
    with env.freeze, psycopg.connect(env.owner) as c:
        params = (body["command_id"],)
        assert c.execute("select count(*) from ship_mobile.mobile_event where command=%s", params).fetchone() == (1,)
        assert c.execute(
            "select count(*) from ship_p1.command_log where operation='mobile.annotation.v1' and idem_key=%s",
            params,
        ).fetchone() == (1,)
        audit = c.execute(
            """select action,canonical_body from ship_p1.audit_log
               where convert_from(canonical_body,'UTF8')::jsonb->'payload_json'->>'operation'=%s
               order by chain_seq""", params
        ).fetchall()
        assert [r[0] for r in audit] == ["MOBILE_NOTE", "MOBILE_COLLISION"]
        assert all(body["note"].encode() not in bytes(r[1]) for r in audit)
        assert pg.verify(env.owner)["mobile"]["mobile_event"] >= 2


def test_annotation_receipt_permissions_and_binding(lab):
    clients, _ = lab
    m = clients["manage"]
    body = command(case(m, 1), "note", note="Review privately")
    post(m, body)
    lookup(clients["returns"], body, 403)
    lookup(clients["ops"], body, 403)
    for other in ("service", "risk"):
        assert lookup(clients[other], body) == {"status": "PENDING"}
    for change in (dict(source="DESK"), dict(action="mark"), dict(version="0" * 64),
                   dict(oid="2", cid="2"), dict(command_id=str(uuid4()))):
        assert lookup(m, body | change) == {"status": "PENDING"}
    for change in (dict(version="bad"), dict(command_id="bad"), dict(extra="x")):
        lookup(m, body | change, 422)
    with httpx.Client(base_url=m.base_url, trust_env=False, headers={"X-Workbench": "1"}) as guest:
        lookup(guest, body, 401)


def test_annotation_identical_parallel_and_redacted(lab):
    clients, env = lab
    m, intake = clients["manage"], clients["returns"]
    post(m, command(case(m, 16), "note", note="Hidden"))
    body = command(case(intake, 16), "mark", portion=MARK)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(lambda _: post(intake, body), range(2))
    assert {first.pop("replayed"), second.pop("replayed")} == {True, False}
    assert first == second and first["note"] == "" and first["portion"] == MARK
    result = lookup(intake, body)
    assert result["receipt"] == first and result["current"]["note"] == ""
    assert case(m, 16)["note"] == "Hidden"
    with env.freeze, psycopg.connect(env.owner) as c:
        assert c.execute(
            "select count(*) from ship_mobile.mobile_event where command=%s", (body["command_id"],)
        ).fetchone() == (1,)


def test_annotation_receipt_rollback(lab, monkeypatch):
    from pilot import mobile_api

    clients, _ = lab
    m = clients["manage"]
    row = case(m, 17)
    body = command(row, "note", note="No partial write")

    def fail(*args):
        raise RuntimeError("simulated audit outage")

    with monkeypatch.context() as patch:
        patch.setattr(mobile_api, "journal", fail)
        post(m, body, 503)
    assert lookup(m, body) == {"status": "PENDING"}
    assert case(m, 17) == row
