"""Real Chromium events and lost responses. No external routes or live credentials."""

import json
import os
import secrets
import subprocess
from contextlib import ExitStack

import psycopg

from lab.server import serve
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tests.dossier_flow import Session
from tools.trade_walk import team


def test_input_and_reconciliation(tmp_path):
    home = tmp_path / "desk"
    home.mkdir()
    with locked(home), Repository(home).live() as env, serve(env.app) as url:
        users = team(env, with_admin=True)
        admin = users.pop("admin")
        with env.freeze, psycopg.connect(env.owner) as c:
            generate(c, 773, "2026-06-01", 1000)
            env.repo.change()
        subprocess.run(
            ["node", "tests/s1-input.cjs"], check=True, timeout=300,
            env=dict(os.environ, TRADE_USERS=json.dumps(users), TRADE_URL=url),
        )
        with psycopg.connect(env.owner) as c:
            assert c.execute("select count(*) from ship_trade.trade_event where action='create'").fetchone() == (1,)
            one, = c.execute("select body->>'note' from ship_dossier.dossier_event where action='submit'").fetchall()
            assert one == ("Review 你好日本한글 café",)
        check_dual_role(env, url, admin, users["manage"])


def check_dual_role(env, url, admin, manager):
    # The two inputs coexist only when one local operator has both roles
    # and there is a prepared capture. Never give the browser admin access.
    _, operator = env.accounts.dispatch("login", admin)
    temporary = secrets.token_urlsafe(20) + "a1!"
    password = secrets.token_urlsafe(20) + "b2!"
    env.accounts.dispatch(
        "create",
        dict(username="dualwork", display="Two roles", roles=["PACKER", "SERVICE"],
             password=temporary, reason="Review input checks", expires_at=None),
        operator,
    )
    _, session = env.accounts.dispatch("login", dict(username="dualwork", password=temporary))
    env.accounts.dispatch("password", dict(current=temporary, password=password), session)
    with env.freeze, psycopg.connect(env.owner) as c:
        c.execute("update ship_trade.trade_case set oid=410 where id in (31,32)")
        env.repo.change()
    with ExitStack() as stack:
        # Session.post reads the current revision through the manager.
        # Only the dual-role operator's cookies go to the new page.
        accounts = {"both": dict(username="dualwork", password=password), "manage": manager}
        station = Session(env, url, stack, accounts)
        station.post("both", "prepare", oid=410)
        client = station.c["both"]
        subprocess.run(
            ["node", "tests/s1-dual.cjs"], check=True, timeout=150,
            env=dict(os.environ, TRADE_URL=url, TRADE_SESSION=json.dumps(dict(client.cookies))),
        )
