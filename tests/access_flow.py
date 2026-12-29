"""Signing in under attack, and one person's slow connection. No lab, hardware or PG required."""

import asyncio
import hashlib
import json
import threading
from datetime import timedelta
from types import SimpleNamespace

import pytest

from core.common import Problem, now
from pilot import accounts
from pilot.accounts import Accounts, seat_name
from pilot.identity import Gateway
from pilot.identity_policy import members

OWNER = "Plant-Owner-Credential!"
FIRST = "Temporary-Credential!"
PASS = "Employee-Credential!"
LATER = "Employee-Credential-2!"
WHY = "夜班调岗"


@pytest.fixture
def shop(tmp_path, monkeypatch):
    # The real key derivation is slow on purpose and is covered by the account suite.
    monkeypatch.setattr(
        accounts, "_derive", lambda value, salt: hashlib.pbkdf2_hmac("sha256", value.encode(), salt, 10)
    )
    store = Accounts(tmp_path / "db.sqlite3")
    _, admin = store.dispatch(
        "setup", dict(code=store.bootstrap, username="owner", display="安全管理员", password=OWNER)
    )
    body = dict(
        username="alice", display="小陈", roles=["PACKER"], password=FIRST, reason=WHY, expires_at=None
    )
    store.dispatch("create", body, admin)
    _, token = enter(store, FIRST)
    _, token = store.dispatch("password", dict(current=FIRST, password=PASS), token)
    return store, admin, token


def enter(store, password, seat=""):
    return store.dispatch("login", dict(username="alice", password=password), "", seat)


def refused(code, *args):
    with pytest.raises(Problem) as caught:
        enter(*args)
    assert caught.value.code == code


def guess(store, times, seat=""):
    for n in range(times):
        refused("INVALID_LOGIN" if n < 4 else "ACCOUNT_LOCKED", store, "wrong", seat)


def alice(store):
    return next(r for r in store.directory() if r["username"] == "alice")


def test_stranger_cannot_lock_out_the_person_at_work(shop):
    store, admin, token = shop
    seat = store.seat("alice")
    guess(store, 7)
    assert store.principal(token)["username"] == "alice"
    refused("ACCOUNT_LOCKED", store, PASS)
    user, again = enter(store, PASS, seat)
    assert user["username"] == "alice" and store.principal(again)
    row = alice(store)
    assert row["locked_until"] and row["active_sessions"] == 2
    assert members(SimpleNamespace(accounts=store), {"shipping"}) == ["alice"]
    # The familiar sign-in does not hand the stranger five fresh attempts.
    refused("ACCOUNT_LOCKED", store, "wrong")
    store.dispatch("unlock", dict(username="alice", revision=row["revision"], reason=WHY), admin)
    assert enter(store, PASS)[1]


def test_familiar_browser_still_has_a_limit(shop, monkeypatch):
    store, _, token = shop
    stamp = now()
    monkeypatch.setattr(accounts, "now", lambda: stamp)
    seat = store.seat("alice")
    guess(store, 6, seat)
    refused("ACCOUNT_LOCKED", store, PASS, seat)
    assert not alice(store)["locked_until"] and store.principal(token)
    assert enter(store, PASS)[1]
    stamp += timedelta(minutes=15)
    assert enter(store, PASS, seat)[1]


def test_password_change_forgets_every_browser(shop):
    store, _, token = shop
    seat = store.seat("alice")
    store.dispatch("password", dict(current=PASS, password=LATER), token)
    guess(store, 5)
    refused("ACCOUNT_LOCKED", store, LATER, seat)
    fresh = store.seat("alice", seat)
    assert fresh != seat and enter(store, LATER, fresh)[1]
    assert store.seat("alice", fresh) == fresh


@pytest.mark.parametrize("change", ("other", "seal", "device", "shape"))
def test_mark_cannot_be_borrowed_or_forged(shop, change):
    store, _, _ = shop
    seat = store.seat("alice")
    device, seal = seat.split(".")
    bad = dict(
        other=store.seat("owner"),
        seal=device + "." + ("0" if seal[0] != "0" else "1") + seal[1:],
        device=("A" if device[0] != "A" else "B") + device[1:] + "." + seal,
        shape=seat + "0",
    )[change]
    guess(store, 5)
    refused("ACCOUNT_LOCKED", store, PASS, bad)


def test_guessing_inside_a_session_ends_only_that_session(shop):
    store, _, token = shop
    _, other = enter(store, PASS)
    for n in range(5):
        with pytest.raises(Problem) as caught:
            store.dispatch("password", dict(current="wrong", password=LATER), other)
        assert caught.value.code == ("CURRENT_PASSWORD" if n < 4 else "ACCOUNT_LOCKED")
    with pytest.raises(Problem):
        store.principal(other)
    assert store.principal(token) and not alice(store)["locked_until"]


def request(path, method="GET", body=None, cookie=""):
    raw = json.dumps(body).encode() if body is not None else b""
    headers = [(b"host", b"127.0.0.1:1"), (b"x-workbench", b"1"), (b"content-type", b"application/json")]
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    scope = dict(type="http", method=method, path=path, raw_path=path.encode(), query_string=b"")
    scope.update(headers=headers, server=("127.0.0.1", 1), client=("127.0.0.1", 2), scheme="http")

    async def receive():
        return dict(type="http.request", body=raw, more_body=False)

    return scope, receive


def desk(store, app=None):
    env = SimpleNamespace(accounts=store, boot="a-b", freeze=threading.Lock(), session="s")
    return env, Gateway(app, env)


async def call(gate, *args, **kw):
    sent = []

    async def send(message):
        sent.append(message)

    await gate(*request(*args, **kw), send)
    body = b"".join(m.get("body", b"") for m in sent[1:])
    cookies = [v.decode() for k, v in sent[0].get("headers", ()) if k == b"set-cookie"]
    return sent[0]["status"], body, cookies


def test_signing_in_never_waits_for_warehouse_work(shop):
    store, _, _ = shop
    env, gate = desk(store)

    async def scene():
        login = dict(username="Alice", password=PASS)
        status, _, cookies = await call(gate, "/identity/login", "POST", login)
        ready, body, _ = await call(gate, "/identity/status")
        return status, cookies, ready, json.loads(body)

    with env.freeze:
        status, cookies, ready, state = asyncio.run(asyncio.wait_for(scene(), 20))
    assert status == ready == 200 and state["secure"]
    mark = next(c for c in cookies if c.startswith(seat_name("alice") + "="))
    assert "HttpOnly" in mark and "SameSite=strict" in mark and "Max-Age=" in mark
    assert "alice" not in mark
    seat = mark.split("=", 1)[1].split(";")[0]
    guess(store, 5)
    assert enter(store, PASS, seat)[1]


@pytest.mark.parametrize("size", (0, 700, 6 * 1024 * 1024))
def test_slow_reader_delays_nobody_else(shop, size):
    async def app(scope, receive, send):
        await send(dict(type="http.response.start", status=200, headers=[]))
        for at in range(0, size, 65536):
            await send(dict(type="http.response.body", body=b"x" * min(65536, size - at), more_body=True))
        await send(dict(type="http.response.body", body=b"", more_body=False))

    env, gate = desk(shop[0], app)
    gate.handle = lambda req, data: None

    async def scene():
        opened, resume, sent = asyncio.Event(), asyncio.Event(), []

        async def stalled(message):
            sent.append(message)
            opened.set()
            await resume.wait()

        slow = asyncio.create_task(gate(*request("/v1/slow"), stalled))
        await opened.wait()
        assert not env.freeze.locked()
        status, body, _ = await call(gate, "/v1/quick")
        assert status == 200 and len(body) == size
        resume.set()
        await slow
        assert sum(len(m.get("body", b"")) for m in sent) == size
        assert [m.get("more_body", False) for m in sent[1:]][-1] is False

    asyncio.run(asyncio.wait_for(scene(), 30))


def test_failed_work_releases_the_lock(shop):
    async def app(scope, receive, send):
        raise RuntimeError("stop")

    env, gate = desk(shop[0], app)
    gate.handle = lambda req, data: None
    with pytest.raises(RuntimeError):
        asyncio.run(call(gate, "/v1/any"))
    assert not env.freeze.locked()
