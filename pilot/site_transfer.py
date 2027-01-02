"""Offline, single-customer handover. Never restore into a live installation."""

import os
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import psycopg

from core.common import require
from pilot import business_media, business_store, enterprise, persist_identity
from pilot import persist_archive as archive
from pilot.account_roles import assigned, log, username
from pilot.accounts import _secret
from pilot.persist_check import comparable, crosscheck
from pilot.persist_service import Repository, open_generation, stamp


def outside(folder, root):
    archive.safe(folder)
    require(
        folder.is_absolute()
        and folder.resolve() == folder
        and not folder.is_relative_to(root.resolve())
        and not root.resolve().is_relative_to(folder),
        409,
        "SITE_DESTINATION",
    )


def handover(repo, folder, key):
    """Take a fresh logical snapshot under the freeze lock, including originals and signing history."""
    outside(folder, repo.home.parent)
    require(repo.enterprise and len(key) == 32 and repo.env, 409, "SITE_REQUIRED")
    with repo.env.freeze:
        enterprise.check_ledger(repo, repo.env)
        record = repo.backup("transfer", "system")
        with repo.scratch() as scratch:
            repo.verify(record, scratch)
            info = dict(
                format="site/1",
                id=uuid4().hex,
                profile=repo.enterprise,
                install=repo.data["install"],
                anchor=repo.data["anchor_pin"],
                at=record["at"],
                epoch=record["epoch"],
                checks=record["checks"],
            )
            sources = [(p.relative_to(scratch).as_posix(), p) for p in archive.files(scratch)]
            sources.append(("storage.key", repo.home / "storage.key"))
            archive.pack(folder, key, info, sources)
        repo.data["exit_copy"] = [info["id"], repo.data["epoch"]]
        repo.event("transfer", ident=info["id"])
        return info["id"]


def export_records(repo, folder, key):
    """Produce a customer-readable encrypted export without authentication or signing material."""
    outside(folder, repo.home.parent)
    require(repo.enterprise and len(key) == 32 and repo.env, 409, "SITE_REQUIRED")
    with repo.env.freeze, psycopg.connect(repo.env.owner) as c, repo.scratch() as scratch:
        c.execute("set transaction isolation level repeatable read, read only")
        require(enterprise.reconcile(c) == enterprise.stamp(repo), 409, "SITE_MISMATCH")
        require(business_store.exists(c), 409, "SITE_NO_RECORDS")
        business_store.reconcile(c)
        for name, query in (
            ("orders", "select document from ship_business.biz_order order by ref"),
            ("history", "select entry from ship_business.biz_event where ref<>'' order by ref,revision"),
        ):
            with (scratch / (name + ".jsonl")).open("xb") as out, c.cursor(name) as reader:
                reader.execute(query)
                for row in reader:
                    out.write(archive.encode(row[0]) + b"\n")
        with c.cursor("originals") as reader:
            reader.execute(
                "select id,kind,bytes,sha from ship_business.biz_upload where sealed order by id"
            )
            for uid, kind, size, digest in reader:
                from pilot.vault import expired
                if expired(c, uid):
                    continue
                archive.valid_id(uid)
                require(kind in business_media.MIMES, 409, "BIZ_MEDIA")
                with (
                    business_media.original(c, uid, size, digest) as src,
                    (scratch / (uid + "." + kind)).open("xb") as dst,
                ):
                    shutil.copyfileobj(src, dst, 1024**2)
        summary = dict(
            format="records/1",
            site=enterprise.scope(repo.enterprise),
            at=stamp(),
            anchor=repo.data["anchor_pin"],
        )
        archive.atomic(scratch / "index.json", archive.encode(summary))
        ident = uuid4().hex
        archive.pack(folder, key, dict(summary, id=ident), [(p.name, p) for p in archive.files(scratch)])
        repo.event("export_records", ident=ident)
        return ident


def unpack_records(source, target, key, site_id):
    require(
        not target.exists() and not target.is_symlink() and target.parent.is_dir(), 409, "SITE_DESTINATION"
    )
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "records"
        info = archive.unpack(source, key, source.name, stage)
        require(info["format"] == "records/1" and info["site"]["site_id"] == site_id, 409, "SITE_MISMATCH")
        require(not target.exists(), 409, "SITE_DESTINATION")
        stage.chmod(0o700)
        stage.rename(target)


def quarantine(path, admin, password):
    """Backup-era personnel must not regain access. Re-establish one known administrator locally."""
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        user = username(admin)
        require(
            assigned(db, user) == ["ADMIN"]
            and db.execute(
                "select 1 from accounts where username=? and enabled=1 and expires_at is null", (user,)
            ).fetchone(),
            409,
            "SITE_ADMIN",
        )
        salt, verifier = _secret(
            password, user, db.execute("select * from accounts where username=?", (user,)).fetchone()
        )
        db.execute("delete from sessions")
        db.execute("delete from authenticators")
        db.execute(
            "update accounts set enabled=0,must_change=1,revision=revision+1,failures=0,locked_until=null"
        )
        db.execute(
            "update accounts set enabled=1,must_change=0,salt=?,verifier=? where username=?",
            (salt, verifier, user),
        )
        log(db, "system", "transfer_quarantine", user)


def restore(source, target, key, profile, pin, admin, password):
    """The target is a new service data directory. Verify the database before the final rename."""
    require(
        target.is_absolute()
        and target.parent.is_dir()
        and not target.exists()
        and not target.is_symlink()
        and not target.is_junction(),
        409,
        "SITE_DESTINATION",
    )
    outside(target, source)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        raw = Path(tmp) / "raw"
        info = archive.unpack(source, key, source.name, raw)
        require(
            info["format"] == "site/1"
            and info["profile"] == enterprise.validate(profile)
            and info["anchor"] == pin,
            409,
            "SITE_MISMATCH",
        )
        root = Path(tmp) / "site"
        home = root / "business"
        home.mkdir(parents=True, mode=0o700)
        os.replace(raw / "storage.key", home / "storage.key")
        repo = Repository(home, target / "snapshots")
        repo.data.update(
            install=archive.valid_id(info["install"]),
            anchor_pin=pin,
            enterprise=profile,
            epoch=info["epoch"] + 1,
        )
        repo.enterprise = profile
        os.replace(raw / "accounts.sqlite3", repo.accounts)
        persist_identity.migrate(repo.accounts, info["install"], allow_legacy=False, profile=profile)
        quarantine(repo.accounts, admin, password)
        persist_identity.check(repo.accounts, info["install"])
        ident = uuid4().hex
        generation = repo.generations / ident
        generation.mkdir()
        os.replace(raw / "business", generation / "business")
        with open_generation(generation, repo.key, repo.data["password"], restore=raw / "postgres") as env:
            enterprise.check_ledger(repo, env)
            require(comparable(crosscheck(env)) == comparable(info["checks"]), 409, "RECOVERY_MISMATCH")
            # Keep the historical grant log intact and explicitly close all inherited access.
            with psycopg.connect(env.owner) as c:
                if business_store.exists(c):
                    from core.common import digest
                    from pilot.business_orders import event

                    revision = business_store.config(c)[0] + 1
                    cmd = str(uuid4())
                    state = dict(enabled=False, members={})
                    c.execute(
                        "update ship_business.biz_config set revision=%s,enabled=false,members='{}'",
                        (revision,),
                    )
                    c.execute(
                        """insert into ship_business.biz_command(command,actor,action,fingerprint,result)
                                 values(%s,'system','migration_hold',%s,'{}')""",
                        (cmd, digest(state)),
                    )
                    event(c, "system", "migration_hold", cmd, "", revision, state)
                    business_store.reconcile(c)
        # The destination is pinned at first startup, after promotion out of private staging.
        repo.data.pop("destination", None)
        repo.data.update(active=ident)
        repo.event("transfer_restore", ident=info["id"])
        require(not target.exists(), 409, "SITE_DESTINATION")
        root.chmod(0o700)
        root.rename(target)


def retire(repo, site_id, final_copy):
    require(
        repo.enterprise and site_id == repo.enterprise["site_id"] and not repo.env, 409, "SITE_MISMATCH"
    )
    require(
        any(r["action"] == "transfer" and r["id"] == final_copy for r in repo.data["events"]),
        409,
        "SITE_TRANSFER_REQUIRED",
    )
    require(repo.data.get("exit_copy") == [final_copy, repo.data["epoch"]], 409, "SITE_COPY_STALE")
    with closing(sqlite3.connect(repo.accounts)) as db, db:
        db.execute("delete from sessions")
        db.execute("update accounts set enabled=0,revision=revision+1")
        log(db, "system", "retire", site_id)
    repo.data["retired"] = True
    repo.event("retire", ident=final_copy)
