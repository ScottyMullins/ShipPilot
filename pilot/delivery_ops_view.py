"""Figures for the pages of the main window. Read only, and safe while the workbench is running."""

import json
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

from pilot import persist_archive as ar
from pilot import site_names
from pilot.delivery_ops_field import ensure, path, public
from pilot.delivery_ops_probe import _read

BASE = Path(__file__).absolute().parents[1]


def _control(root):
    key = _read(root / "storage.key", 32)
    ensure(len(key) == 32)
    return json.loads(ar.unseal(key, "control-v1", _read(root / "storage.bin", 64 * 1024 * 1024)))


@public
def backups(home):
    """Every kept copy, newest first. None means that the workbench has not been started yet."""
    root = path(home)
    if not (root / "storage.bin").is_file():
        return None
    state = _control(root)
    return dict(
        failed=bool(state["last_error"]),
        items=[
            dict(
                id=r["id"],
                manual=r["kind"] == "manual",
                at=datetime.fromisoformat(r["at"]).timestamp(),
                bytes=r["bytes"],
                verified=bool(r["verified_at"]),
            )
            for r in state["backups"]
        ],
    )


@public
def naming(home):
    """The names chosen in the workbench, or None if nobody has chosen any there yet."""
    root = path(home)
    if not (root / "storage.bin").is_file():
        return None
    active = _control(root)["active"]
    saved = active and site_names.unseal(
        root / "generations" / ar.valid_id(active) / "business", _read(root / "storage.key", 32)
    )
    return saved["values"] if saved and saved["revision"] else None


def _weigh(folder, deadline):
    total, open_folders = 0, [folder]
    while open_folders and time.monotonic() < deadline:
        try:
            with os.scandir(open_folders.pop()) as entries:
                for entry in entries:
                    if entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        open_folders.append(entry.path)
                    else:
                        total += entry.stat(follow_symlinks=False).st_size
        except OSError:
            continue
    return total


def _kind(home, folder):
    """What a folder inside the business data holds."""
    parts = folder.relative_to(home).parts
    if parts[0] == "backups":
        return "backup"
    if parts[0] == "generations" and parts[-1] == "pg":
        return "database"
    return "footage" if parts[0] == "chain" or parts[-1] == "business" else "other"


@public
def space(*, business="", hub="", node="", copies="", program="", seconds=12):
    """How much of the disk each kind of data takes."""
    deadline = time.monotonic() + seconds
    sizes = dict.fromkeys(("footage", "database", "backup", "program", "other"), 0)
    where = next(path(p) for p in (business, hub, node) if p)
    if business and path(business).is_dir():
        home = path(business)
        for child in home.iterdir():
            inner = (
                [p for g in child.iterdir() if g.is_dir() for p in g.iterdir()]
                if child.name == "generations"
                else [child]
            )
            for folder in inner:
                sizes[_kind(home, folder)] += (
                    _weigh(folder, deadline) if folder.is_dir() else folder.stat().st_size
                )
    for folder, kind in ((hub, "database"), (node, "footage"), (copies, "backup"), (program, "program")):
        if folder and Path(folder).is_dir():
            sizes[kind] += _weigh(Path(folder), deadline)
    while not where.exists() and where != where.parent:
        where = where.parent
    disk = shutil.disk_usage(where)
    return dict(sizes=sizes, free=disk.free, total=disk.total, complete=time.monotonic() < deadline)


def changes(language, limit=5):
    """The newest section of the release notes that came with this version, as (point, detail) pairs."""
    name = "CHANGELOG.zh-CN.md" if language == "zh-CN" else "CHANGELOG.md"
    try:
        text = (BASE / name).read_text(encoding="utf8")
    except OSError:
        return []
    newest = re.split(r"^## .*$", text, flags=re.M)[1:2]
    points = re.findall(r"^- \*\*(.+?)\*\*[ ]*(.*)$", newest[0] if newest else "", re.M)
    plain = lambda s: re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s).replace("**", "").replace("`", "")  # noqa: E731
    return [(plain(a), plain(b)) for a, b in points[:limit]]
