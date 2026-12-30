"""Disposable Android QA server on IPv4 loopback. No cloud or external application routes."""

import ipaddress
import os
import secrets
import socket
import ssl
import time
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

import httpx
import psycopg
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from starlette.responses import Response

from core.common import now
from pilot.hosted import Boundary, Site
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tools.trade_walk import team

WORK = Path(__file__).resolve().parents[1] / ".local" / "mobile-lab"
PUBLIC = WORK / "mobile-lab.crt"
STOP = WORK / "mobile-lab.stop"
HOST, PORT = "127.0.0.1", 16443
QA_PASSWORD = "Android-Test-97531!"  # Public fixture, only for a fresh temporary database.
PATHS = {
    "/identity/status",
    "/advice/state",
    "/identity/login",
    "/identity/logout",
    "/identity/password",
    "/identity/me",
    "/mobile/v1/cases",
    "/mobile/v1/case",
    "/mobile/v1/actions",
}


def certificate(base):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    stamp = now()
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(stamp - timedelta(minutes=10))
        .not_valid_after(stamp + timedelta(hours=2))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address(HOST))]
            ),
            critical=False,
        )
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    pem, private = base / "qa.crt", base / "qa.key"
    private.write_bytes(key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
    pem.write_bytes(cert.public_bytes(ser.Encoding.PEM))
    return pem, private


def prepare(env):
    auth = env.accounts.dispatch
    users = team(env, with_admin=True)
    _, admin = auth("login", users["admin"])
    directory, _ = auth("users", {}, admin)
    for role in ("returns", "risk", "service"):
        record = users[role]
        if role == "service":
            row = next(r for r in directory["items"] if r["username"] == record["username"])
            auth(
                "reset",
                dict(
                    username=row["username"],
                    revision=row["revision"],
                    password=QA_PASSWORD,
                    reason="Android QA password change",
                ),
                admin,
            )
        else:
            _, session = auth("login", record)
            _, refreshed = auth("password", dict(current=record["password"], password=QA_PASSWORD), session)
            auth("logout", {}, refreshed)
    auth("logout", {}, admin)
    with env.freeze, psycopg.connect(env.owner) as c:
        generate(c, 773, "2026-06-01", volume=1000)
        env.repo.change()


def local_proxy(env):
    site = Site(
        dict(domain="mobile.example.invalid", allow=["127.0.0.1/32"], daily=1, tariff=None),
        secrets.token_hex(32),
    )
    env.repo.site = site
    app = Boundary(env.app, site)

    async def reverse(scope, receive, send):
        if scope["type"] == "http":
            incoming = scope["headers"]
            hosts = [v for k, v in incoming if k == b"host"]
            if (
                scope["scheme"] != "https"
                or len(hosts) != 1
                or hosts[0] not in (f"localhost:{PORT}".encode(), f"{HOST}:{PORT}".encode())
                or scope["path"] not in PATHS
                or any(k.startswith((b"x-ship-", b"x-forwarded-")) for k, _ in incoming)
            ):
                return await Response(status_code=403)(scope, receive, send)
            target = site.host.encode()
            headers = [
                (b"host", target),
                (b"x-ship-guard", site.guard),
                (b"x-ship-ip", HOST.encode()),
                (b"x-forwarded-proto", b"https"),
            ]
            for k, v in incoming:
                if k == b"host":
                    continue
                if k == b"origin":
                    if v != b"https://" + hosts[0]:
                        return await Response(status_code=403)(scope, receive, send)
                    v = b"https://" + target
                headers.append((k, v))
            scope = dict(scope, headers=headers)
        await app(scope, receive, send)

    return reverse


def smoke(pem):
    origin = f"https://localhost:{PORT}"
    tls = ssl.create_default_context(cafile=str(pem))
    for username in ("tradereturns", "traderisk"):
        with httpx.Client(
            base_url=origin,
            verify=tls,
            trust_env=False,
            timeout=20,
            headers={"Origin": origin, "X-Workbench": "1"},
        ) as client:
            login = client.post("/identity/login", json=dict(username=username, password=QA_PASSWORD))
            if login.status_code != 200 or "Secure" not in login.headers.get("set-cookie", ""):
                raise RuntimeError(f"QA login check failed ({login.status_code})")
            page = client.get("/mobile/v1/cases?source=SIM&page=1", headers={"X-User": username})
            if page.status_code != 200 or page.json()["total"] != 100 or len(page.json()["items"]) != 20:
                raise RuntimeError(f"QA listing check failed ({page.status_code})")


def main():
    os.environ["SHIP_AI_CLOUD"] = "0"
    WORK.mkdir(parents=True, exist_ok=True)
    if PUBLIC.is_symlink() or (
        PUBLIC.exists() and not PUBLIC.read_bytes().startswith(b"-----BEGIN CERTIFICATE-----")
    ):
        raise RuntimeError("Unsafe QA certificate destination")
    if STOP.exists():
        raise RuntimeError("QA stop file already present")
    with (
        socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener,
        TemporaryDirectory(prefix="ship-mobile-") as folder,
    ):
        listener.bind((HOST, PORT))
        base = Path(folder)
        pem, private = certificate(base)
        home = base / "business"
        with locked(home), Repository(home, base / "snapshots").live() as env:
            prepare(env)
            server = uvicorn.Server(
                uvicorn.Config(
                    local_proxy(env),
                    host=HOST,
                    port=PORT,
                    proxy_headers=False,
                    ws="none",
                    access_log=False,
                    log_config=None,
                    log_level="critical",
                    timeout_graceful_shutdown=5,
                    ssl_certfile=str(pem),
                    ssl_keyfile=str(private),
                )
            )
            thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
            thread.start()
            try:
                end = time.monotonic() + 25
                while not server.started:
                    if not thread.is_alive() or time.monotonic() > end:
                        raise RuntimeError("QA startup failed")
                    time.sleep(0.05)
                smoke(pem)
                PUBLIC.write_bytes(pem.read_bytes())
                print(
                    "READY localhost:16443 HTTPS. Both roles passed login and case listing. Expires in 30 min.",
                    flush=True,
                )
                end = time.monotonic() + 1800
                while time.monotonic() < end and not STOP.exists():
                    if not thread.is_alive():
                        raise RuntimeError("QA listener exited")
                    time.sleep(0.5)
            finally:
                server.should_exit = True
                thread.join(12)
                if thread.is_alive():
                    raise RuntimeError("QA shutdown failed")
    print("QA server stopped and temporary state removed.", flush=True)


if __name__ == "__main__":
    main()
