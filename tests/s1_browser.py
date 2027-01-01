"""Real Chromium events and lost responses. No external routes or live credentials."""

import json
import os
import subprocess

import psycopg

from lab.server import serve
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tools.trade_walk import team


def test_input_and_reconciliation(tmp_path):
    home = tmp_path / "desk"
    home.mkdir()
    with locked(home), Repository(home).live() as env, serve(env.app) as url:
        users = team(env)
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
