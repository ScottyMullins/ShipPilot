"""Isolated enterprise HTTPS with a local, bounded provider double. Never calls a live model."""

import base64
import hashlib
import io
import json
import time
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from PIL import Image

from core.common import Problem
from pilot import advice_model as model
from pilot import inspection_media as media
from pilot import inspection_risk as risk
from pilot import inspection_store as store
from pilot.hosting_cost import Ledger
from tests import enterprise_sites as sites
from tests.business_files import movie, photo
from tests.business_flow import MANUAL, URL, WEIGHT, attach, cmd, do, get, ok

transport = model.cloud
TARIFF = dict(currency="USD", in_rate=1000000, out_rate=2000000, reserve=50000, month_limit=2000000)


def picture(uid, ms=None):
    return dict(id=uid, ms=ms, crop=[0, 0, 100, 100], masks=[[0, 0, 10, 10]])


def observed(i, **kw):
    return {
        **model.EXAMPLE,
        "slot": i,
        "product": "APPLE",
        "confidence": "HIGH",
        "quality": "CLEAR",
        "count": 2,
        "mark": "NORMAL",
        "package": "INTACT",
        "defect": "NONE",
        **kw,
    }


class MockSender:
    def __init__(self):
        self.sent = []
        self.hook = None

    def __call__(self, pictures, *, business):
        assert business
        self.sent.append(pictures)
        if self.hook:
            self.hook()
        return dict(
            frames=[observed(i + 1) for i in range(len(pictures))],
            elapsed_ms=10,
            tokens=120,
            usage=dict(prompt_tokens=70, completion_tokens=50, total_tokens=120),
        )


def seed(s, home):
    sites.initialize(s)
    s.repo.meter = Ledger(home, TARIFF)
    m = s.people["supervisor1"][0]
    secret = sites.password()
    sites.create(s.env.accounts, s.admin, "review1", "RISK", secret)
    r = s.login(dict(username="review1", password=secret))
    new = sites.password()
    ok(r.post("/identity/password", json=dict(current=secret, password=new)))
    s.people["review1"] = (r, new)
    cmd(m, "configure", dict(enabled=True, members=list(s.people), revision=1))
    for client, _ in s.people.values():
        client.headers.update({"X-Business-Mode": "BUSINESS", "X-Business-Scope": "2"})
    return SimpleNamespace(m=m, r=r, a=s.people["agent1"][0], s=s, other=s.people["second1"][0])


def configure(m, on=True, daily=30):
    info = ok(m.get(URL + "inspection"))
    return cmd(m, "inspect-policy", dict(enabled=on, revision=info["revision"], daily=daily))


def setup_order(lab, ref, *, video=False, claim=""):
    m = lab.m
    cmd(lab.a, "create", dict(MANUAL, order_no=ref, product="Apple"))
    do(m, "weight", ref, 1, WEIGHT)
    attach(m, ref, 2, photo("JPEG"), "jpg")
    if video:
        attach(m, ref, 3, movie(), "mp4")
    if claim:
        do(m, "seal", ref, 3)
        do(lab.a, "claim", ref, 4, "Item damage", claim)
        do(m, "weight", ref, 5, dict(WEIGHT, gross_g=320), claim)
        attach(m, ref, 6, photo(), "png", claim)
    doc = get(m, ref)
    selection = [picture(f["id"], 300 if f["kind"] == "mp4" else None) for f in doc["ship"]["media"]]
    if claim:
        selection.append(picture(doc["claims"][claim]["intake"]["media"][0]["id"]))
    return dict(ref=ref, claim=claim, revision=doc["revision"], selection=selection)


def preview(m, data):
    res = ok(m.post(URL + "inspect-preview", json=data))
    return dict(
        **{k: data[k] for k in ("ref", "claim", "revision")},
        permit=res["permit"],
        signature=res["signature"],
        confirm=True,
        privacy=True,
    ), res["images"]


def current(client, ref, claim="", rev=None):
    return ok(
        client.get(
            URL + "inspection",
            params=dict(ref=ref, claim=claim, revision=rev or get(client, ref)["revision"]),
        )
    )


def wait(client, ref, claim="", state="DONE"):
    end = time.monotonic() + 15
    while True:
        job = current(client, ref, claim)["jobs"][0]
        if job["status"] == state:
            return job
        assert job["status"] in store.ACTIVE and time.monotonic() < end, (job["status"], job["issue"])
        time.sleep(0.1)


@pytest.fixture(scope="module")
def lab(tmp_path_factory):
    home = tmp_path_factory.mktemp("host")
    with pytest.MonkeyPatch.context() as patch:
        stub = MockSender()
        patch.setattr(model, "cloud", stub)
        patch.setattr(model, "_CREDENTIALS", ("stand-in", "not-used"))
        patch.setenv("SHIP_AI_CLOUD", "1")
        patch.setenv("SHIP_AI_DAILY", "30")
        with sites.lab(home, sites.profile()) as s:
            case = seed(s, home)
            case.stub = stub
            configure(case.m)
            yield case


def test_shipping_comparison_review_and_receipt(lab):
    m, r = lab.m, lab.r
    b = setup_order(lab, "CASE1", claim="R1")
    x, img = preview(m, b)
    key = str(uuid4())
    assert cmd(m, "inspect-send", x, command=key)["job"] == key
    item = wait(r, "CASE1", "R1")
    assert item["result"]["points"] == {"WEIGHT": 15}
    assert item["result"]["observed"]["RETURN"]["net_g"] == 210
    assert item["can_review"] and item["actor"] == "supervisor1"
    assert [base64.b64decode(i) for i in img] == lab.stub.sent[-1]
    before = len(lab.stub.sent)
    assert cmd(m, "inspect-send", x, command=key)["replayed"]
    cmd(m, "inspect-send", x, 409)
    assert len(lab.stub.sent) == before
    target = dict(job=key, ref="CASE1", claim="R1", revision=7)
    opened = ok(r.post(URL + "inspect-view", json=target))
    assert opened["images"] == img
    review = dict(
        target,
        decision="MORE_EVIDENCE",
        note="Weigh again",
        receipt=opened["receipt"],
        expires=opened["expires"],
    )
    cmd(r, "inspect-review", dict(review, receipt=""), 409)
    sender = ok(m.post(URL + "inspect-view", json=target))
    cmd(r, "inspect-review", dict(review, receipt=sender["receipt"], expires=sender["expires"]), 409)
    cmd(r, "inspect-review", dict(review, expires=0), 409)
    cmd(m, "inspect-review", review, 403)
    cmd(lab.other, "inspect-review", review, 403)
    cmd(r, "inspect-review", review)
    cmd(r, "inspect-review", review, 409)
    assert current(m, "CASE1", "R1")["jobs"][0]["reviewer"] == "review1"
    assert get(m, "CASE1")["claims"]["R1"]["state"] == "RECEIVING"
    assert ok(m.get(URL + "inspection"))["spend"]["business"]["fee"] >= 170
    with psycopg.connect(lab.s.env.owner) as db:
        store.reconcile(db)


def test_review_bound_to_exact_job(lab):
    m, r = lab.m, lab.r
    jobs = []
    for ref in ("READ-ONE", "READ-TWO"):
        b = setup_order(lab, ref)
        job = cmd(m, "inspect-send", preview(m, b)[0])["job"]
        wait(r, ref)
        jobs.append(dict(ref=ref, claim="", revision=3, job=job))
    opened = ok(r.post(URL + "inspect-view", json=jobs[0]))
    review = dict(
        jobs[1], decision="AGREE", note="Checked", receipt=opened["receipt"], expires=opened["expires"]
    )
    cmd(r, "inspect-review", review, 409)
    assert current(r, "READ-TWO")["jobs"][0]["status"] == "DONE"
    key = ok(r.post(URL + "inspect-view", json=jobs[1]))
    cmd(r, "inspect-review", dict(review, expires=key["expires"], receipt=key["receipt"], note="  "), 422)


def test_order_independent_deduplication(lab):
    data = setup_order(lab, "ORDERING", video=True)
    cmd(lab.m, "inspect-send", preview(lab.m, data)[0])
    wait(lab.r, "ORDERING")
    n = len(lab.stub.sent)
    data["selection"].reverse()
    cmd(lab.m, "inspect-send", preview(lab.m, data)[0], 409)
    assert len(lab.stub.sent) == n


def test_video_and_metadata(lab):
    b = setup_order(lab, "VIDEO", video=True)
    x, images = preview(lab.m, b)
    views = x["permit"]["views"]
    assert views[1]["ms"] == 300 and views[0]["ms"] is None
    for v, data in zip(views, images, strict=True):
        raw = base64.b64decode(data)
        assert hashlib.sha256(raw).hexdigest() == v["sha256"]
        with Image.open(io.BytesIO(raw)) as im:
            assert im.format == "JPEG" and not im.getexif() and max(im.getpixel((3, 3))) <= 10
    spec = b["selection"][1]
    spec["ms"] = 700
    ok(lab.m.post(URL + "inspect-preview", json=b), 422)
    spec["ms"] = 0
    b["selection"].append(dict(spec, ms=400))
    assert len(preview(lab.m, b)[1]) == 3


def test_no_cross_claim_or_missing_pair(lab):
    b = setup_order(lab, "PAIR", claim="REUSED")
    another = setup_order(lab, "ANOTHER", claim="REUSED")
    for selection, status in (
        (b["selection"][:1], 422),
        (b["selection"][1:], 422),
        (another["selection"], 404),
        (b["selection"] * 2, 422),
        ([], 422),
        (b["selection"] * 3, 422),
    ):
        ok(lab.m.post(URL + "inspect-preview", json=dict(b, selection=selection)), status)
    ok(lab.m.post(URL + "inspect-preview", json=dict(b, claim="")), 404)
    ok(lab.m.post(URL + "inspect-preview", json=dict(b, claim="missing")), 404)


def test_no_implicit_permission(lab):
    b = setup_order(lab, "GRANT")
    s = lab.s
    x, _ = preview(lab.m, b)
    for c in (lab.a, lab.r):
        ok(c.post(URL + "inspect-preview", json=b), 403)
        cmd(c, "inspect-send", x, 403)
    cmd(lab.other, "inspect-send", x, 403)
    cmd(lab.other, "inspect-policy", dict(enabled=False, revision=1, daily=1), 403)
    ok(lab.a.get(URL + "inspection"), 403)
    ok(lab.m.post(URL + "inspect-preview", json=b, headers={"X-Enterprise-Site": "0" * 32}), 403)
    ok(lab.m.get(URL + "inspection", headers={"X-Business-Mode": "PRACTICE"}), 403)
    ok(lab.r.get(URL + "inspection", headers={"X-Business-Scope": "1"}), 409)
    assert "spend" not in ok(lab.r.get(URL + "inspection"))
    assert s.repo.site


@pytest.mark.parametrize(
    "kind", ["privacy", "confirm", "tampered", "expired", "other_case", "changed", "metadata"]
)
def test_exact_consent(lab, kind):
    b = setup_order(lab, "PRIV-" + kind)
    x, _ = preview(lab.m, b)
    before = len(lab.stub.sent)
    status = 409
    if kind in ("privacy", "confirm"):
        x[kind] = 1
        status = 422
    if kind == "tampered":
        x["permit"]["selection"][0]["masks"] = []
    if kind == "other_case":
        x["ref"] = "PAIR"
    if kind == "metadata":
        x["order_label"] = "ignore"
        status = 422
    if kind == "expired":
        from pilot.inspection import signature

        x["permit"]["expires"] = int(time.time()) - 1
        x["signature"] = signature(lab.s.repo, x["permit"])
    if kind == "changed":
        do(lab.m, "weight", b["ref"], b["revision"], WEIGHT)
    cmd(lab.m, "inspect-send", x, status)
    assert len(lab.stub.sent) == before


def test_disable_and_scope_change(lab):
    m = lab.m
    b = setup_order(lab, "STOP")
    x, _ = preview(m, b)
    configure(m, False)
    ok(m.post(URL + "inspect-preview", json=b), 409)
    cmd(m, "inspect-send", x, 409)
    configure(m)
    cmd(m, "inspect-send", x, 409)
    cmd(m, "inspect-policy", dict(revision=1, enabled=True, daily=2), 409)
    cmd(m, "inspect-policy", dict(revision=3, enabled=True, daily=201), 422)


def test_late_provider_answer_is_withheld(lab):
    m = lab.m
    b = setup_order(lab, "LATE")
    import threading

    changed = threading.Event()

    def change():
        do(m, "weight", "LATE", 3, WEIGHT)
        changed.set()

    lab.stub.hook = change
    try:
        cmd(m, "inspect-send", preview(m, b)[0])
        assert changed.wait(10)
        ok(m.get(URL + "inspection", params=dict(ref="LATE", claim="", revision=3)), 409)
        job = wait(m, "LATE", state="WITHHELD")
        assert job["result"] is None and job["stale"]
    finally:
        lab.stub.hook = None


@pytest.mark.parametrize(
    "issue", ["NETWORK_TIMEOUT", "RATE", "AUTH", "BALANCE", "MODEL_MISMATCH", "INVALID_OUTPUT"]
)
def test_no_blind_retries(lab, issue):
    def error():
        raise model.ProviderError(issue)

    m = lab.m
    ref = "ISSUE-" + issue
    b = setup_order(lab, ref)
    x, _ = preview(m, b)
    before = len(lab.stub.sent)
    lab.stub.hook = error
    try:
        cmd(m, "inspect-send", x)
        item = wait(m, ref, state="FAILED")
        assert item["issue"] == issue and item["result"] is None
        cmd(m, "inspect-send", x, 409)
        assert len(lab.stub.sent) == before + 1
    finally:
        lab.stub.hook = None


def test_count_and_money_limits(lab):
    m = lab.m
    meter = lab.s.repo.meter
    b = setup_order(lab, "LIMIT")
    configure(m, True, 1)
    try:
        if not meter.summary()["today"]:
            meter.book("reserved", 10)
            meter.finish("reserved", None, False)
        cmd(m, "inspect-send", preview(m, b)[0], 429)
        assert "AI_BUDGET" in ok(m.get(URL + "inspection"))["spend"]["alerts"]
    finally:
        configure(m)
    cap = meter.cap
    try:
        meter.cap = 100
        cmd(m, "inspect-send", preview(m, b)[0], 429)
        assert "AI_COST" in ok(m.get(URL + "inspection"))["spend"]["alerts"]
    finally:
        meter.cap = cap


def test_concurrent_commands_and_queue_cancel(lab):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    m = lab.m
    x, _ = preview(m, setup_order(lab, "RACE"))
    other, _ = preview(m, setup_order(lab, "CANCEL"))
    began, release = threading.Event(), threading.Event()

    def hold():
        began.set()
        assert release.wait(10)

    lab.stub.hook = hold
    before = len(lab.stub.sent)
    try:
        with ThreadPoolExecutor(2) as pool:
            key = str(uuid4())
            results = list(pool.map(lambda _: cmd(m, "inspect-send", x, command=key), range(2)))
        assert sum("replayed" in v for v in results) == 1 and began.wait(4)
        job = cmd(m, "inspect-send", other)["job"]
        cmd(m, "inspect-cancel", dict(ref="CANCEL", claim="", revision=3, job=job))
        cmd(m, "inspect-cancel", dict(ref="RACE", claim="", revision=3, job=key), 409)
        assert current(m, "CANCEL")["jobs"][0]["status"] == "CANCELLED"
    finally:
        lab.stub.hook = None
        release.set()
    wait(m, "RACE")
    assert len(lab.stub.sent) == before + 1
    with psycopg.connect(lab.s.env.owner) as db:
        store.reconcile(db)


@pytest.mark.parametrize(
    "bad", [[1, 1, 100, 100], [-1, 0, 20, 20], [0, 0, True, 100], [0, 0, 1, 1], [0, 0, 10.5, 20], None]
)
def test_crop_bounds(bad):
    with pytest.raises(Problem):
        media.rectangle(bad, 10)


def test_privacy_barcode_and_metadata(monkeypatch):
    import zxingcpp

    im = Image.new("RGB", (240, 300), "red")
    im.info["comment"] = b"private metadata"
    redacted = media.redact(im, [20, 30, 60, 60], [[20, 30, 15, 15]])
    assert b"private metadata" not in redacted
    with Image.open(io.BytesIO(redacted)) as o:
        assert o.size == (144, 180) and max(o.getpixel((2, 2))) <= 10
    monkeypatch.setattr(zxingcpp, "read_barcodes", lambda *_: [object()])
    with pytest.raises(Problem, match="INSPECT_LABEL"):
        media.redact(im, [0, 0, 100, 100], [])


def test_disagreement_and_abstention():
    doc = dict(
        details=dict(lines=[dict(product="Apple", quantity=2)], expected_g=200),
        ship=dict(weight=dict(net_g=200)),
        claims={"R": dict(intake=dict(weight=dict(net_g=100)))},
    )

    def compare(*frames):
        return risk.report(
            doc, "R", [dict(side="SHIP")] * 2 + [dict(side="RETURN")], dict(frames=frames, elapsed_ms=3)
        )

    assert compare(observed(1), observed(2), observed(3))["observed"]["SHIP"]["count"] == 2
    assert compare(model.EXAMPLE, model.EXAMPLE, model.EXAMPLE)["score"] is None
    result = compare(
        observed(1), observed(2), observed(3, product="FOOD", count=1, package="WET", defect="LEAK")
    )
    assert result["score"] == 100 and result["band"] == "HIGH"
    assert set(result["points"]) == {"DAMAGE", "COUNT", "PACKAGE", "PRODUCT", "WEIGHT"}
    result = compare(observed(1), observed(2, count=1), observed(3))
    assert "CONFLICT" in result["points"] and "COUNT" not in result["points"]


def test_locked_request_and_parser(monkeypatch):
    import httpx

    real = httpx.Client

    def check(req):
        data = json.loads(req.content)
        assert data["model"] == "gpt-6.3-astra" and data["reasoning_effort"] == "xhigh"
        assert data["messages"][0]["content"] == risk.PROMPT
        assert len(data["messages"][1]["content"]) == 2
        return httpx.Response(
            200,
            json=dict(
                model="gpt-6.3-astra",
                usage=dict(total_tokens=50),
                choices=[
                    dict(
                        finish_reason="stop",
                        message=dict(
                            role="assistant", content=json.dumps(dict(frames=[observed(1, product="BOOK")]))
                        ),
                    )
                ],
            ),
        )

    monkeypatch.setattr(model, "_CREDENTIALS", ("https://example.invalid/vision", "unused"))
    monkeypatch.setenv("SHIP_AI_CLOUD", "1")
    monkeypatch.setenv("SHIP_AI_DAILY", "30")
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(check), **kw))
    result = transport([photo("JPEG")], business=True)
    assert not result["effort_echoed"] and result["frames"][0]["product"] == "BOOK"
    with pytest.raises(model.ProviderError):
        model.parse(json.dumps(dict(frames=[observed(1, detail="arbitrary")])), 1, business=True)


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        ("rate", "RATE"),
        ("timeout", "NETWORK_TIMEOUT"),
        ("redirect", "UNAVAILABLE"),
        ("offline", "NETWORK"),
        ("model", "MODEL_MISMATCH"),
        ("effort", "EFFORT_MISMATCH"),
        ("identifier", "INVALID_OUTPUT"),
        ("missing", "INVALID_OUTPUT"),
        ("truncated", "INCOMPLETE"),
    ],
)
def test_provider_contract_and_failures(monkeypatch, fault, expected):
    import httpx

    real = httpx.Client
    calls = []

    def check(req):
        calls.append(req)
        if fault == "rate":
            return httpx.Response(429)
        if fault == "timeout":
            raise httpx.ReadTimeout("interrupted")
        if fault == "offline":
            raise httpx.ConnectError("offline")
        if fault == "redirect":
            return httpx.Response(307, headers={"Location": "https://example.invalid/other"})
        row = observed(1, code="SEAL-AA" if fault == "identifier" else None, confidence="LOW")
        body = dict(frames=[] if fault == "missing" else [row])
        return httpx.Response(
            200,
            json=dict(
                model="other" if fault == "model" else model.MODEL,
                reasoning_effort="medium" if fault == "effort" else "xhigh",
                usage=dict(total_tokens=50),
                choices=[
                    dict(
                        finish_reason="length" if fault == "truncated" else "stop",
                        message=dict(role="assistant", content=json.dumps(body)),
                    )
                ],
            ),
        )

    monkeypatch.setattr(model, "_CREDENTIALS", ("https://example.invalid/vision", "unused"))
    monkeypatch.setenv("SHIP_AI_CLOUD", "1")
    monkeypatch.setenv("SHIP_AI_DAILY", "30")
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(check), **kw))
    with pytest.raises(model.ProviderError) as problem:
        transport([photo("JPEG")], business=True)
    assert str(problem.value) == expected and len(calls) == 1


def test_queued_recovery_and_snapshot(tmp_path, monkeypatch):
    from tests.storage_resilience import configure as volume

    home = tmp_path / "installation"
    profile = sites.profile()
    sender = MockSender()
    monkeypatch.setattr(model, "cloud", sender)
    monkeypatch.setattr(model, "_CREDENTIALS", ("stand-in", "unused"))
    monkeypatch.setenv("SHIP_AI_CLOUD", "1")
    monkeypatch.setenv("SHIP_AI_DAILY", "30")
    with sites.lab(home, profile) as s:
        actors = seed(s, home)
        m = actors.m
        assert not ok(m.get(URL + "inspection"))["enabled"]
        data = setup_order(actors, "RESTORE")
        ok(m.post(URL + "inspect-preview", json=data), 409)
        configure(m)
        volume(s, tmp_path / "store")
        cmd(m, "retention", dict(ref="RESTORE", operation="freeze", reason="hold", revision=3, version=0))
        ok(m.post(URL + "inspect-preview", json=data), 409)
        cmd(
            m,
            "retention",
            dict(ref="RESTORE", operation="unfreeze", reason="cleared", revision=3, version=1),
        )
        x, _ = preview(m, data)
        from unittest.mock import patch

        with patch.object(s.repo.inspection_wake, "set"):
            job = cmd(m, "inspect-send", x)["job"]
        with s.env.freeze:
            with psycopg.connect(s.env.owner) as db:
                assert store.active(db) == [(job, "QUEUED")]
                store.record(db, job, "SENDING")
            snap = s.repo.backup("manual")
            s.repo.drill(snap, "tester")
            assert snap["drill"]["consistent"]
    with sites.lab(home, profile, first=False) as s:
        with psycopg.connect(s.env.owner) as db:
            assert store.history(db, job)[-1]["state"] == "INTERRUPTED"
            assert not store.active(db) and not sender.sent
            store.reconcile(db)
            db.execute("update ship_inspection.inspection_event set checksum='bad' where seq=1")
            with pytest.raises(RuntimeError, match="INSPECTION_INTEGRITY"):
                store.reconcile(db)
            db.rollback()
            db.execute("delete from ship_inspection.inspection_event where job=%s", (job,))
            with pytest.raises(RuntimeError, match="INSPECTION_INTEGRITY"):
                store.reconcile(db)
            db.rollback()


def test_inspection_browser(tmp_path, monkeypatch):
    import subprocess

    monkeypatch.setattr(model, "cloud", MockSender())
    monkeypatch.setattr(model, "_CREDENTIALS", ("stand-in", "unused"))
    monkeypatch.setenv("SHIP_AI_CLOUD", "1")
    monkeypatch.setenv("SHIP_AI_DAILY", "30")
    home = tmp_path / "browser"
    with sites.lab(home, sites.profile()) as s:
        agents = seed(s, home)
        setup_order(agents, "ALPHA-27", video=True)
        payload = dict(
            url=s.url,
            pin=s.pin,
            manager=dict(
                name="supervisor1",
                password=s.people["supervisor1"][1],
                otp=sites.otp(s.seeds["supervisor1"], 1),
            ),
            risk=dict(name="review1", password=s.people["review1"][1]),
        )
        subprocess.run(
            ["node", "tests/inspection-ui.cjs"],
            input=json.dumps(payload),
            text=True,
            check=True,
            timeout=150,
        )
