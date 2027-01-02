"""Each restore point has its own authenticated index and owns a directory of immutable blocks."""

import hashlib
import os
import re
import tempfile
from pathlib import Path, PurePosixPath

from cryptography.exceptions import InvalidTag

from core.common import require
from pilot import persist_archive as ar


def valid(condition):
    require(condition, 409, "BACKUP_INVALID")


def context(install, digest):
    return "ship-block/1/" + ar.valid_id(install) + "/" + digest


def checked_entries(doc):
    names = set()
    for row in doc["blocks"]:
        name, length, expected, refs = row
        rel = PurePosixPath(name)
        valid(
            rel.as_posix() == name
            and rel.parts
            and not rel.is_absolute()
            and ".." not in rel.parts
            and not Path(name).is_reserved()
            and not any(c in name for c in "\\:\0")
            and all(p.rstrip(" .") == p for p in rel.parts)
            and name.casefold() not in names
            and type(length) is int
            and length >= 0
            and len(refs) == (length + ar.BLOCK - 1) // ar.BLOCK
        )
        names.add(name.casefold())
        yield name, length, expected, refs


def pack(base, key, info, sources, previous=None):
    ident = ar.valid_id(info["id"])
    dest = base / ident
    valid(not dest.exists())
    available = {}
    if previous:
        folder = base / ar.valid_id(previous)
        ar.safe(folder)
        ar.safe(folder / "index")
        old = ar.read(folder / "index", key, ar.FORMAT + previous)
        valid(old["info"]["id"] == previous and old["info"]["install"] == info["install"])
        if "blocks" in old:
            for _, _, _, refs in checked_entries(old):
                for digest, num in refs:
                    valid(type(num) is int and num >= 0)
                    available[digest] = folder / str(num)
    added = 0
    linked = 0
    files = []
    number = 0
    with tempfile.TemporaryDirectory(dir=base, prefix=".partial-") as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir()
        for name, path in sources:
            ar.safe(path)
            digest = hashlib.sha256()
            length = 0
            refs = []
            with path.open("rb") as src:
                while block := src.read(ar.BLOCK):
                    sha = hashlib.sha256(block).hexdigest()
                    target = stage / str(number)
                    source = available.get(sha)
                    if source is not None:
                        ar.safe(source)
                        try:
                            if source.stat().st_size != len(block) + 28:
                                source = None
                            elif ar.unseal(key, context(info["install"], sha), source.read_bytes()) != block:
                                source = None
                            else:
                                os.link(source, target)
                                linked += len(block)
                        except (InvalidTag, OSError):
                            source = None
                    if source is None:
                        with target.open("xb") as f:
                            f.write(ar.seal(key, context(info["install"], sha), block))
                            f.flush()
                            os.fsync(f.fileno())
                        added += target.stat().st_size
                    refs.append([sha, number])
                    number += 1
                    digest.update(block)
                    length += len(block)
            files.append([name, length, digest.hexdigest(), refs])
        doc = dict(info=info, blocks=files, reused_bytes=linked, new_bytes=added)
        ar.store(stage / "index", key, ar.FORMAT + ident, doc)
        added += (stage / "index").stat().st_size
        ar.unpack(stage, key, ident)
        os.rename(stage, dest)
    return added


def unpack(folder, key, ident, target, doc):
    valid(doc["info"]["id"] == ident and len(doc["blocks"]) == doc["info"]["files"])
    number = 0
    for name, length, expected, refs in checked_entries(doc):
        out = None
        if target is not None:
            dest = target / name
            valid(dest.resolve().is_relative_to(target.resolve()))
            dest.parent.mkdir(parents=True, exist_ok=True)
            out = dest.open("xb")
        digest = hashlib.sha256()
        try:
            for pos, (sha, n) in enumerate(refs):
                valid(n == number and re.fullmatch("[a-f0-9]{64}", sha))
                path = folder / str(number)
                ar.safe(path)
                size = min(ar.BLOCK, length - pos * ar.BLOCK)
                valid(path.is_file() and path.stat().st_size == size + 28)
                raw = ar.unseal(key, context(doc["info"]["install"], sha), path.read_bytes())
                valid(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha)
                digest.update(raw)
                if out:
                    out.write(raw)
                number += 1
            valid(digest.hexdigest() == expected)
            if out:
                out.flush()
                os.fsync(out.fileno())
        finally:
            if out:
                out.close()
    valid(len(list(folder.iterdir())) == number + 1)
    return doc["info"]
