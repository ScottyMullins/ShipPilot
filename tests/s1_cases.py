"""Cross-view identity checks using an isolated ledger, loopback requests and simulated evidence."""

import io
import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import psycopg
import pytest

from core.common import Problem
from pilot.dossier_actions import note as proof_note

from tests.dossier_flow import NOTE, Session, env_home, lab  # noqa: F401 - pytest fixtures
from tests.trade_center import detail, get, listing


@pytest.fixture(scope="module")
def split_order(lab):
    # Match the offline exercise. Two independent claims on a single shipment.
    with psycopg.connect(lab.repo.env.owner) as c:
        c.execute("set local search_path=ship_trade,pg_catalog")
        c.execute("update trade_shipment set net=2500 where oid=410")
        c.execute("delete from trade_intake where cid=32")
        c.execute("update trade_intake set net=1500 where cid=31")
        c.execute("""update trade_case set oid=410,cents=100,
            kind=case when id=31 then 'RETURN' else 'REFUND' end,
            scenario=case when id=31 then 'SHORT' else 'ONLY' end,
            state=case when id=31 then 'RECEIVED' else 'OPEN' end where id in (31,32)""")
    lab.oid = 410
    return lab


def test_browser_cross_view(split_order):
    # The isolated lab has already authenticated a synthetic account. Supply
    # the browser process with that session in memory only.
    client = split_order.c["manage"]
    subprocess.run(
        ["node", "tests/s1-editor.cjs"], check=True, timeout=180, cwd=Path(__file__).parents[1],
        env=dict(os.environ, TRADE_URL=str(client.base_url), TRADE_SESSION=json.dumps(dict(client.cookies))),
    )
    subprocess.run(
        ["node", "tests/s1_cases.cjs"], check=True, timeout=180, cwd=Path(__file__).parents[1],
        env=dict(os.environ, TRADE_URL=str(client.base_url), TRADE_SESSION=json.dumps(dict(client.cookies))),
    )


@pytest.mark.parametrize("role", ["manage", "shipping", "returns", "risk", "service"])
def test_newest_refund_has_no_measurement(split_order, role):
    client = split_order.c[role]
    order = detail(client, 410)
    assert [(a["id"], a["net"]) for a in order["cases"]] == [(31, 1500), (32, None)]
    row, = listing(client, q="410")["items"]
    assert (row["kind"], row["back_g"]) == ("REFUND", None)
    assert (row["case_id"], row["stage"], row["reason"]) == (32, "OPEN", "ONLY")
    assert ("cents" in row) == (role not in ("shipping", "returns"))


@pytest.mark.parametrize("query", [{"q": "MA-00000031"}, {"q": "SIM-R00000031"}, {"q": "410", "scenario": "SHORT"}])
def test_matching_return_is_one_tuple(split_order, query):
    row, = listing(split_order.c["service"], **query)["items"]
    assert (row["id"], row["case_id"], row["stage"], row["kind"]) == (410, 31, "RECEIVED", "RETURN")
    assert row["back_g"] == 1500 and row["back_g"] - row["out_g"] == -1000


def test_disjoint_filters_do_not_match_other_claim(split_order):
    assert listing(split_order.c["service"], q="MA-00000031", scenario="ONLY")["total"] == 0


def test_proof_note_needs_visible_content():
    for filler in ("\u2800", "\u3164", "\u115f", "\uffa0", "\ufe0f", "\u0301", "\u200b", "\u2060"):
        with pytest.raises(Problem, match="ORDER_FIELDS"):
            proof_note(filler * 4)
    for value in ("abcd", "1234", "a\u0301bc", "Box \U0001f69a", "1\u2800\u2800\u2800"):
        assert proof_note(" " + value + " ") == value


def test_source_and_order_are_mandatory(split_order):
    c = split_order.c["service"]
    assert get(c, "detail", 404, source="DESK", id="410")["code"] == "ORDER_MISSING"
    assert get(c, "detail", 422, source="SIM", id="410.0")["code"] == "ORDER_FIELDS"
    assert split_order.post("service", "submit", 31, oid=415, note=NOTE, image="", status=404)["code"] == "ORDER_CASE_MISSING"
    assert split_order.state(oid=415)["events"] == []


class DeskSession(Session):
    def __init__(self, shared, oid):
        self.c, self.repo, self.oid = shared.c, shared.repo, oid

    def state(self, role="manage", **params):
        return super().state(role, **dict(params, source="DESK"))

    def post(self, *args, **params):
        return super().post(*args, **dict(params, source="DESK"))


def bind_return(c, oid, cid):
    package = c.execute("""select package_id from return_line join parcel_line
        using(tenant_id,package_line_id,order_id) where tenant_id='DEMO' and return_id=%s limit 1""",
        (cid,)).fetchone()[0]
    eid = uuid4()
    c.execute("""insert into evidence(tenant_id,evidence_id,station_id,local_ticket_id,manifest_sha256,
        canonical_manifest,manifest,mapping_version,binding_status,integrity,completeness,missing_items)
        values('DEMO',%s,'RC-02',%s,repeat('0',64),'{}',
            '{"purpose":"RETURN","weight":{"net_weight_g":0}}',1,'BOUND','VERIFIED','COMPLETE','[]')""", (eid, cid))
    c.execute("""insert into binding values ('DEMO',%s,1,%s,%s,%s,now(),null,'sample')""",
              (eid, oid, package, cid))
    return eid


def test_workplace_frozen_and_cancelled_cases(split_order):
    from tests.storage_service import order

    client = split_order.c["service"]
    order(client)
    row, = get(client, "list", source="DESK", q="O-2601")["items"]
    oid = row["id"]
    case, = get(client, "detail", source="DESK", id=oid)["cases"]
    cid = case["id"]
    with psycopg.connect(split_order.repo.env.owner) as c:
        c.execute("set local search_path=ship_p1,pg_catalog")
        c.execute("""insert into return_case(tenant_id,return_id,platform,shop_id,external_return_no,
            order_id,kind,status,expected_tracking,reason_code)
            select tenant_id,'0031',platform,shop_id,'withdrawn',order_id,'REFUND_ONLY','CANCELLED',
            expected_tracking,reason_code from return_case where tenant_id='DEMO' and return_id=%s""", (cid,))
        eid = bind_return(c, oid, cid)
        c.execute("""insert into hold values ('DEMO',%s,%s,'sample','operator',now(),now(),null,null)""", (uuid4(), eid))
    result = get(client, "list", source="DESK", q="0031")["items"]
    assert len(result) == 1 and result[0]["case_id"] == "0031"
    assert not get(client, "list", source="DESK", q="31")["items"]
    assert not get(client, "detail", source="DESK", id=oid)["evidence"]
    state = split_order.state(source="DESK", oid=oid)
    records = {item["cid"]: item["existing"] for item in state["cases"]}
    assert not records["0031"] and len(records[cid]) == 1
    assert records[cid][0]["net"] == "0" and records[cid][0]["held"]
    for key, reason in ((cid, "DOSSIER_HOLD"), ("0031", "DOSSIER_KIND"), ("31", "ORDER_CASE_MISSING")):
        response = split_order.post("service", "submit", key, source="DESK", oid=oid, image="", note=NOTE,
                                   status=404 if key == "31" else 409)
        assert response["code"] == reason
    assert split_order.state(source="DESK", oid=oid)["events"] == []

    # Create a sibling case on the same desk order. The held return material
    # must not leak into the unrelated refund or invalidate its own approval.
    with psycopg.connect(split_order.repo.env.owner) as c:
        c.execute("""insert into ship_p1.return_case(tenant_id,return_id,platform,shop_id,external_return_no,
            order_id,kind,status,expected_tracking,reason_code)
            select tenant_id,'31',platform,shop_id,'active',order_id,'REFUND_ONLY','OPEN',
            expected_tracking,reason_code from ship_p1.return_case where tenant_id='DEMO' and return_id=%s""", (cid,))
    desk = DeskSession(split_order, oid)
    desk.collect()
    desk.post("service", "submit", "31", note=NOTE, image="")
    desk.post("risk", "judge", "31", note=NOTE, decision="DISPUTE", confirmed=True)
    desk.post("service", "request", "31", note=NOTE)
    desk.post("manage", "approve", "31", note=NOTE)
    version = desk.post("manage", "export", "31")["version"]
    response = desk.c["manage"].get("/dossier/file", params=dict(
        source="DESK", oid=oid, version=version, name="dossier.zip"
    ))
    assert response.status_code == 200
    with ZipFile(io.BytesIO(response.content)) as package:
        report = json.loads(package.read("case.json"))
        assert report["source"] == "DESK" and report["cid"] == "31"
        assert report["order"]["case"]["id"] == "31"
        assert "currency" not in report and "Claim amount" not in package.read("review.html").decode()
        assert not report["order"]["case"]["existing"]
        assert not report["order"]["evidence"]
        assert "_legacy_evidence" not in report["order"]
        assert {item["cid"] for item in report["history"]} == {"", "31"}
        assert not any(path.startswith("return/") for path in package.namelist())


def test_legacy_desk_approval_survives_upgrade(lab, monkeypatch):
    from lab.replay import read
    from pilot import dossier_book, dossier_pack
    from tests.identity_floor import post

    oid, cid = "O-LEGACY", "R-LEGACY"
    desk = DeskSession(lab, oid)
    exchanges = read("02")["exchanges"]
    for index in (0, 7):
        entry = exchanges[index]
        body = dict(entry["body"], event_id=str(uuid4()), order_id=oid)
        if index == 0:
            package, = body["packages"]
            body["external_order_no"] = "EXT-O-LEGACY"
            body["packages"] = [dict(package, package_id="P-LEGACY", tracking_no="OUT-LEGACY",
                                     lines=[dict(package["lines"][0], package_line_id="L-LEGACY")])]
        else:
            body.update(return_id=cid, external_return_no="EXT-R-LEGACY", expected_tracking=["IN-LEGACY"],
                        lines=[dict(body["lines"][0], package_line_id="L-LEGACY")])
        post(desk.c["service"], entry["path"], body)
    with psycopg.connect(desk.repo.env.owner) as c:
        c.execute("set local search_path=ship_p1,pg_catalog")
        eid = bind_return(c, oid, cid)

    def legacy_fact(order, case):
        # The pre-upgrade order summary included this return in addition to case.existing.
        record = {k: v for k, v in order.items() if k in (
            "id", "ordered", "lines", "gate_revision", "writable"
        )}
        return dict(record, case=case, evidence=[dict(station="RC-02", integrity="VERIFIED", completeness="COMPLETE")])

    desk.collect()
    desk.collect(cid)
    with monkeypatch.context() as patch:
        patch.setattr(dossier_book, "fact", legacy_fact)
        patch.setattr(dossier_pack, "fact", legacy_fact)
        desk.post("service", "submit", cid, note=NOTE, image="")
        desk.post("risk", "judge", cid, note=NOTE, decision="DISPUTE", confirmed=True)
        desk.post("service", "request", cid, note=NOTE)
        desk.post("manage", "approve", cid, note=NOTE)
        version = desk.post("manage", "export", cid)["version"]
        params = dict(source="DESK", oid=oid, version=version, name="dossier.zip")
        before = desk.c["manage"].get("/dossier/file", params=params)
        assert before.status_code == 200

    state = desk.state()
    assert state["version"] == version and state["cases"][0]["stage"] == "APPROVED"
    assert not get(desk.c["manage"], "detail", source="DESK", id=oid)["evidence"]
    after = desk.c["manage"].get("/dossier/file", params=params)
    assert after.status_code == 200 and after.content == before.content
    with psycopg.connect(desk.repo.env.owner) as c:
        c.execute("""insert into ship_p1.hold values ('DEMO',%s,%s,'sample','operator',now(),now(),null,null)""",
                  (uuid4(), eid))
    assert desk.state()["cases"][0]["stage"] != "APPROVED"
    assert desk.c["manage"].get("/dossier/file", params=params).status_code == 409


def test_two_independent_exports(split_order):
    lab = split_order
    lab.collect()
    lab.collect(31)
    for cid in ("31", "32"):
        lab.post("service", "submit", cid, note=NOTE, image="")
        lab.post("risk", "judge", cid, decision="AGREE", confirmed=True, note=NOTE)
        lab.post("service", "request", cid, note=NOTE)
        lab.post("manage", "approve", cid, note=NOTE)
        version = lab.post("manage", "export", cid)["version"]
        with ZipFile(io.BytesIO(lab.file("manage", version, "dossier.zip"))) as package:
            report = json.loads(package.read("case.json"))
            assert report["cid"] == cid and report["oid"] == "410"
            assert report["currency"] == "USD"
            assert "USD 1.00" in package.read("review.txt").decode("utf-8-sig")
            html = package.read("review.html").decode()
            assert "USD 1.00" in html
            assert ("Listed return weight" in html) == (cid == "31")
            case = report["order"]["case"]
            assert case["id"] == int(cid)
            assert case["net"] == (1500 if cid == "31" else None)
            assert "cases" not in report["order"]
            assert any(p.startswith("shipping/") for p in package.namelist())
            assert any(p.startswith("return/") for p in package.namelist()) == (cid == "31")
