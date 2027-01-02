"""Persistent local credentials and role assignments for an isolated pilot.

An authentication decision, its audit entry and any revocation share one
SQLite write transaction. Raw passwords and session secrets are never stored.
"""

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from core.common import Problem, now, require, utc
from pilot.account_roles import (
    BUILTIN,
    PERMISSIONS,
    assigned,
    catalogue,
    change_role,
    expiry,
    fields,
    invalidate,
    label,
    log,
    revision,
    role_permissions,
    unique,
    username,
)

LOCK_LIMIT = 5
LOCK_TIME = timedelta(minutes=15)
LIFETIME = timedelta(hours=8)
IDLE = timedelta(minutes=30)
_USER_FIELDS = {
    "create": "username display password roles expires_at reason",
    "update": "username revision display roles enabled expires_at reason",
    "reset": "username revision password reason",
    "revoke": "username revision reason",
    "unlock": "username revision reason",
}
_SCHEMA = (
    """create table if not exists accounts(
    username text primary key, display text not null, salt blob not null, verifier blob not null,
    enabled integer not null default 1,must_change integer not null default 1,
    revision integer not null default 1,expires_at text,last_login text,
    failures integer not null default 0,locked_until text)""",
    """create table if not exists roles(
    id text primary key, display text not null, permissions text not null,
    builtin integer not null,revision integer not null)""",
    "create table if not exists retired_roles(id text primary key,revision integer not null)",
    """create table if not exists membership(
    username text not null references accounts(username),role text not null references roles(id),
    primary key(username,role))""",
    """create table if not exists sessions(
    handle blob primary key,username text not null references accounts(username),
    revision integer not null,expires_at text not null,last_seen text not null)""",
    "create index if not exists sessions_user on sessions(username)",
    """create table if not exists audit(
    id integer primary key,at text not null, actor text not null,action text not null,
    target text not null,reason text not null,detail text not null)""",
)


def _derive(value, salt):
    return hashlib.pbkdf2_hmac("sha256", value.encode("utf8"), salt, 600_000, dklen=32)


def _secret(password, user, old=None):
    require(
        isinstance(password, str)
        and password.isprintable()
        and 12 <= len(password) <= 128
        and len(set(password.strip())) >= 2
        and password.strip().lower() != user,
        422,
        "PASSWORD_POLICY",
    )
    if old:
        require(not _matches(password, old), 422, "PASSWORD_REUSED")
    salt = secrets.token_bytes(16)
    return salt, _derive(password, salt)


def _matches(password, row):
    require(
        isinstance(password, str) and password.isprintable() and 0 < len(password) <= 128, 422, "FIELDS"
    )
    # Account misses take the same KDF path as existing usernames.
    trial = _derive(password, row["salt"] if row else bytes(16))
    return secrets.compare_digest(trial, row["verifier"] if row else bytes(32)) and bool(row)


def _seal(row, device):
    # Keyed by the stored verifier, so changing the password forgets every browser.
    text = b"ship-seat\0" + row["username"].encode() + b"\0" + device.encode()
    return hmac.new(row["verifier"], text, "sha256").hexdigest()


def seat_name(username):
    """Cookie name for one person on a shared computer. It does not reveal the username."""
    return "ship_seat_" + hashlib.sha256(username.encode("utf8", "replace")).hexdigest()[:12]


def _known(row, seat):
    """The browser's own id when this person has signed in from it before, otherwise nothing."""
    if not row or not isinstance(seat, str) or not re.fullmatch(r"[A-Za-z0-9_-]{22}\.[0-9a-f]{64}", seat):
        return ""
    device, seal = seat.split(".")
    return device if secrets.compare_digest(seal, _seal(row, device)) else ""


def _row(db, name):
    return db.execute("select * from accounts where username=?", (name,)).fetchone()


def _session_key(token):
    require(isinstance(token, str) and token.isascii() and len(token) == 43, 401, "LOGIN_REQUIRED")
    return hashlib.sha256(token.encode("ascii")).digest()


def _valid(row, stamp):
    return bool(row and row["enabled"] and (not row["expires_at"] or row["expires_at"] > stamp))


def _user(db, row, roles):
    user = row["username"]
    ids = assigned(db, user)
    stamp = utc(now())
    count = db.execute("select count(*) from sessions where username=?", (user,)).fetchone()[0]
    return dict(
        username=user,
        display=row["display"],
        enabled=bool(row["enabled"]),
        roles=ids,
        permissions=role_permissions(ids, roles),
        revision=row["revision"],
        must_change=bool(row["must_change"]),
        expires_at=row["expires_at"],
        locked_until=row["locked_until"] if (row["locked_until"] or "") > stamp else None,
        last_login=row["last_login"],
        active_sessions=count,
    )


def _directory(db):
    roles = catalogue(db)
    return [_user(db, r, roles) for r in db.execute("select * from accounts order by username")]


def _principal(db, token, touch=True):
    handle = _session_key(token)
    session = db.execute("select * from sessions where handle=?", (handle,)).fetchone()
    require(session, 401, "LOGIN_REQUIRED")
    row = _row(db, session["username"])
    stamp = utc(now())
    require(
        _valid(row, stamp) and session["expires_at"] > stamp and row["revision"] == session["revision"],
        401,
        "LOGIN_REQUIRED",
    )
    if touch:
        db.execute("update sessions set last_seen=? where handle=?", (stamp, handle))
    user = _user(db, row, catalogue(db))
    return {
        k: user[k] for k in ("username", "display", "roles", "permissions", "revision", "must_change")
    } | dict(
        expires_at=session["expires_at"],
        account_expires_at=user["expires_at"],
        tenant="DEMO",
        shop="SHOP-A",
        warehouse="WH1",
    )


def _issue(db, user, known=False):
    token = secrets.token_urlsafe(32)
    stamp = now()
    row = _row(db, user)
    until = utc(stamp + LIFETIME)
    if row["expires_at"]:
        until = min(until, row["expires_at"])
    require(until > utc(stamp), 401, "INVALID_LOGIN")
    db.execute("update accounts set last_login=? where username=?", (utc(stamp), user))
    if not known:
        # A familiar browser says nothing about who else is guessing, so it leaves their count alone.
        db.execute("update accounts set failures=0,locked_until=null where username=?", (user,))
    db.execute(
        "insert into sessions values(?,?,?,?,?)",
        (_session_key(token), user, row["revision"], until, utc(stamp)),
    )
    return _principal(db, token), token


def _assign(db, user, roles):
    db.execute("delete from membership where username=?", (user,))
    db.executemany("insert into membership values(?,?)", [(user, role) for role in roles])


def _change(db, actor, op, b):
    fields(b, _USER_FIELDS[op])
    user = username(b["username"])
    reason = label(b["reason"], "REASON")
    row = _row(db, user)
    roles = catalogue(db)
    if op == "create":
        require(not row, 409, "USER_EXISTS")
    else:
        require(row, 404, "USER_NOT_FOUND")
        revision(b, row["revision"])
        if (
            op == "update"
            and "ADMIN" in assigned(db, user)
            and (b["roles"] != ["ADMIN"] or b["enabled"] is False)
        ):
            other = db.execute(
                """select 1 from accounts a join membership m using(username)
                where a.username!=? and m.role='ADMIN' and a.enabled=1
                and a.expires_at is null and a.must_change=0""",
                (user,),
            ).fetchone()
            require(other, 409, "LAST_ADMIN")
        require(actor != user, 403, "SELF_CHANGE")
    detail = ""
    if op in ("create", "update"):
        name = label(b["display"])
        ids = unique(b["roles"], "ROLE_REQUIRED")
        role_permissions(ids, roles)
        until = expiry(b["expires_at"], "ADMIN" in ids, row["expires_at"] if row else None)
        if op == "create":
            salt, verifier = _secret(b["password"], user)
            require(b["password"] not in reason and b["password"] not in name, 422, "FIELDS")
            db.execute(
                "insert into accounts(username,display,salt,verifier,expires_at) values(?,?,?,?,?)",
                (user, name, salt, verifier, until),
            )
        else:
            require(type(b["enabled"]) is bool, 422, "FIELDS")
            detail = "、".join(assigned(db, user)) + " → "
            db.execute(
                "update accounts set display=?,enabled=?,expires_at=? where username=?",
                (name, b["enabled"], until, user),
            )
        _assign(db, user, ids)
        detail += (
            "、".join(ids) + ("　启用" if b.get("enabled", True) else "　停用") + "　" + (until or "不限期")
        )
    elif op == "reset":
        salt, verifier = _secret(b["password"], user, row)
        require(b["password"] not in reason, 422, "FIELDS")
        db.execute(
            """update accounts set salt=?,verifier=?,must_change=1,failures=0,locked_until=null
                    where username=?""",
            (salt, verifier, user),
        )
    elif op == "unlock":
        db.execute("update accounts set failures=0,locked_until=null where username=?", (user,))
    if row:
        invalidate(db, user)
    log(db, actor, op, user, reason, detail)
    return _user(db, _row(db, user), roles)


class Accounts:
    """One server process per private identity database. Restart ends its sessions."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.factors = None
        self.bootstrap: str | None = None
        # Wrong passwords typed on a familiar browser or inside a session. They never reach
        # the account itself, so nobody can lock a person out by guessing from elsewhere.
        self.strikes: dict[tuple[str, str], tuple[int, str]] = {}
        with self._db(prepare=True) as db:
            for sql in _SCHEMA:
                db.execute(sql)
            for rid, (name, permissions) in BUILTIN.items():
                db.execute(
                    "insert or ignore into roles values(?,?,?,1,1)", (rid, name, json.dumps(permissions))
                )
            db.execute("delete from sessions")
            if not db.execute("select 1 from accounts limit 1").fetchone():
                self.bootstrap = secrets.token_urlsafe(24)

    @contextmanager
    def _db(self, prepare=False):
        db = sqlite3.connect(self.path, timeout=20)
        try:
            db.row_factory = sqlite3.Row
            db.execute("pragma foreign_keys=on")
            with db:
                db.execute("begin immediate")
                if not prepare:
                    if self.factors:
                        from pilot.enterprise import verify_database
                        verify_database(db, self.factors.profile)
                    else:
                        require(db.execute("pragma user_version").fetchone()[0] in (0,1), 409, "SITE_MISMATCH")
                    stamp = now()
                    removed = db.execute(
                        "delete from sessions where expires_at<=? or last_seen<=? or last_seen>?",
                        (utc(stamp), utc(stamp - IDLE), utc(stamp)),
                    )
                    if removed.rowcount:
                        # A denied request rolls back its own changes. Revocations must
                        # survive that rollback even if the system clock is corrected.
                        db.commit()
                        db.execute("begin immediate")
                yield db
        finally:
            db.close()

    def seat(self, username: str, seat: str = "") -> str:
        """Mark a browser as familiar after a sign-in. Only the browser keeps the mark."""
        with self._db() as db:
            row = _row(db, username)
        device = _known(row, seat) or secrets.token_urlsafe(16)
        return device + "." + _seal(row, device)

    def _held(self, user, place):
        return self.strikes.get((user, place), (0, ""))[1] > utc(now())

    def _deny(self, db, row, action, place=""):
        """Count a wrong password where it was typed. `place` is a familiar browser or a session."""
        actor = row["username"] if row else "-"
        log(db, actor, action + "_failed", actor)
        if not row or not _valid(row, utc(now())):
            return Problem(401, "INVALID_LOGIN")
        held = self._held(actor, place) if place else (row["locked_until"] or "") > utc(now())
        if held:
            return Problem(429, "ACCOUNT_LOCKED")
        until = utc(now() + LOCK_TIME)
        n = (self.strikes.get((actor, place), (0, ""))[0] if place else row["failures"]) + 1
        full = n >= LOCK_LIMIT
        if place:
            if len(self.strikes) >= 1000:
                self.strikes.clear()
            self.strikes[actor, place] = (0, until) if full else (n, "")
        else:
            db.execute(
                "update accounts set failures=?,locked_until=? where username=?",
                (0 if full else n, until if full else None, actor),
            )
        if full:
            where = (
                "这台设备连续输错密码，已暂停登录" if place else "陌生设备连续输错密码，已暂停新设备登录"
            )
            log(db, actor, "locked", actor, detail=where + "。已登录的人不受影响")
            return Problem(429, "ACCOUNT_LOCKED")
        return Problem(401, "INVALID_LOGIN" if action == "login" else "CURRENT_PASSWORD")

    def _login(self, body, seat):
        fields(body, "username password otp" if self.factors and "otp" in body else "username password")
        if "otp" in body:
            require(type(body["otp"]) is str and len(body["otp"]) <= 6,422,"FIELDS")
        raw = body["username"]
        require(isinstance(raw, str) and raw.isascii() and len(raw) <= 40, 401, "INVALID_LOGIN")
        user = raw.lower()
        with self._db() as db:
            seen = _row(db, user)
        # Checking a password is slow on purpose. No transaction is open meanwhile,
        # so a burst of guesses does not make everyone else wait.
        correct = _matches(body["password"], seen)
        failed = None
        with self._db() as db:
            row = _row(db, user)
            place = _known(row, seat)
            held = row and (self._held(user, place) if place else (row["locked_until"] or "") > utc(now()))
            same = seen and row and row["verifier"] == seen["verifier"]
            if not correct or not same or not _valid(row, utc(now())) or held:
                failed = self._deny(db, row, "login", place)
            elif self.factors and not self.factors.check(db, user, body.get("otp")):
                failed = self._deny(db, row, "login", place)
            else:
                log(db, user, "login", user)
                self.strikes.pop((user, place), None)
                result = _issue(db, user, known=bool(place))
        # Failed logins must commit the counter and audit entry before returning an error.
        if failed:
            raise failed
        return result

    def requires_setup(self) -> bool:
        with self._db() as db:
            return db.execute("select 1 from accounts limit 1").fetchone() is None

    def directory(self) -> list[dict]:
        with self._db() as db:
            return _directory(db)

    def record_conflict(self, actor, reason, command):
        # Keep rejected events outside the failed business transaction.
        # Never log client notes, images, or authentication data.
        with self._db() as db:
            log(db, actor, "command_conflict", command, reason)

    def scoped(self, user):
        if self.factors and "tenant" in user:
            from pilot.enterprise import scope
            return user | scope(self.factors.profile)
        return user

    def principal(self, token: str, touch: bool = True) -> dict:
        """Validate a session without extending its idle deadline on background polls."""
        with self._db() as db:
            return self.scoped(_principal(db, token, touch))

    def _setup(self, db, b):
        fields(b, "code username password display")
        require(
            self.bootstrap and not db.execute("select 1 from accounts limit 1").fetchone(),
            409,
            "ALREADY_SETUP",
        )
        code = b["code"]
        require(
            isinstance(code, str) and code.isascii() and secrets.compare_digest(self.bootstrap or "", code),
            403,
            "INVALID_BOOTSTRAP",
        )
        user = username(b["username"])
        title = label(b["display"])
        salt, verifier = _secret(b["password"], user)
        require(b["password"] not in title and code not in title and b["password"] != code, 422, "FIELDS")
        db.execute(
            "insert into accounts(username,display,salt,verifier,must_change) values(?,?,?,?,0)",
            (user, title, salt, verifier),
        )
        _assign(db, user, ["ADMIN"])
        log(db, user, "setup", user, detail="初始化首个账号安全管理员")
        return _issue(db, user)

    def dispatch(self, op, body, token="", seat=""):
        result, new = self._dispatch(op, body, token, seat)
        return self.scoped(result), new

    def _dispatch(self, op: str, body: dict, token: str = "", seat: str = "") -> tuple[dict, str | None]:
        require(isinstance(op, str) and isinstance(body, dict), 422, "FIELDS")
        if op == "login":
            return self._login(body, seat)
        result: tuple[dict, str | None]
        failed = None
        with self._db() as db:
            if op == "setup":
                result = self._setup(db, body)
            else:
                principal = _principal(db, token, touch=op != "me")
                actor = principal["username"]
                if op in ("me", "logout"):
                    fields(body, "")
                    if op == "logout":
                        db.execute("delete from sessions where handle=?", (_session_key(token),))
                        log(db, actor, op, actor)
                        return {"ok": True}, None
                    return principal, None
                if op == "password":
                    fields(body, "current password")
                    row = _row(db, actor)
                    handle = _session_key(token)
                    if not _matches(body["current"], row):
                        failed = self._deny(db, row, op, handle.hex())
                        if failed.code == "ACCOUNT_LOCKED":
                            # Someone at an open screen is guessing. End that session only.
                            db.execute("delete from sessions where handle=?", (handle,))
                    else:
                        # The existing secret was just confirmed. No third KDF is necessary here.
                        require(body["current"] != body["password"], 422, "PASSWORD_REUSED")
                        salt, verifier = _secret(body["password"], actor)
                        db.execute(
                            "update accounts set salt=?,verifier=?,must_change=0 where username=?",
                            (salt, verifier, actor),
                        )
                        invalidate(db, actor)
                        log(db, actor, op, actor, detail="已修改密码并撤销旧会话")
                        result = _issue(db, actor)
                else:
                    require(not principal["must_change"], 403, "PASSWORD_CHANGE_REQUIRED")
                    require("accounts" in principal["permissions"], 403, "ACCOUNT_DENIED")
                    if op in _USER_FIELDS:
                        changed = _change(db, actor, op, body)
                        if self.factors and op in ("update", "reset"):
                            ready = db.execute("""select 1 from accounts a join membership m using(username)
                                join authenticators t using(username) where role='ADMIN' and a.enabled=1
                                and a.expires_at is null and a.must_change=0 limit 1""").fetchone()
                            require(ready,409,"LAST_ADMIN")
                        for key in [k for k in self.strikes if k[0] == changed["username"]]:
                            del self.strikes[key]
                        return changed, None
                    if op in ("role_save", "role_delete"):
                        return change_role(db, actor, op, body), None
                    fields(body, "")
                    if op == "users":
                        items = _directory(db)
                        if self.factors:
                            enrolled = {r[0] for r in db.execute("select username from authenticators")}
                            for item in items:
                                item["authenticator"] = item["username"] in enrolled
                        return {"items": items}, None
                    if op == "roles":
                        return {
                            "items": list(catalogue(db).values()),
                            "permissions": dict(PERMISSIONS),
                        }, None
                    if op == "audit":
                        return {
                            "items": [
                                dict(r)
                                for r in db.execute("select * from audit order by id desc limit 500")
                            ]
                        }, None
                    raise Problem(422, "FIELDS")
        # A failed check must commit its count and audit entry before returning an error.
        if failed:
            raise failed
        if op == "setup":
            self.bootstrap = None
        return result
