"""Own names for the warehouse, the shop and the stations: the rules, who may change them, and where they show."""

import asyncio
import io
import json
import re
import socket
import threading
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import psycopg
import pytest
from cryptography.exceptions import InvalidTag
from PIL import Image, ImageDraw

from core.common import Problem
from lab.cluster import temporary
from lab.runtime import laboratory
from lab.server import serve
from pilot import appeal_media, appeal_render, delivery, delivery_ops_view, dossier_sheet, site_names
from pilot import net_hub as hub
from pilot import net_node as node
from pilot import net_wire as wire
from pilot.dossier_pack import verify as verify_package
from pilot.identity import Gateway, protect
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from templates.appeal import render
from tests.access_flow import call
from tests.documents_flow import shots, snapshot, source
from tests.dossier_flow import NOTE, Session, photo
from tests.hub_process import local, process
from tests.identity_gateway import MGMT, PASS, check, new_client, provision, send
from tests.trade_center import action
from tools.names_walk import walk
from tools.trade_walk import team

NAMES = {
    "WH1": "华东仓（一期）",
    "SHOP-A": "Tom's & Co.",
    "ST-03": "1 号打包台",
    "ST-04": "ST-04 备用台",
    "RC-02": "拆包台",
}
LONGEST = {
    code: head + "很长的名称一直写到不能再写"[: 16 - len(head)]
    for code, head in zip(site_names.CODES, "甲乙丙丁戊己", strict=True)
}
OLD = {"WH1": "旧仓", "ST-03": "旧台"}


# The rules


@pytest.mark.parametrize(
    ("typed", "kept"),
    [
        ("  华东仓　（一期） ", "华东仓 （一期）"),
        ("１号台Ａ", "1号台A"),
        ("Cafe\u0301 No.1", "Caf\u00e9 No.1"),
        ("A\n\tB", "A B"),
        ("字" * 16, "字" * 16),
        ("x" * 32, "x" * 32),
        (" \u3000\n", None),
        ("st-03", None),
    ],
    ids="spaces width accents breaks chinese latin blank code".split(),
)
def test_a_name_is_kept_as_people_read_it(typed, kept):
    assert site_names.clean({"ST-03": typed}) == ({"ST-03": kept} if kept else {})


@pytest.mark.parametrize(
    ("typed", "code"),
    [
        ("字" * 17, "NAME_LONG"),
        ("x" * 33, "NAME_LONG"),
        ("x" * 5000, "NAME_LONG"),
        ("=1+1", "NAME_MARKS"),
        ("@SUM(A1)", "NAME_MARKS"),
        ("-台", "NAME_MARKS"),
        ('台"1"', "NAME_MARKS"),
        ("台/1", "NAME_MARKS"),
        ("台\\1", "NAME_MARKS"),
        ("<b>台</b>", "NAME_MARKS"),
        ("台\u200b1", "NAME_MARKS"),
        ("台\u202e1", "NAME_MARKS"),
        ("台\x00", "NAME_MARKS"),
        ("台😀", "NAME_MARKS"),
        ("\U00020bb7野家", "NAME_MARKS"),
        ("rc-02", "NAME_TAKEN"),
        ("SHOP-A", "NAME_TAKEN"),
        (7, "NAME_LONG"),
        (None, "NAME_LONG"),
    ],
    ids=(
        "chinese latin endless formula at dash quote slash backslash tag invisible direction zero emoji "
        "rare other-station other-shop number nothing"
    ).split(),
)
def test_a_name_that_could_break_a_page_is_refused(typed, code):
    with pytest.raises(Problem, match=code) as refusal:
        site_names.clean({"ST-03": typed})
    assert refusal.value.field == "ST-03"
    if code in site_names.TROUBLE:
        assert "发货工位" in site_names.explain(refusal.value)


def test_two_stations_never_look_the_same():
    with pytest.raises(Problem, match="NAME_TAKEN") as refusal:
        site_names.clean({"ST-03": "Pack A", "RC-03": "ｐａｃｋ a"})
    assert refusal.value.field == "RC-03"
    assert site_names.clean({"WH1": "同名", "SHOP-A": "同名"}) == {"WH1": "同名", "SHOP-A": "同名"}
    for strange in ({"ST-05": "x"}, ["ST-03"], None):
        with pytest.raises(Problem, match="NAME_FIELDS"):
            site_names.clean(strange)


def test_codes_give_way_to_names_only_where_they_stand():
    assert site_names.swap(NAMES, "WH1 · ST-03 → RC-03") == "华东仓（一期） · 1 号打包台 → RC-03"
    assert site_names.swap(NAMES, "ST-03", True) == site_names.checked(NAMES, "ST-03") == "1 号打包台 ST-03"
    assert site_names.checked(NAMES, "RC-03") == "RC-03"
    assert (
        site_names.place({"ST-03": "x"}) == "" and site_names.place(NAMES) == "华东仓（一期） · Tom's & Co."
    )


# Documents


@pytest.fixture
def drawn(monkeypatch):
    """Every caption with the right edge of its last letter."""
    seen = []
    original = ImageDraw.ImageDraw.text

    def text(self, xy, value, *args, **kw):
        seen.append((value, xy[0] + self.textlength(value, font=kw["font"])))
        return original(self, xy, value, *args, **kw)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    return seen


def review(names, language=""):
    sides = [
        dict(source(purpose, net), station=station)
        for purpose, net, station in (("SHIPMENT", 2500, "ST-03"), ("RETURN", 1500, "RC-02"))
    ]
    return render(snapshot(template="DEMO-PREVIEW-1" + language, sources=sides, names=names), [])


@pytest.mark.parametrize("language", ("", "-EN"), ids=("chinese", "english"))
@pytest.mark.parametrize("names", (NAMES, LONGEST), ids=("usual", "longest"))
def test_review_sheet_shows_the_names_and_nothing_runs_off_the_page(drawn, names, language):
    pdf, png = review(names, language)
    assert pdf.startswith(b"%PDF")
    words = "\n".join(value for value, _ in drawn)
    assert names["WH1"] in words and names["SHOP-A"] in words
    assert names["ST-03"] + " ST-03" in words and names["RC-02"] + " RC-02" in words
    assert max(edge for _, edge in drawn) < 1240


@pytest.mark.parametrize("names", (NAMES, LONGEST), ids=("usual", "longest"))
def test_appeal_sheet_shows_the_names_beside_the_reference(drawn, names):
    spec = dict(ship_g=2500, return_g=1500, refund_only=False, comparable=True, mark="NONE", x=5, y=5)
    spec.update(mask="STANDARD", note="WEIGHT", compact=False, reference="8FA2C01B", names=names)
    appeal_render.draw_summary(spec, shots("ship", "seal", "return"))
    place, edge = next(row for row in drawn if names["WH1"] in row[0])
    assert names["SHOP-A"] in place and edge < 830


def test_sheets_without_names_stay_as_they_were(drawn):
    # The PDF carries the time of day, so compare the pictures.
    assert review({})[1] == render(snapshot(template="DEMO-PREVIEW-1"), [])[1]
    assert not any("ST-03" in value or "WH1" in value for value, _ in drawn)
    order, case = dict(ordered="2026-12-28 21:15", net=2500), dict(kind="REFUND")
    seal = dict(station="ST-03", net_g=2500, receipt="09bf3ba2")
    events = [dict(cid="", action="seal", at="2026-12-29 05:19:32", actor="甲", body=seal)]
    parts = "MO-00000001", "MA-00000001", order, case, events, {"a": b"x"}
    assert dossier_sheet.build(*parts) == dossier_sheet.build(*parts, {})
    page = dossier_sheet.build(*parts, NAMES)
    assert (
        "<b>1 号打包台</b> <code>ST-03</code>" in page and "华东仓（一期） · Tom&#x27;s &amp; Co." in page
    )
    assert "ST-03 · <b>2,500 g</b>" in dossier_sheet.build(*parts)


@pytest.mark.parametrize(
    "names",
    ({"WH1": "=1"}, {"WH1": " 仓"}, {"WH9": "仓"}, {"WH1": ""}, []),
    ids="formula untidy unknown blank list".split(),
)
def test_appeal_sheet_checks_the_names_again(names):
    spec = dict(ship_g=1, return_g=1, refund_only=False, comparable=True, mark="NONE", x=5, y=5)
    spec.update(positions=[1, 2, 3], mask="STRICT", note="SEAL", compact=False, reference="8FA2C01B")
    appeal_media._validate(spec, {})
    with pytest.raises(Problem):
        appeal_media._validate(spec | {"names": names}, {})


# Setup and change, without a permanent store


@pytest.fixture(scope="module")
def door(tmp_path_factory):
    with (
        temporary() as owner,
        laboratory(owner, tmp_path_factory.mktemp("names"), pilot=True) as env,
        ExitStack() as stack,
    ):
        accounts = protect(env, tmp_path_factory.mktemp("names-db") / "accounts.sqlite3")
        url = stack.enter_context(serve(env.app))
        boss = stack.enter_context(new_client(url))
        form = dict(code=accounts.bootstrap, username="boss", display="管理员", password=PASS)
        assert "names" not in check(boss.get("/identity/status"))
        refused = check(
            boss.post("/identity/setup", json=form | {"names": NAMES | {"RC-02": "台/1"}}),
            422,
            "NAME_MARKS",
        )
        assert refused["field"] == "RC-02" and accounts.requires_setup()
        check(boss.post("/identity/setup", json=form | {"names": NAMES}))
        boss.headers["x-user"] = "boss"
        people = dict(boss=boss)
        for name, roles in (("chief", ["SUPERVISOR"]), ("other", ["SUPERVISOR"]), ("packer", ["PACKER"])):
            people[name] = provision(boss, url, name, roles)
            stack.callback(people[name].close)
        yield env, people


def rename(client, names, revision, status=200, code=None):
    return send(
        client, MGMT + "actions", dict(action="NAMES", revision=revision, names=names), status, code
    )


def naming(client):
    return check(client.get(MGMT + "state"))["naming"]


def history(client):
    trail = check(client.get(MGMT + "audit"))
    assert trail["verified"]
    return [event for event in trail["events"] if event["action"] == "SITE_NAMES"]


def test_first_setup_names_every_page(door):
    _, people = door
    assert check(people["packer"].get("/lab/state"))["names"] == NAMES
    assert check(people["packer"].get("/identity/status"))["names"] == NAMES
    assert naming(people["chief"]) == dict(revision=1, names=NAMES, central=False)
    first = history(people["chief"])[-1]
    assert first["actor"] == "boss" and ["ST-03", "", "1 号打包台"] in first["names"]
    check(people["boss"].post("/identity/setup", json=dict(names=OLD)), 422, "FIELDS")
    assert naming(people["chief"])["names"] == NAMES


def test_only_a_supervisor_changes_names_and_every_change_is_recorded(door):
    _, people = door
    chief, before = people["chief"], naming(people["chief"])
    count = len(history(chief))
    for name in ("boss", "packer"):
        rename(people[name], OLD, before["revision"], 403)
    refused = rename(chief, {"ST-04": "字" * 17}, before["revision"], 422, "NAME_LONG")
    assert refused["field"] == "ST-04"
    for body in (
        {},
        {"names": OLD},
        {"revision": True, "names": OLD},
        {"revision": 1, "names": OLD, "x": 1},
    ):
        send(chief, MGMT + "actions", dict(action="NAMES", **body), 422)
    assert naming(chief) == before and len(history(chief)) == count

    # Two supervisors have the page open. The slower one has to look again.
    saved = rename(chief, NAMES | {"ST-03": "靠门的打包台", "RC-02": ""}, before["revision"])
    rename(people["other"], OLD, before["revision"], 409, "STALE_NAMES")
    assert saved["names"] == naming(chief)["names"] and "RC-02" not in saved["names"]
    latest = history(chief)[0]
    assert latest["actor"] == "chief"
    assert latest["names"] == [["ST-03", "1 号打包台", "靠门的打包台"], ["RC-02", "拆包台", ""]]
    assert rename(chief, saved["names"], saved["revision"])["revision"] == saved["revision"]
    assert len(history(chief)) == count + 1


def test_names_return_if_their_record_cannot_be_kept(door, monkeypatch):
    env, people = door
    before = naming(people["chief"])

    def fail(_):
        # By now the names are saved, and the transaction with their record is still open.
        assert site_names.current(env) == OLD
        raise Problem(503, "NO_RECORD")

    monkeypatch.setattr("pilot.management.Jsonb", fail)
    rename(people["chief"], OLD, before["revision"], 503, "NO_RECORD")
    monkeypatch.undo()
    assert naming(people["chief"]) == before and site_names.current(env) == before["names"]


def test_a_server_keeps_its_names_from_strangers(tmp_path):
    from pilot.accounts import Accounts

    store = Accounts(tmp_path / "accounts.sqlite3")
    env = SimpleNamespace(accounts=store, boot="a-b", freeze=threading.Lock(), session="s")
    env.naming = dict(revision=1, values=NAMES)
    seen = []
    for site in (None, object()):
        env.repo = SimpleNamespace(site=site)
        status, body, _ = asyncio.run(call(Gateway(None, env), "/identity/status"))
        assert status == 200
        seen.append(json.loads(body).get("names"))
    assert seen == [NAMES, None]


# The permanent store


@pytest.fixture(scope="module")
def shop(tmp_path_factory):
    """The names were typed in the Windows program, before there was a workbench."""
    home, seed = tmp_path_factory.mktemp("store"), tmp_path_factory.mktemp("program") / site_names.FILE
    site_names.write(seed, OLD)
    with locked(home):
        repo = Repository(home)
        repo.names_seed = seed
        with repo.live() as env, serve(env.app) as url, ExitStack() as stack:
            users = team(env)
            with env.freeze, psycopg.connect(env.owner) as c:
                generate(c, 773, "2026-06-01", 1000)
                repo.change()
            yield Session(env, url, stack, users)


def test_the_workbench_takes_over_the_names_of_the_program(shop):
    manage = shop.c["manage"]
    assert naming(manage) == dict(revision=1, names=OLD, central=False)
    first = history(manage)[-1]
    assert first["actor"] == "system" and first["names"] == [["WH1", "", "旧仓"], ["ST-03", "", "旧台"]]


def test_a_package_keeps_the_names_of_its_time(shop):
    manage, service = shop.c["manage"], shop.c["service"]
    shop.oid = action(service, "create", shop=2, buyer=17, lines=[dict(sku=1, quantity=1)])["oid"]
    shop.collect()
    action(shop.c["shipping"], "sign", oid=shop.oid, revision=2)
    cid = action(service, "claim", oid=shop.oid, revision=3, cents=100, scenario="ONLY")["cid"]

    def package():
        shop.post("service", "submit", cid, note=NOTE, image=photo())
        shop.post("risk", "judge", cid, note=NOTE, confirmed=True, decision="DISPUTE")
        shop.post("service", "request", cid, note=NOTE)
        shop.post("manage", "approve", cid, note=NOTE)
        shop.post("manage", "export", cid)
        event = shop.state()["events"][-1]
        raw = shop.file("manage", event["version"], "dossier.zip")
        with ZipFile(io.BytesIO(raw)) as z:
            page, text = z.read("review.html").decode(), z.read("review.txt").decode("utf-8-sig")
            facts = z.read("case.json").decode()
        return event, raw, page, text, facts

    event, raw, page, text, facts = package()
    assert "旧仓" in page and "<b>旧台</b> <code>ST-03</code>" in page
    assert text.startswith("旧仓 订单与售后证据核对单") and "旧台 ST-03 采集净重" in text
    assert "旧台" not in facts and '"station": "ST-03"' in facts

    before = naming(manage)
    rename(manage, NAMES, before["revision"])
    assert shop.file("manage", event["version"], "dossier.zip") == raw
    assert verify_package(raw, event["pin"])["oid"] == str(shop.oid)

    shop.post("manage", "withdraw", cid, note=NOTE)
    later, fresh, page, text, _ = package()
    assert "Tom&#x27;s &amp; Co." in page and "旧" not in page and "1 号打包台 ST-03 采集净重" in text
    assert verify_package(fresh, later["pin"]) and verify_package(raw, event["pin"])


def test_backup_restart_and_program_agree_on_the_names(shop, tmp_path, monkeypatch):
    repo, manage = shop.repo, shop.c["manage"]
    before = naming(manage)
    rename(manage, NAMES | {"RC-03": "备用拆包台"}, before["revision"])
    names = naming(manage)["names"]
    # The Windows program reads the names of the running workbench and changes nothing.
    assert delivery_ops_view.naming(repo.home) == names
    saved = dict(node="", business=str(repo.home), hub="")
    assert delivery.naming(saved) == dict(names=names, station="")
    monkeypatch.setattr(delivery, "stores", lambda: dict(business=repo.home))
    assert delivery.kept_names() == names
    with repo.env.freeze:
        record = repo.backup("manual", "test")
        repo.materialize(record, tmp_path / "restored")
    business = tmp_path / "restored" / "business"
    assert site_names.unseal(business, repo.key)["values"] == names

    # A start with a damaged file shows the codes. It neither stops nor asks the program again.
    env = SimpleNamespace(root=business, repo=SimpleNamespace(key=repo.key))
    site_names.load(env, repo.names_seed)
    assert site_names.current(env) == names
    (business / site_names.SEALED).write_bytes(b"x" * 90)
    env.naming = None
    site_names.load(env, repo.names_seed)
    assert site_names.current(env) == {}
    with pytest.raises(InvalidTag):
        site_names.unseal(business, repo.key)


# The central PC and its stations


def test_stations_learn_their_names_from_the_central_pc(tmp_path, monkeypatch):
    center, home, ticket = tmp_path / "center", tmp_path / "station", tmp_path / "pair.json"
    local(center)
    hub.issue(center, "ST-04", ticket)
    env = SimpleNamespace(naming=dict(revision=1, values=NAMES), repo=SimpleNamespace(network_home=center))
    with process("server", center):
        wire.enroll(home, ticket)
        with node.station(home) as machine:
            machine.learn()
            assert wire.names(home) is None and not (home / site_names.FILE).exists()
            from pilot import region

            site_names.share(env)
            region.publish(center, region.preset("JP"))
            machine.learn()
            assert region.read_copy(home / region.FILE) == region.preset("JP")
            assert site_names.stored(home / site_names.FILE) == NAMES
            assert delivery.naming(dict(node=str(home), business="", hub="")) == dict(
                names=NAMES, station="ST-04"
            )
            # Clearing the names on the central PC clears them here too.
            env.naming = dict(revision=2, values={})
            site_names.share(env)
            machine.learn()
            assert site_names.stored(home / site_names.FILE) == {}

            # An older central PC does not know the question. The station keeps working with what it has.
            env.naming = dict(revision=3, values=OLD)
            site_names.share(env)
            machine.learn()
            monkeypatch.setattr(node, "names", lambda _: wire._call({}, "/v1/none", "", {}))
            machine.learn()
            assert site_names.stored(home / site_names.FILE) == OLD
            assert machine.poll()["error"] == ""
        row = wire.load(home / "access.json")
        with pytest.raises(Problem, match="NET_AUTH"):
            wire._call(row, wire.NAMES, "0" * 64, dict(station="ST-04", device=row["device"], data={}))


def test_a_station_pc_shows_names_but_cannot_change_them(tmp_path):
    site_names.write(tmp_path / site_names.FILE, NAMES)
    env = SimpleNamespace(repo=SimpleNamespace(node_home=tmp_path, key=b"k" * 32), root=tmp_path / "none")
    site_names.load(env, None)
    assert site_names.state(env) == dict(revision=0, names=NAMES, central=True)
    with pytest.raises(Problem, match="NAME_CENTRAL"):
        site_names.change(env, None, None, OLD, 0)
    (tmp_path / site_names.FILE).write_text("{", encoding="utf8")
    assert site_names.current(env) == {}


# The Windows program


@pytest.fixture
def pc(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(delivery, "check", lambda *_, **__: dict(ok=True, checks=[]))
    monkeypatch.setattr(delivery.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    started = []

    def start(args, env, **_):
        started.append((args, env))
        return SimpleNamespace(stdout=io.BytesIO(), wait=lambda: 0)

    monkeypatch.setattr(delivery.subprocess, "Popen", start)
    return tmp_path, started


def test_first_deployment_hands_the_names_to_the_workbench(pc):
    root, started = pc
    with pytest.raises(ValueError, match="发货工位"):
        delivery.deploy(names={"ST-03": "台/1"})
    assert delivery.profile() is None
    saved = delivery.deploy(names=NAMES)
    assert saved == delivery.profile() and "names" not in saved
    assert delivery.naming(saved) == dict(names=NAMES, station="")
    delivery.launch()
    seed = root / "ShipPilotDeploy" / site_names.FILE
    assert started[-1][1]["SHIP_NAMES"] == str(seed) and site_names.stored(seed) == NAMES


def test_a_central_pc_is_ready_to_tell_its_stations(pc):
    root, _ = pc
    assert delivery.kept_names() is None
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    saved = delivery.deploy("hub", port=port, names=NAMES)
    center = root / "ShipPilotDeploy" / "Hub"
    assert saved["hub"] == str(center) and site_names.stored(center / site_names.FILE) == NAMES
    assert delivery.naming(saved) == dict(names=NAMES, station="")
    hub.issue(center, "ST-03", root / "pair.json")
    assert "华东仓" not in (root / "pair.json").read_text("utf8")


def test_deployment_without_names_stays_as_it_was(pc):
    root, started = pc
    saved = delivery.deploy()
    delivery.launch()
    assert "SHIP_NAMES" not in started[-1][1] and not (root / "ShipPilotDeploy" / site_names.FILE).exists()
    assert delivery.naming(saved) == dict(names={}, station="")


# The pages


def test_simulated_names_have_english():
    """The ledger of simulated orders is written in Chinese. English pages need a name for everything in it."""
    root, han = Path(__file__).resolve().parents[1], "[\u3400-\u9fff]"
    english = json.loads((root / "console/english.json").read_text("utf8"))
    names = set(re.findall(f"'([^']*{han}[^']*)'", (root / "db/trade/generate.sql").read_text("utf8")))
    assert len(names) >= 59 and {"果园直发店", "红富士苹果", "陕西洛川"} < names
    assert not [name for name in names if re.search(han, english.get(name, name))]


def test_names_from_setup_to_audit_in_a_browser(tmp_path):
    result = walk(tmp_path / "browser")
    assert result["passed"] and {"setup-header", "changed-at-once", "audit-old-and-new"} <= set(
        result["notes"]
    )


def test_pictures_of_the_sheets_are_real_pages():
    _, png = review(NAMES)
    with Image.open(io.BytesIO(png)) as page:
        assert page.size == (1240, 1754)
