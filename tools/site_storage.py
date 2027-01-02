"""Offline enterprise original storage maintenance. Stop this site before opening its data directory."""

import argparse
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import psycopg

from core.common import Problem, decode, require
from pilot import business_store, enterprise, object_store, persist_archive, vault
from pilot.persist_service import Repository, locked
from tools.enterprise import load


def configure(repo, policy):
    with psycopg.connect(repo.env.owner) as c:
        prior = object_store.bound(c)
        if prior:
            object_store.check(set(policy) == {"days", "quota", "reserve"})
            params = dict(prior.cfg, **policy)
        else:
            object_store.check(not set(policy).intersection({"site", "namespace"}))
            params = dict(policy, site=repo.enterprise["site_id"], namespace=uuid4().hex)
            params.setdefault("days", 0)
            object_store.check(params["days"] == 0)
    object_store.validate(params)
    rollback = repo.backup("manual")
    repo.drill(rollback, "system")
    object_store.check(rollback["drill"]["consistent"])
    vault.enable(repo, params)
    checkpoint = repo.backup("manual")
    return dict(before=rollback["id"], after=checkpoint["id"])


def maintain(repo, action, limit, policy=None):
    require(not repo.data.get("protection") and not repo.pending(), 409, "STORAGE_HELD")
    extra = {}
    if action == "configure":
        extra = configure(repo, policy)
    if action in ("verify", "migrate", "retry"):
        require(repo.vault_active, 409, "VAULT_DISABLED")
        if action == "retry":
            with psycopg.connect(repo.env.owner) as c:
                c.execute("update ship_media_store.vault_asset set retry_at=now() where error<>''")
                vault.audit(c, "", "retry", "operator")
            repo.change()
        if action in ("retry", "migrate"):
            count = 0
            while count < limit and vault.process(repo):
                count += 1
            extra["attempted"] = count
        with psycopg.connect(repo.env.owner) as c:
            vault.reconcile(c)
            business_store.reconcile(c)
        if action != "verify":
            extra["after"] = repo.backup("manual")["id"]
    with psycopg.connect(repo.env.owner) as c:
        return dict(vault.summary(c, repo), **extra)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/var/lib/shippilot"))
    parser.add_argument("--config", type=Path, default=Path("/etc/shippilot/site.json"))
    parser.add_argument("--site-id", required=True)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("action", choices=("configure", "status", "migrate", "verify", "retry"))
    args = parser.parse_args()
    os.umask(0o077)
    base = args.root
    require(base.is_absolute() and base.resolve() == base, 409, "SITE_DESTINATION")
    require(
        1 <= args.limit <= 10000 and (args.action == "configure") == bool(args.policy), 409, "STORAGE_OPTIONS"
    )
    cfg = load(args.config)
    require(cfg.enterprise["site_id"] == args.site_id, 409, "SITE_MISMATCH")
    home = base / "business"
    enterprise.recoverable(home)
    policy = None
    if args.policy:
        persist_archive.safe(args.policy)
        object_store.check(args.policy.is_file() and args.policy.stat().st_size <= 8192)
        if os.name == "posix":
            object_store.check(not args.policy.stat().st_mode & 0o077)
        policy = decode(args.policy.read_bytes())
        object_store.check(type(policy) is dict)
    with locked(home):
        repo = Repository(home, base / "snapshots")
        enterprise.provision(repo, cfg.enterprise)
        repo.site = cfg
        with repo.live() as env, env.freeze:
            output = maintain(repo, args.action, args.limit, policy)
    print(json.dumps(output, sort_keys=True))
    if output.get("failed") or output.get("alerts"):
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except Problem as exc:
        sys.exit(exc.code)
    except Exception as exc:
        sys.exit(
            "Stopped storage operation ("
            + type(exc).__name__
            + "). Check the private configuration and storage health."
        )
