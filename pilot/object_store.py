"""Private, site-bound media. Transport credentials never enter PostgreSQL or handover files."""

import hashlib
import os
import re
import shutil
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import psycopg

from core.common import Problem, require
from pilot import persist_archive as archive

BLOCK = 1024**2
MAXIMUM = 256 * BLOCK
_registry = {}
_guard = threading.Lock()


def check(ok):
    require(ok, 409, "VAULT_INVALID")


def identifier(value):
    check(isinstance(value, str) and re.fullmatch("[a-f0-9]{32}", value))
    return value


def validate(cfg):
    check(type(cfg) is dict)
    kind = cfg.get("kind")
    check(kind in ("local", "nas", "s3"))
    fields = {"kind", "site", "namespace", "quota", "reserve", "days"}
    check(set(cfg) == fields | ({"bucket", "endpoint", "region"} if kind == "s3" else {"path"}))
    identifier(cfg["site"])
    identifier(cfg["namespace"])
    for field, low, high in (("days", 0, 36500), ("quota", 1, 2**60), ("reserve", BLOCK, 2**60)):
        check(type(cfg[field]) is int and low <= cfg[field] <= high)
    if kind == "s3":
        u = urlsplit(cfg["endpoint"])
        check(
            u.scheme == "https"
            and u.hostname
            and not u.username
            and not u.password
            and u.path in ("", "/")
            and not u.query
            and not u.fragment
            and re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?/?", cfg["endpoint"])
        )
        check(
            re.fullmatch("[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", cfg["bucket"])
            and ".." not in cfg["bucket"]
            and re.fullmatch("[a-z0-9-]{1,50}", cfg["region"])
        )
    else:
        path = Path(cfg["path"])
        check(path.is_absolute() and path.resolve() == path and path.is_dir())
        for p in (path, *path.parents):
            archive.safe(p)
    return cfg


def credential(name, *, optional=False):
    # Linux can supply scoped systemd credentials without exposing them in the environment.
    folder = os.environ.get("CREDENTIALS_DIRECTORY")
    if folder and (Path(folder) / name).is_file():
        from pilot.hosted import read_secret

        raw = read_secret(Path(folder) / name)
    else:
        raw = os.environ.get(name)
    if optional and raw is None:
        return None
    check(
        isinstance(raw, str)
        and 1 <= len(raw) <= 8192
        and raw.isascii()
        and raw.isprintable()
        and not raw.isspace()
    )
    return raw


def s3_client(cfg):
    # No instance metadata, ambient profiles, public ACLs or custom trust bypasses.
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=cfg["endpoint"],
        region_name=cfg["region"],
        use_ssl=True,
        verify=True,
        aws_access_key_id=credential("SHIP_STORAGE_ACCESS"),
        aws_secret_access_key=credential("SHIP_STORAGE_SECRET"),
        aws_session_token=credential("SHIP_STORAGE_SESSION", optional=True),
        config=Config(
            connect_timeout=4,
            read_timeout=30,
            retries={"total_max_attempts": 2},
            s3={"addressing_style": "path"},
        ),
    )


class Store:
    def __init__(self, cfg, key):
        self.cfg = dict(validate(cfg))
        self.key = key
        self.prefix = "originals/" + cfg["site"] + "/" + cfg["namespace"] + "/"
        self.client = s3_client(cfg) if cfg["kind"] == "s3" else None

    def prepare(self):
        if self.client:
            self.client.head_bucket(Bucket=self.cfg["bucket"])
        elif self.cfg["kind"] == "nas":
            folder = Path(self.cfg["path"]) / self.prefix
            for p in (folder.parent.parent, folder.parent, folder):
                archive.safe(p)
                p.mkdir(mode=0o700, exist_ok=True)
            marker = folder / ".volume"
            archive.safe(marker)
            if not marker.exists():
                archive.store(marker, self.key, "volume/" + self.prefix, {"namespace": self.cfg["namespace"]})
        self.space(0)

    def path(self, uid):
        root = Path(self.cfg["path"])
        p = root / self.prefix / identifier(uid)
        for entry in (root, root / "originals", p.parent.parent, p.parent, p):
            archive.safe(entry)
        check(root.resolve() == root and p.resolve() == p and root.is_dir())
        if self.cfg["kind"] == "nas":
            marker = p.parent / ".volume"
            archive.safe(marker)
            check(marker.is_file() and marker.stat().st_size < 1024)
            check(
                archive.read(marker, self.key, "volume/" + self.prefix)
                == {"namespace": self.cfg["namespace"]}
            )
        return p

    def remote(self, uid):
        return dict(Bucket=self.cfg["bucket"], Key=self.prefix + identifier(uid))

    def free(self):
        if self.client:
            return None
        return shutil.disk_usage(self.path("0" * 32).parents[3]).free

    def space(self, size):
        available = self.free()
        require(available is None or available >= size + self.cfg["reserve"], 507, "VAULT_SPACE")

    @contextmanager
    def raw(self, uid):
        if self.client:
            with self.client.get_object(**self.remote(uid))["Body"] as stream:
                yield stream
        else:
            with self.path(uid).open("rb") as stream:
                yield stream

    def decode(self, uid, size, sha, output, *, encrypted=None):
        identifier(uid)
        check(0 < size <= MAXIMUM)
        digest = hashlib.sha256()
        with self.raw(uid) as src:
            for pos in range(0, size, BLOCK):
                length = min(size - pos, BLOCK)
                raw = src.read(length + 28)
                check(len(raw) == length + 28)
                plain = archive.unseal(self.key, self.prefix + uid + "/" + str(pos), raw)
                digest.update(plain)
                if output:
                    output.write(plain)
                if encrypted:
                    encrypted.write(raw)
            check(not src.read(1) and digest.hexdigest() == sha)
        if output:
            output.seek(0)

    def put(self, uid, size, sha, src):
        identifier(uid)
        check(0 < size <= MAXIMUM)
        self.space(size + 28 * ((size + BLOCK - 1) // BLOCK))
        dst = None if self.client else self.path(uid)
        if dst:
            dst.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            self.path(uid)
            if dst.exists():
                self.decode(uid, size, sha, None)
                return
        with tempfile.NamedTemporaryFile(dir=dst.parent if dst else None, delete=False) as tmp:
            tmpname = Path(tmp.name)
        try:
            with tmpname.open("w+b") as temp:
                src.seek(0)
                digest = hashlib.sha256()
                for pos in range(0, size, BLOCK):
                    length = min(size - pos, BLOCK)
                    data = src.read(length)
                    check(len(data) == length)
                    digest.update(data)
                    temp.write(archive.seal(self.key, self.prefix + uid + "/" + str(pos), data))
                check(not src.read(1) and digest.hexdigest() == sha)
                temp.flush()
                os.fsync(temp.fileno())
                if self.client:
                    temp.seek(0)
                    try:
                        self.client.put_object(**self.remote(uid), Body=temp, IfNoneMatch="*")
                    except Exception as exc:
                        if (
                            getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
                            != 412
                        ):
                            raise
            if dst:
                try:
                    os.link(tmpname, self.path(uid))
                except FileExistsError:
                    pass
                except OSError:
                    # Some mounted shares cannot hard-link. Exclusive create still forbids replacement.
                    with self.path(uid).open("xb") as target, tmpname.open("rb") as source:
                        try:
                            shutil.copyfileobj(source, target, BLOCK)
                            target.flush()
                            os.fsync(target.fileno())
                        except BaseException:
                            target.close()
                            self.path(uid).unlink(missing_ok=True)
                            raise
                if os.name == "posix":
                    fd = os.open(dst.parent, os.O_RDONLY | os.O_DIRECTORY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
            self.decode(uid, size, sha, None)
        finally:
            tmpname.unlink(missing_ok=True)

    def remove(self, uid):
        if self.client:
            self.client.delete_object(**self.remote(uid))
            try:
                self.client.head_object(**self.remote(uid))
            except Exception as exc:
                if getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode") == 404:
                    return
                raise
            raise Problem(409, "VAULT_DELETE")
        self.path(uid).unlink(missing_ok=True)


def address(c):
    return c.info.host, c.info.port, c.info.dbname


def bound(c):
    with _guard:
        return _registry.get(address(c))


def attach(c, store):
    with _guard:
        check(address(c) not in _registry)
        _registry[address(c)] = store


@contextmanager
def generation(owner, folder, key, restore):
    """Recovery always stages private copies, never binds to a source bucket or network share."""
    with psycopg.connect(owner) as c:
        name = address(c)
    # Keep the address, not a database connection, for the lifetime of the service.
    policy = folder / "objects.bin"
    try:
        if restore and (restore.parent / "originals").is_dir():
            source = restore.parent / "originals"
            archive.safe(source)
            cfg = archive.read(source / "policy", key, "vault-recovery/1")
            cfg.update(kind="local", path=str((folder / "objects").resolve()), days=0)
            target = Path(cfg["path"])
            check(target == folder.resolve() / "objects" and not target.exists())
            target.mkdir(mode=0o700)
            store = Store(cfg, key)
            for item in source.iterdir():
                if item.name == "policy":
                    continue
                archive.safe(item)
                dest = store.path(item.name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(item, dest)
            archive.store(policy, key, "vault/1", dict(cfg, path="@generation"))
        if policy.exists():
            archive.safe(policy)
            cfg = archive.read(policy, key, "vault/1")
            if cfg.get("path") == "@generation":
                cfg["path"] = str(folder / "objects")
            with _guard:
                check(name not in _registry)
                _registry[name] = Store(cfg, key)
        yield
    finally:
        with _guard:
            _registry.pop(name, None)
