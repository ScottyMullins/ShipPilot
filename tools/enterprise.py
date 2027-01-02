"""Provision and service a dedicated site locally. No web or remote admin endpoint."""

import argparse
import base64
import getpass
import json
import os
import secrets
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from core.common import Problem, decode, require
from pilot import enterprise, persist_archive, persist_identity, site_transfer
from pilot.account_roles import username
from pilot.hosted import Site
from pilot.persist_service import Repository, locked


def config(domain, tenant, shop, warehouse, custodian, country, allow):
    profile = enterprise.validate(
        dict(
            site_id=uuid4().hex,
            tenant=tenant,
            shop=shop,
            warehouse=warehouse,
            domain=domain,
            custodian=custodian,
            country=country,
        )
    )
    settings = dict(domain=domain, enterprise=profile, allow=allow, daily=30, tariff=None)
    Site(settings, secrets.token_hex(32))
    return settings


def private_write(path, data):
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def load(path):
    cfg = Site(decode(path.read_bytes()), secrets.token_hex(32))
    require(cfg.enterprise is not None, 409, "SITE_REQUIRED")
    return cfg


def require_terminal():
    require(sys.stdin.isatty() and sys.stdout.isatty(), 409, "PRIVATE_TERMINAL_REQUIRED")


def enroll(home, site, name, replace, confirm):
    # No Accounts constructor here. A live service retains all other employees' sessions.
    name = username(name)
    enterprise.recoverable(home)
    key = (home / "storage.key").read_bytes()
    control = persist_archive.read(home / "storage.bin", key, "control-v1")
    require(not control.get("retired") and control.get("enterprise") == site, 409, "SITE_MISMATCH")
    identity = home / "accounts.sqlite3"
    persist_identity.migrate(identity, control["install"], allow_legacy=False, profile=site)
    with closing(sqlite3.connect(identity.as_uri() + "?mode=rw", uri=True, timeout=10)) as db:
        row = db.execute("select revision,enabled from accounts where username=?", (name,)).fetchone()
        require(row and row[1], 409, "SITE_USER")
        old = db.execute("select 1 from authenticators where username=?", (name,)).fetchone()
        require(bool(old) == replace, 409, "AUTHENTICATOR_STATE")
        seed = secrets.token_bytes(20)
        value = confirm(base64.b32encode(seed).decode("ascii"))
        with db:
            db.execute("begin immediate")
            enterprise.verify_database(db, site)
            enterprise.Factors(site, key, control["install"]).enroll(
                db, name, row[0], seed, value, replace=replace
            )


def read_key(path):
    persist_archive.safe(path)
    if os.name == "posix":
        require(path.stat().st_mode & 0o077 == 0, 409, "KEY_PERMISSIONS")
    key = path.read_bytes()
    require(len(key) == 32, 409, "KEY_LENGTH")
    return key


def parse():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("/etc/shippilot/site.json"))
    parser.add_argument("--root", type=Path, default=Path("/var/lib/shippilot"))
    subs = parser.add_subparsers(dest="action", required=True)
    p = subs.add_parser("profile")
    for field in ("domain", "tenant", "shop", "warehouse", "custodian"):
        p.add_argument("--" + field, required=True)
    p.add_argument("--country", default="US")
    p.add_argument("--allow", action="append", required=True)
    p = subs.add_parser("enroll")
    p.add_argument("username")
    p.add_argument("--replace", action="store_true")
    subs.add_parser("status")
    subs.add_parser("drill")
    for name in ("transfer", "export", "restore", "read-export", "retire"):
        p = subs.add_parser(name)
        p.add_argument("--key-file", type=Path, required=True)
        p.add_argument("--site-id", required=True)
        if name in ("transfer", "export", "retire", "read-export"):
            p.add_argument("--output", type=Path, required=True)
        if name in ("restore", "read-export"):
            p.add_argument("--input", type=Path, required=True)
        if name == "restore":
            p.add_argument("--admin", required=True)
            p.add_argument("--fingerprint", required=True)
    return parser.parse_args()


def main():
    os.umask(0o077)
    args = parse()
    action = args.action
    if action == "profile":
        value = config(
            args.domain, args.tenant, args.shop, args.warehouse, args.custodian, args.country, args.allow
        )
        private_write(args.config, persist_archive.encode(value) + b"\n")
        print("Created private profile. Site ID", value["enterprise"]["site_id"])
        return
    if action == "read-export":
        site_transfer.unpack_records(args.input, args.output, read_key(args.key_file), args.site_id)
        print("Customer records extracted. Protect the destination.")
        return
    base = args.root
    require(base.is_absolute() and base.resolve() == base, 409, "SITE_DESTINATION")
    cfg = load(args.config)
    site = cfg.enterprise
    home = base / "business"
    if hasattr(args, "site_id"):
        require(site["site_id"] == args.site_id, 409, "SITE_MISMATCH")
    if action == "restore":
        require_terminal()
        password = getpass.getpass("New administrator password: ")
        require(password == getpass.getpass("Repeat password: "), 409, "PASSWORD_MISMATCH")
        site_transfer.restore(
            args.input, base, read_key(args.key_file), site, args.fingerprint, args.admin, password
        )
        print(
            "Checked and restored. Re-enroll the administrator and review all staff before opening access."
        )
        return
    enterprise.recoverable(home)
    if action == "enroll":
        require_terminal()

        def confirm(seed):
            print(
                "Private setup key for",
                args.username,
                "at",
                site["tenant"],
                "· SHA1, six digits, 30 seconds",
            )
            print(seed)
            return getpass.getpass("Confirm with the code from the employee's authenticator: ")

        enroll(home, site, args.username, args.replace, confirm)
        print(
            "Enrollment confirmed. Prior sessions ended. Wait for a new code, then review business access."
        )
        return
    if action == "status":
        control = persist_archive.read(
            home / "storage.bin", (home / "storage.key").read_bytes(), "control-v1"
        )
        require(control.get("enterprise") == site, 409, "SITE_MISMATCH")
        print(
            json.dumps(
                dict(
                    **enterprise.scope(site),
                    fingerprint=control.get("anchor_pin"),
                    retired=bool(control.get("retired")),
                    last_backup=control.get("last_auto"),
                    backup_error=control.get("last_error"),
                )
            )
        )
        return
    if action == "retire":
        require_terminal()
        require(
            input("Retire this installation? Type its full site ID: ") == site["site_id"], 409, "CANCELLED"
        )
    with locked(home):
        repo = Repository(home, base / "snapshots")
        enterprise.provision(repo, site)
        repo.site = cfg
        if action != "drill":
            site_transfer.outside(args.output, base)
            site_transfer.outside(args.key_file, args.output)
            site_transfer.outside(args.key_file, base)
            key = secrets.token_bytes(32)
            private_write(args.key_file, key)
        with repo.live() as env:
            if action == "drill":
                with env.freeze:
                    point = repo.backup("manual")
                    repo.drill(point, "system")
                    print(json.dumps(point["drill"]))
                return
            if action == "export":
                ident = site_transfer.export_records(repo, args.output, key)
            else:
                ident = site_transfer.handover(repo, args.output, key)
        if action == "retire":
            site_transfer.retire(repo, args.site_id, ident)
        print("Verified encrypted package", ident, "· transfer the key separately.")


if __name__ == "__main__":
    try:
        main()
    except Problem as exc:
        sys.exit(exc.code)
    except Exception as exc:
        sys.exit(
            "Operation stopped safely ("
            + type(exc).__name__
            + "). Check the private paths, profile and handover record."
        )
