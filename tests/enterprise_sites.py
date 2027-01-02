"""Customer sites are isolated even when all human identifiers collide."""

import base64
import hashlib
import io
import ipaddress
import json
import secrets
import ssl
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from functools import partial
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
import psycopg
import pytest
import uvicorn

from core.common import Problem
from lab.server import serve
from pilot import enterprise as e
from pilot import persist_identity as identity
from pilot.accounts import Accounts
from pilot.business_proof import verify
from pilot.hosted import Boundary, Site
from pilot.net_hub import create_cert, ser, x509
from pilot.persist_service import Repository, locked
from tests.business_files import photo
from tests.business_flow import MANUAL, URL, WEIGHT, attach, cmd, do, get, ok


def profile(name="alpha"):
    return dict(
        tenant=name.upper(),
        shop="SHOP-A",
        warehouse="WEST",
        custodian="supervisor1",
        site_id=uuid4().hex,
        domain=name + ".example.org",
        country="US",
    )


def site_for(site):
    return Site(
        dict(domain=site["domain"], enterprise=site, allow=["192.0.2.0/24"], daily=1, tariff=None),
        secrets.token_hex(32),
    )


def password():
    return secrets.token_hex(16)


def otp(seed, offset=0):
    return e.code(seed, int(time.time()) // 30 + offset).decode()


def enroll(accounts, name, seed, replace=False):
    with accounts._db() as db:
        rev = db.execute("select revision from accounts where username=?", (name,)).fetchone()[0]
        accounts.factors.enroll(db, name, rev, seed, otp(seed, -1), replace=replace)


def create(accounts, admin, name, role, secret):
    return accounts.dispatch(
        "create",
        dict(
            username=name,
            password=secret,
            display=name,
            expires_at=None,
            roles=[role],
            reason="New employee",
        ),
        admin,
    )[0]


@pytest.mark.parametrize(
    "field,value",
    [
        ("domain", "wrong.example.org/desk"),
        ("domain", "http://bad.example.org"),
        ("tenant", "DEMO"),
        ("tenant", "ACME/TEST"),
        ("tenant", ""),
        ("warehouse", " WH1"),
        ("shop", "ONE\n"),
        ("country", "ZZ"),
        ("site_id", "0" * 32),
        ("site_id", True),
        ("custodian", "system"),
        ("custodian", "Boss"),
        ("debug", "on"),
    ],
)
def test_invalid_config(field, value):
    with pytest.raises((ValueError, Problem)):
        site_for(dict(profile(), **{field: value}))


def test_host_must_match():
    with pytest.raises(ValueError, match="SITE_MISMATCH"):
        Site(
            dict(enterprise=profile(), domain="other.example.org", daily=1, tariff=None, allow=[]),
            secrets.token_hex(32),
        )


def test_time_vector_and_window():
    key = b"12345678901234567890"
    assert e.counter(key, "287082", 0, 59) == 1
    assert e.counter(key, "287082", 1, 59) is None
    assert e.counter(key, "287082", 0, 90) is None
    for bad in ("", " 287082", "２８７０８２", "287082\n", 287082, None, []):
        assert e.counter(key, bad, 0, 59) is None


@pytest.fixture
def account(tmp_path):
    path = tmp_path / "people.db"
    a = Accounts(path)
    site = profile()
    install = uuid4().hex
    identity.migrate(path, install, allow_legacy=True, profile=site)
    a.factors = e.Factors(site, secrets.token_bytes(32), install)
    b = dict(username="owner1", password=password())
    a.dispatch("setup", dict(b, display="Account operator", code=a.bootstrap))
    return a, b, site, install


def test_required_and_single_use(account):
    a, b, _, _ = account
    with pytest.raises(Problem, match="INVALID_LOGIN"):
        a.dispatch("login", b)
    seed = secrets.token_bytes(20)
    enroll(a, b["username"], seed)
    with pytest.raises(Problem, match="INVALID_LOGIN"):
        a.dispatch("login", dict(b, otp=otp(seed, -1)))
    body = dict(b, otp=otp(seed))

    def attempt(_):
        try:
            return a.dispatch("login", body)[0]
        except Problem as ex:
            assert ex.code == "INVALID_LOGIN"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [1, 2]))
    assert len([r for r in results if r]) == 1
    assert seed not in a.path.read_bytes()
    with a._db() as db:
        assert db.execute("select count(*) from sessions").fetchone()[0] == 1


def test_replacement_and_optional_factor(account):
    a, b, _, _ = account
    seed = secrets.token_bytes(20)
    enroll(a, b["username"], seed)
    _, token = a.dispatch("login", dict(b, otp=otp(seed)))
    create(a, token, "helper1", "PACKER", b["password"])
    worker = dict(b, username="helper1")
    _, old = a.dispatch("login", worker)
    enroll(a, "helper1", seed)
    with pytest.raises(Problem, match="LOGIN_REQUIRED"):
        a.principal(old)
    with pytest.raises(Problem, match="INVALID_LOGIN"):
        a.dispatch("login", worker)
    with pytest.raises(Problem, match="AUTHENTICATOR_STATE"):
        enroll(a, "helper1", seed)
    _, old = a.dispatch("login", dict(worker, otp=otp(seed)))
    enroll(a, "helper1", secrets.token_bytes(20), True)
    with pytest.raises(Problem, match="LOGIN_REQUIRED"):
        a.principal(old)
    assert a.dispatch("users", {}, token)[0]["items"][0]["authenticator"]


def test_identity_downgrade_and_rebind(account):
    a, _, profile_, install = account
    identity.check(a.path, install)
    for alt in (
        None,
        profile(),
        dict(profile_, domain="another.example.org"),
        dict(profile_, custodian="super2"),
    ):
        with pytest.raises(Problem, match="ACCOUNT_STORE"):
            identity.migrate(a.path, install, allow_legacy=False, profile=alt)
    with pytest.raises(Problem, match="SITE_MISMATCH"):
        Accounts(a.path).directory()


@contextmanager
def lab(home, site, *, first=True):
    cfg = site_for(site)
    home.mkdir(exist_ok=True)
    ca = home / "tls.crt"
    key, crt, _ = create_cert(ipaddress.ip_address("127.0.0.1"))
    ca.write_bytes(crt)
    (home / "tls.key").write_bytes(key)
    pub = (
        x509.load_pem_x509_certificate(crt)
        .public_key()
        .public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)
    )
    with locked(home / "business"), ExitStack() as stack:
        repo = Repository(home / "business", home / "snapshots")
        e.provision(repo, site, initialize=first)
        repo.site = cfg
        env = stack.enter_context(repo.live())
        if first:
            assert not repo.data["last_error"], repo.data["last_error"]
        app = Boundary(env.app, cfg)

        async def reverse(scope, receive, send):
            if scope["type"] == "http":
                assert scope["scheme"] == "https"
                h = dict(scope["headers"])
                if h.get(b"origin") == b"https://" + h[b"host"]:
                    h[b"origin"] = ("https://" + cfg.host).encode()
                h.update(
                    {
                        b"host": cfg.host.encode(),
                        b"x-ship-guard": cfg.guard,
                        b"x-ship-ip": b"192.0.2.1",
                        b"x-forwarded-proto": b"https",
                    }
                )
                scope = dict(scope, headers=list(h.items()))
            await app(scope, receive, send)

        reverse.state = env.app.state
        conf = partial(uvicorn.Config, ssl_certfile=str(ca), ssl_keyfile=str(home / "tls.key"))
        with patch.object(uvicorn, "Config", conf):
            url = stack.enter_context(serve(reverse)).replace("http://", "https://")

        def client():
            return stack.enter_context(
                httpx.Client(
                    base_url=url,
                    timeout=50,
                    trust_env=False,
                    verify=ssl.create_default_context(cafile=str(ca)),
                    headers={"Origin": url, "X-Workbench": "1", "Sec-Fetch-Site": "same-origin"},
                )
            )

        def login(body):
            c = client()
            result = ok(c.post("/identity/login", json=body))
            assert result["site_id"] == site["site_id"]
            c.headers.update({"X-User": body["username"], "X-Enterprise-Site": site["site_id"]})
            return c

        yield SimpleNamespace(
            env=env,
            repo=repo,
            site=site,
            login=login,
            client=client,
            url=url,
            pin=base64.b64encode(hashlib.sha256(pub).digest()).decode(),
        )


def initialize(server):
    a = server.env.accounts
    admin = dict(username="operator1", password=password())
    _, token = a.dispatch("setup", dict(admin, display="Site admin", code=a.bootstrap))
    people = {}
    server.seeds = {}
    for user, role in (("supervisor1", "SUPERVISOR"), ("second1", "SUPERVISOR"), ("agent1", "SERVICE")):
        temp = password()
        create(a, token, user, role, temp)
        cred = dict(username=user, password=temp)
        if role == "SUPERVISOR":
            with pytest.raises(Problem, match="INVALID_LOGIN"):
                a.dispatch("login", cred)
            seed = secrets.token_bytes(20)
            enroll(a, user, seed)
            server.seeds[user] = seed
            cred["otp"] = otp(seed)
        c = server.login(cred)
        secret = password()
        me = ok(c.post("/identity/password", json=dict(current=temp, password=secret)))
        assert me["tenant"] == server.site["tenant"] and not me["must_change"]
        people[user] = (c, secret)
    m = people["supervisor1"][0]
    assert ok(m.get(URL + "access"))["enabled"] is False
    cmd(people["second1"][0], "configure", dict(enabled=True, members=["second1"], revision=0), 403)
    cmd(m, "configure", dict(enabled=True, members=list(people), revision=0))
    for c, _ in people.values():
        c.headers.update({"X-Business-Mode": "BUSINESS", "X-Business-Scope": "1"})
    server.admin = token
    server.people = people


def shipment(s, ref, command, grams):
    m = s.people["supervisor1"][0]
    a = s.people["agent1"][0]
    cmd(a, "create", dict(MANUAL, order_no=ref), command=command)
    do(m, "weight", ref, 1, dict(WEIGHT, gross_g=grams))
    attach(m, ref, 2, photo("JPEG"), "jpg")
    do(m, "seal", ref, 3)
    do(m, "review", ref, 4, "Check")
    do(a, "request", ref, 5, "Request")
    do(m, "approve", ref, 6, "Approved")
    data = get(m, ref)
    res = m.get(URL + "archive", params=dict(ref=ref, claim="", revision=7))
    assert res.status_code == 200
    return res.content, data["shipment_review"]["archive"]["fingerprint"], res.headers["x-content-sha256"]


def test_two_sites(tmp_path):
    a, b = profile(), profile("bravo")
    order = "ORDER-1"
    command = str(uuid4())
    snapshots = []
    for site, grams in [(a, 520), (b, 740)]:
        with lab(tmp_path / site["tenant"], site) as s:
            initialize(s)
            m = s.people["supervisor1"][0]
            assert ok(m.get("/lab/state"))["sample"] is None
            assert ok(m.get("/region"))["country"] == "US"
            for path in ["/advice/state", "/orders/v1/", "/mobile/v1/cases", "/lab/desk", "/samples/v1/"]:
                ok(m.get(path), 403)
            ok(
                m.get(
                    URL + "access",
                    headers={"X-Enterprise-Site": b["site_id"] if site == a else a["site_id"]},
                ),
                403,
            )
            if snapshots:
                old = s.client()
                old.cookies.update(snapshots[0][3])
                old.headers["X-Enterprise-Site"] = site["site_id"]
                old.headers["X-User"] = "supervisor1"
                assert ok(old.get(URL + "access"), 401)["code"] == "LOGIN_REQUIRED"
            raw, pin, sha = shipment(s, order, command, grams)
            assert verify(io.BytesIO(raw), pin, sha)["site"] == e.scope(site)
            snapshots.append((raw, pin, sha, m.cookies))
            with s.env.freeze:
                point = s.repo.backup("manual")
                s.repo.drill(point, "system")
                assert point["drill"]["consistent"]
            agent = s.people["agent1"][0]
            row = next(p for p in s.env.accounts.directory() if p["username"] == "agent1")
            s.env.accounts.dispatch(
                "revoke", dict(username="agent1", revision=row["revision"], reason="Role ended"), s.admin
            )
            ok(agent.get(URL + "access"), 401)
            relog = s.login(dict(username="agent1", password=s.people["agent1"][1]))
            assert not ok(relog.get(URL + "access"))["authorized"]
    assert snapshots[0][1] != snapshots[1][1]
    with pytest.raises(ValueError, match="Untrusted"):
        verify(io.BytesIO(snapshots[0][0]), snapshots[1][1], snapshots[0][2])
    for site, grams in [(a, 520), (b, 740)]:
        home = tmp_path / site["tenant"]
        with pytest.raises(Problem, match="SITE_MISMATCH"):
            with lab(home, b if site == a else a, first=False):
                pytest.fail("Wrong site served")
        with lab(home, site, first=False) as server, psycopg.connect(server.env.owner) as c:
            assert (
                c.execute("select document from ship_business.biz_order").fetchone()[0]["ship"]["weight"][
                    "gross_g"
                ]
                == grams
            )


def test_browser(tmp_path):
    with lab(tmp_path / "browser", profile()) as s:
        initialize(s)
        actor = "supervisor1"
        payload = dict(
            url=s.url,
            pin=s.pin,
            actor=dict(name=actor, password=s.people[actor][1]),
            worker=dict(name="agent1", password=s.people["agent1"][1]),
            otp=otp(s.seeds[actor], 1),
        )
        subprocess.run(
            ["node", "tests/enterprise-ui.cjs"],
            input=json.dumps(payload),
            text=True,
            timeout=100,
            check=True,
        )


def test_exit_and_restore(tmp_path):
    from cryptography.exceptions import InvalidTag

    from pilot.site_transfer import export_records, handover, restore, retire, unpack_records

    site = profile()
    home = tmp_path / "source"
    out = tmp_path / "exports"
    new = tmp_path / "restored"
    key = secrets.token_bytes(32)
    admin = "operator1"
    secret = password()
    with lab(home, site) as s:
        initialize(s)
        _, pin, _ = shipment(s, "SITE-RETURN", str(uuid4()), 720)
        with pytest.raises(Problem, match="SITE_DESTINATION"):
            handover(s.repo, home / "snapshots", key)
        files = out / export_records(s.repo, out, key)
        snapshot = out / handover(s.repo, out, key)
        assert all(b"SITE-RETURN" not in p.read_bytes() for p in files.iterdir())
        with pytest.raises(Problem, match="SITE_MISMATCH"):
            unpack_records(files, tmp_path / "wrong", key, profile()["site_id"])
        assert not (tmp_path / "wrong").exists()
        unpack_records(files, tmp_path / "share", key, site["site_id"])
        received = tmp_path / "share"
        assert json.loads((received / "orders.jsonl").read_text("utf8"))["order_no"] == "SITE-RETURN"
        assert len(list(received.glob("*.jpg"))) == 1
        assert not list(received.glob("*.sqlite3")) and not list(received.glob("*.key"))
    with pytest.raises(InvalidTag):
        restore(snapshot, new, secrets.token_bytes(32), site, pin, admin, secret)
    assert not new.exists()
    with pytest.raises(Problem, match="SITE_MISMATCH"):
        restore(snapshot, new, key, profile("bravo"), pin, admin, secret)
    assert not new.exists()
    with pytest.raises(Problem, match="SITE_MISMATCH"):
        restore(snapshot, new, key, site, "0" * 64, admin, secret)
    assert not new.exists()
    with pytest.raises(Problem, match="SITE_DESTINATION"):
        restore(snapshot, home, key, site, pin, admin, secret)
    restore(snapshot, new, key, site, pin, admin, secret)
    promoted = tmp_path / "service"
    new.rename(promoted)
    with lab(promoted, site, first=False) as other:
        a = other.env.accounts
        assert [r["username"] for r in a.directory() if r["enabled"]] == [admin]
        with pytest.raises(Problem, match="INVALID_LOGIN"):
            a.dispatch("login", dict(username=admin, password=secret))
        seed = secrets.token_bytes(20)
        enroll(a, admin, seed)
        other.login(dict(username=admin, password=secret, otp=otp(seed)))
        with psycopg.connect(other.env.owner) as c:
            assert c.execute("select enabled,members from ship_business.biz_config").fetchone() == (
                False,
                {},
            )
            assert c.execute("select ref from ship_business.biz_order").fetchone() == ("SITE-RETURN",)
        assert not other.repo.data["last_error"]
    with locked(home / "business"):
        repo = Repository(home / "business")
        e.provision(repo, site)
        with pytest.raises(Problem, match="SITE_MISMATCH"):
            retire(repo, profile()["site_id"], snapshot.name)
        retire(repo, site["site_id"], snapshot.name)
        with pytest.raises(Problem, match="SITE_RETIRED"):
            e.provision(repo, site)


@pytest.mark.parametrize("networks", [[], ["0.0.0.0/0"], ["::/0"]])
def test_site_requires_network_policy(networks):
    s = profile()
    with pytest.raises(ValueError, match="SITE_PRIVATE_NETWORK_REQUIRED"):
        Site(
            dict(domain=s["domain"], enterprise=s, allow=networks, daily=2, tariff=None),
            secrets.token_hex(32),
        )


def test_operator_binding_and_retired_session(tmp_path):
    from pilot.hosted import open_site
    from tools.enterprise import enroll as enroll_local

    site = profile()
    cfg = site_for(site)
    base = tmp_path / "data"
    name = "admin1"
    secret = password()
    with open_site(base, cfg, (name, secret)):
        pass

    def check(value):
        seed = base64.b32decode(value)
        recorded.append(seed)
        return otp(seed, -1)

    recorded = []
    with pytest.raises(Problem, match="AUTHENTICATOR_PROOF"):
        enroll_local(base / "business", site, name, False, lambda _: "invalid")
    enroll_local(base / "business", site, name, False, check)
    with open_site(base, cfg) as boundary:
        assert boundary.site.enterprise == site
    with lab(base, site, first=False) as service:
        c = service.login(dict(username=name, password=secret, otp=otp(recorded[0])))
        assert ok(c.post("/identity/users", json={}))["items"][0]["authenticator"]
        enroll_local(base / "business", site, name, True, check)
        ok(c.post("/identity/users", json={}), 401)
        assert len(recorded) == 2
        ok(c.post("/identity/login", json=dict(username=name, password=secret, otp=otp(recorded[0]))), 401)
        service.login(dict(username=name, password=secret, otp=otp(recorded[1])))
    with pytest.raises(Problem, match="SITE_MISMATCH"):
        with open_site(
            base, Site(dict(domain=site["domain"], allow=[], daily=2, tariff=None), secrets.token_hex(32))
        ):
            pytest.fail("Unexpected practice downgrade")


def test_customer_client_template(tmp_path):
    import plistlib
    from zipfile import ZipFile

    from tests.client_release import make_template
    from tools.enterprise import config, load, private_write
    from tools.package_clients import INFO, pin_ipa

    p = tmp_path / "private.json"
    values = config("customer.example.org", "NORTH", "SHOP", "WAREHOUSE", "super1", "CA", ["192.0.2.0/24"])
    private_write(p, json.dumps(values).encode())
    with pytest.raises(FileExistsError):
        private_write(p, b"replace")
    cfg = load(p)
    ident = cfg.enterprise["site_id"]
    template = tmp_path / "blank.ipa"
    make_template(template)
    out = tmp_path / "private.ipa"
    pin_ipa(template, out, "https://" + cfg.host, customer=ident)
    with ZipFile(out) as ipa:
        bundle = plistlib.loads(ipa.read(INFO))
        assert bundle["ShipPilotSite"] == ident
        assert bundle["CFBundleIdentifier"] == "work.shippilot.mobile.c" + ident
    with pytest.raises(ValueError):
        pin_ipa(template, tmp_path / "bad.ipa", "https://" + cfg.host, customer="bad")
    with pytest.raises(ValueError):
        pin_ipa(out, tmp_path / "reset.ipa", "https://bravo.example.org", customer=ident)


def test_factor_lockout_and_admin_guard(account):
    a, b, _, _ = account
    key = secrets.token_bytes(20)
    enroll(a, b["username"], key)
    _, token = a.dispatch("login", dict(b, otp=otp(key)))
    create(a, token, "operator2", "ADMIN", password())
    with pytest.raises(Problem, match="LAST_ADMIN"):
        a.dispatch(
            "update",
            dict(
                username=b["username"],
                enabled=False,
                revision=2,
                display="Owner",
                roles=["ADMIN"],
                expires_at=None,
                reason="Must have backup",
            ),
            token,
        )
    for _ in range(4):
        with pytest.raises(Problem, match="INVALID_LOGIN"):
            a.dispatch("login", dict(b, otp="wrong"))
    with pytest.raises(Problem, match="ACCOUNT_LOCKED"):
        a.dispatch("login", dict(b, otp="wrong"))
    assert a.principal(token)["username"] == b["username"]


def test_no_practice_adoption(tmp_path):
    home = tmp_path / "data"
    repo = Repository(home)
    Accounts(repo.accounts)
    with pytest.raises(Problem, match="SITE_NOT_EMPTY"):
        e.provision(repo, profile(), initialize=True)
    assert "enterprise" not in repo.data
