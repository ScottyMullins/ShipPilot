"""One sealed customer identity per installation. No request selects a database."""

import hashlib
import hmac
import re
import time
from pathlib import Path

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP

from core.common import require
from core.origin import site_host
from pilot import persist_archive as archive
from pilot.account_roles import assigned, catalogue, invalidate, log, role_permissions, username

CODES = ("tenant", "shop", "warehouse")
PRIVILEGED = {"accounts", "manage", "approve"}
DDL = (
    """create table site_policy(
    singleton integer primary key check(singleton=1), binding text not null)""",
    """create table authenticators(
    username text primary key references accounts(username), sealed blob not null,
    accepted integer not null check(accepted>=0))""",
)


def validate(site):
    from pilot.region import PRESETS

    if type(site) is not dict or set(site) != {*CODES, "site_id", "custodian", "domain", "country"}:
        raise ValueError("SITE_PROFILE")
    if not all(type(v) is str for v in site.values()):
        raise ValueError("SITE_PROFILE")
    if site["country"] not in PRESETS:
        raise ValueError("SITE_REGION")
    site_host("https://" + site["domain"])
    if not re.fullmatch("[0-9a-f]{32}", site["site_id"]) or int(site["site_id"], 16) == 0:
        raise ValueError("SITE_IDENTIFIER")
    if not all(re.fullmatch("[A-Z][A-Z0-9_-]{1,31}", site[k]) for k in CODES):
        raise ValueError("SITE_CODE")
    if site["tenant"] in {"DEMO", "TRAINING"} or username(site["custodian"]) != site["custodian"]:
        raise ValueError("SITE_RESERVED")
    return dict(site)


def policy(site):
    return hashlib.sha256(archive.encode(validate(site))).hexdigest()


def provision(repo, profile, *, initialize=False):
    """Require explicit first install. Never adopt a practice or previously provisioned store."""
    bound = repo.data.get("enterprise")
    if initialize and profile and not bound:
        require(
            not repo.data["active"]
            and not repo.accounts.exists()
            and not repo.data["backups"]
            and not any(repo.generations.iterdir()),
            409,
            "SITE_NOT_EMPTY",
        )
        repo.data["enterprise"] = bound = validate(profile)
        repo.save()
    require(bound == profile, 409, "SITE_MISMATCH")
    if bound:
        validate(bound)
        require(not repo.data.get("retired"), 409, "SITE_RETIRED")
        require(initialize or repo.data["active"], 409, "SITE_INCOMPLETE")
    repo.enterprise = bound


def scope(profile):
    return {k: profile[k] for k in (*CODES, "site_id")}


def binding(db):
    row = db.execute("select binding from site_policy where singleton=1").fetchone()
    require(row and re.fullmatch("[a-f0-9]{64}", row[0]), 409, "ACCOUNT_STORE")
    return row[0]


def migrate(db, profile):
    for sql in DDL:
        db.execute(sql)
    db.execute("insert into site_policy values(1,?)", (policy(profile),))
    db.execute("pragma user_version=2")


def verify_database(db, profile):
    # In particular, do not silently drop MFA when a site file is removed.
    version = db.execute("pragma user_version").fetchone()[0]
    require(version == 2 if profile else version in (0, 1), 409, "SITE_MISMATCH")
    if profile:
        require(binding(db) == policy(profile), 409, "SITE_MISMATCH")


def code(seed, step):
    return TOTP(seed, 6, hashes.SHA1(), 30).generate(step * 30)


def counter(seed, supplied, last, stamp=None):
    if type(supplied) is not str or not re.fullmatch(r"[0-9]{6}", supplied):
        return None
    step = int(time.time() if stamp is None else stamp) // 30
    matches = [
        n
        for n in (step - 1, step, step + 1)
        if n > last and hmac.compare_digest(code(seed, n), supplied.encode("ascii"))
    ]
    return max(matches) if matches else None


class Factors:
    """The account transaction serializes code consumption and session issue."""

    def __init__(self, profile, key, install):
        self.profile = validate(profile)
        self.key = key
        self.domain = "site-auth-v1/" + policy(profile) + "/" + install + "/"

    def check(self, db, user, supplied):
        row = db.execute("select sealed,accepted from authenticators where username=?", (user,)).fetchone()
        if not row:
            rights = role_permissions(assigned(db, user), catalogue(db))
            return not PRIVILEGED.intersection(rights) and supplied is None
        try:
            seed = archive.unseal(self.key, self.domain + user, row[0])
        except (InvalidTag, ValueError):
            return False
        found = counter(seed, supplied, row[1])
        if found is None:
            return False
        db.execute("update authenticators set accepted=? where username=?", (found, user))
        return True

    def enroll(self, db, user, revision, seed, supplied, *, replace=False):
        """Only a local custodian can issue a seed, after verifying the person in private."""
        require(username(user) == user and len(seed) == 20 and type(revision) is int, 422, "FIELDS")
        found = counter(seed, supplied, 0)
        require(found is not None, 403, "AUTHENTICATOR_PROOF")
        row = db.execute("select revision,enabled from accounts where username=?", (user,)).fetchone()
        require(row and row[0] == revision and row[1], 409, "STALE_REVISION")
        current = db.execute("select 1 from authenticators where username=?", (user,)).fetchone()
        require(bool(current) == replace, 409, "AUTHENTICATOR_STATE")
        sealed = archive.seal(self.key, self.domain + user, seed)
        db.execute("insert or replace into authenticators values (?,?,?)", (user, sealed, found))
        invalidate(db, user)
        log(db, "system", "factor_replace" if current else "factor_enroll", user)


def recoverable(home):
    for name in ("storage.key", "storage.bin", "accounts.sqlite3"):
        path = Path(home) / name
        archive.safe(path)
        require(path.is_file(), 409, "SITE_INCOMPLETE")


TABLES = ("site_binding",)


def exists(c):
    return c.execute("select to_regnamespace('ship_enterprise') is not null").fetchone()[0]


def create(c, *, blank):
    require(blank, 409, "SITE_MISMATCH")
    c.execute("""create schema ship_enterprise;
      revoke all on schema ship_enterprise from public;
      create table ship_enterprise.site_binding(
          singleton int primary key check(singleton=1),
          stamp text not null, layout text not null)""")


def reconcile(c):
    from pilot.trade_schema import layout

    row = c.execute("select stamp,layout from ship_enterprise.site_binding where singleton=1").fetchone()
    require(
        row and re.fullmatch("[0-9a-f]{64}", row[0]) and row[1] == layout(c, "ship_enterprise"),
        409,
        "SITE_MISMATCH",
    )
    return row[0]


def stamp(repo):
    from pilot.continuity import pin

    env = repo.env
    return digest_for(repo, pin(env))


def digest_for(repo, anchor):
    return hashlib.sha256(archive.encode([repo.data["install"], repo.enterprise, anchor])).hexdigest()


def check_ledger(repo, env, *, initial=False):
    from pilot.continuity import pin
    from pilot.trade_schema import layout

    with psycopg.connect(env.owner) as c:
        if not repo.enterprise:
            require(not exists(c), 409, "SITE_MISMATCH")
            return
        expected = digest_for(repo, pin(env))
        if initial:
            require(not exists(c), 409, "SITE_MISMATCH")
            create(c, blank=True)
            c.execute(
                "insert into ship_enterprise.site_binding values(1,%s,%s)",
                (expected, layout(c, "ship_enterprise")),
            )
        require(reconcile(c) == expected, 409, "SITE_MISMATCH")
        from pilot import business_store

        if business_store.exists(c):
            with c.cursor("enterprise_proof_sources") as reader:
                reader.execute("select document from ship_business.biz_order")
                for (order,) in reader:
                    for case in [order.get("shipment_review", {}), *order["claims"].values()]:
                        if proof := case.get("proof"):
                            require(
                                proof["fingerprint"] == pin(env)
                                and proof["manifest"].get("site") == scope(repo.enterprise)
                                and proof["manifest"].get("purpose") == "CUSTOMER",
                                409,
                                "SITE_MISMATCH",
                            )
