"""Real loopback TLS, a disposable repository and an in-process reverse proxy. No external API."""

import base64
import hashlib
import ipaddress
import json
import os
import secrets
import ssl
import subprocess
import sys
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import psycopg
import uvicorn

from lab.server import serve
from pilot.hosted import Boundary, Site
from pilot.hosting_cost import Ledger
from pilot.net_hub import create_cert, ser, x509
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tools.baseline_report import require
from tools.trade_walk import team


def walk(output, *, quality=False, samples=False, languages=False, online=False, business=False):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="host-") as folder:
        base = Path(folder)
        key, crt, _ = create_cert(ipaddress.ip_address("127.0.0.1"))
        (base / "test.key").write_bytes(key)
        ca = base / "test.crt"
        ca.write_bytes(crt)
        public = (
            x509.load_pem_x509_certificate(crt)
            .public_key()
            .public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)
        )
        pin = base64.b64encode(hashlib.sha256(public).digest()).decode()
        cfg = partial(uvicorn.Config, ssl_certfile=str(ca), ssl_keyfile=str(base / "test.key"))
        site = Site(
            dict(
                domain="warehouse.example.org",
                allow=["192.0.2.0/24"],
                daily=30,
                tariff=dict(
                    currency="CNY", in_rate=2000000, out_rate=8000000, month_limit=10000000, reserve=1000000
                ),
            ),
            secrets.token_hex(32),
        )
        if business:
            # The local and hosted apps must each own their database pool and lifespan.
            local_home = base / "workstation"
            with locked(local_home), Repository(local_home).live() as station, serve(station.app) as local:
                supervisor = team(station)["manage"]
                subprocess.run(
                    ["node", "tests/business-ui.cjs", "--local"], timeout=90, check=True,
                    env=dict(os.environ, TRADE_USERS=json.dumps({"manage": supervisor}),
                             TRADE_URL=local, TRADE_REPORT=str(output)),
                )
        home = base / "business"
        with locked(home), Repository(home, base / "snapshots", interval=10, keep=14).live() as env:
            users = team(env, with_admin=languages)
            if languages:
                # The simulated shops and products are Chinese in the ledger. Only pages with orders show them.
                with env.freeze, psycopg.connect(env.owner) as c:
                    generate(c, 773, "2026-06-01", 1000)
                    env.repo.change()
            env.repo.site = site
            ledger = env.repo.meter = Ledger(base, site.tariff)
            ledger.book("ok", 30)
            ledger.finish("ok", dict(prompt_tokens=1000, completion_tokens=1000, total_tokens=2000), True)
            if not online:
                ledger.book("lost", 30)
                ledger.finish("lost", None, False)
            if quality:
                from pilot import advice_model as model, recognition
                from tests.recognition_flow import reference, USAGE

                def fixture(images):
                    n = ledger.summary()["quality_calls"] - 1
                    assert len(images) == 4
                    frames = [reference(i) for i in range(4*n, 4*n+4)]
                    if n == 0:
                        frames[0]["code"] = None
                    return dict(frames=frames, model=model.MODEL, effort=model.EFFORT,
                                effort_echoed=False, usage=USAGE)

                with patch.object(model, "cloud", fixture), patch.object(model, "_CREDENTIALS", ("unused", "stub")), patch.dict(os.environ, SHIP_AI_CLOUD="1", SHIP_AI_DAILY="30"):
                    outcome = recognition.evaluate(ledger, "fixture-run", 6)
                    require(outcome["status"] == "REVIEW", "Review fixture")
            app = Boundary(env.app, site)

            async def reverse(scope, receive, send):
                if scope["type"] == "http":
                    headers = dict(scope["headers"])
                    require(scope["scheme"] == "https", "HTTPS hosting check failed")
                    if headers.get(b"origin") == b"https://" + headers[b"host"]:
                        headers[b"origin"] = ("https://" + site.host).encode()
                    headers.update(
                        {
                            b"host": site.host.encode(),
                            b"x-ship-guard": site.guard,
                            b"x-ship-ip": b"192.0.2.1",
                            b"x-forwarded-proto": b"https",
                        }
                    )
                    scope = dict(scope, headers=list(headers.items()))
                await app(scope, receive, send)

            reverse.state = env.app.state
            with patch.object(uvicorn, "Config", cfg), serve(reverse) as url:
                url = url.replace("http://", "https://")
                with httpx.Client(
                    base_url=url, trust_env=False, verify=ssl.create_default_context(cafile=str(ca))
                ) as c:
                    require(c.get("/").status_code == 200, "HTTPS hosting check failed")
                    require(c.get("/hosting/state").status_code in (401, 403), "HTTPS hosting check failed")
                    require(c.post("/identity/setup").status_code == 403, "HTTPS hosting check failed")
                    require(c.get("/storage/state").status_code == 403, "HTTPS hosting check failed")
                    if online:
                        from tools.online_site import check

                        check(lambda path: c.get(path).raise_for_status().content)
                child = dict(
                    os.environ,
                    TRADE_USERS=json.dumps(users),
                    TRADE_URL=url,
                    TRADE_REPORT=str(output),
                    TEST_PIN=pin,
                )
                script = "tests/samples-ui.cjs" if samples else "tests/recognition-ui.cjs" if quality else "tests/hosting-ui.cjs"
                if online:
                    from tools.online_walk import exercise

                    exercise(env, users, url, ca, child, ledger)
                    return
                if business:
                    from tests.business_files import HEADER, ROW, movie, photo, workbook

                    child["TEST_FILES"] = str(base)
                    for name, data in (("sheet.xlsx", workbook()), ("sheet.csv", (HEADER + ROW.replace("00012","BATCH2")).encode("utf-8-sig")),
                                       ("item.png", photo()), ("receipt.mp4", movie())):
                        (base / name).write_bytes(data)
                    script = "tests/business-ui.cjs"
                if languages:
                    script = "tests/languages-ui.cjs"
                if samples:
                    from pilot import advice_model as model
                    from tests.recognition_flow import USAGE

                    def local(images):
                        assert len(images) == 1
                        frame = dict(model.EXAMPLE, quality="CLEAR", product="APPLE", count=1,
                                     mark="NORMAL", confidence="HIGH", slot=1)
                        return dict(frames=[frame], usage=USAGE, tokens=320, elapsed_ms=25)

                    with patch.object(model,"cloud",local), patch.object(model,"_CREDENTIALS",("unused","stub")), patch.dict(os.environ,SHIP_AI_CLOUD="1",SHIP_AI_DAILY="30"):
                        subprocess.run(["node", script], check=True, timeout=420, env=child)
                else:
                    subprocess.run(["node", script], check=True, timeout=420, env=child)


if __name__ == "__main__":
    walk(Path(sys.argv[1]), quality=sys.argv[2:] == ["--quality"], samples=sys.argv[2:] == ["--samples"],
         languages=sys.argv[2:] == ["--languages"], online=sys.argv[2:] == ["--online"], business=sys.argv[2:] == ["--business"])
