"""Own names for the warehouse, the shop and the stations.

The codes never change. They are part of signatures, database checks and evidence that has already left
the building, so a name only stands in for a code on screens and on new documents.
"""

import json
import re
import time
import unicodedata
from contextlib import contextmanager
from uuid import uuid4

from cryptography.exceptions import InvalidTag

from core import audit
from core.common import Problem, require
from core.db import isolated
from core.uow import Context
from pilot import persist_archive as archive

WAREHOUSE, SHOP = "WH1", "SHOP-A"
STATIONS = ("ST-03", "ST-04", "RC-02", "RC-03")
CODES = (WAREHOUSE, SHOP, *STATIONS)
LABELS = dict(
    zip(CODES, ("仓库", "店铺", "发货工位", "备用发货工位", "退货工位", "备用退货工位"), strict=True)
)
TROUBLE = {
    "NAME_LONG": "「{}」的名称太长，最多 16 个汉字或 32 个字母。",
    "NAME_MARKS": "「{}」的名称要用文字或数字开头，符号只能用空格和 - _ . · & ' # + ( )。",
    "NAME_TAKEN": "「{}」和别的名称或编号重复了，请换一个。",
}
# The names in use lie next to the business data, so a backup and its audit trail always agree on them.
SEALED, CONTEXT = "names.bin", "site-names"
# A plain copy for a program that may show the names but not change them.
FILE = "names.json"
WIDTH = 32
# The fonts of the printed sheets can draw all of these. A name starts with a letter or a digit, so a
# spreadsheet never reads it as a formula, and it holds nothing that could end a path, a tag or a quote.
LETTER = (
    "0-9A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u0400-\u045f"
    "\u3005-\u3007\u3041-\u3096\u30a1-\u30fa\u30fc\u3400-\u4dbf\u4e00-\u9fff"
)
SHAPE = re.compile(f"[{LETTER}][{LETTER} ._·&'’#+()（）-]*")
CODE = re.compile("|".join(map(re.escape, CODES)))
BLANK = dict(revision=0, values={})


def width(text):
    """Chinese characters take two places, everything else one."""
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def tidy(text):
    """The same name typed on another keyboard stays the same: composed letters, plain digits, single spaces."""
    plain = "".join(
        unicodedata.normalize("NFKC", ch) if "\uff01" <= ch <= "\uff5e" and ch not in "（）" else ch
        for ch in unicodedata.normalize("NFC", text)
    )
    return " ".join(plain.split())


def clean(names):
    """Check everything a person typed. Blank fields and repeated codes mean "keep the standard name"."""
    require(isinstance(names, dict) and set(names) <= set(CODES), 422, "NAME_FIELDS")
    result: dict[str, str] = {}
    for code in CODES:
        text = names.get(code, "")
        require(isinstance(text, str) and len(text) <= 200, 422, "NAME_LONG", code)
        text = tidy(text)
        if not text or text.casefold() == code.casefold():
            continue
        require(width(text) <= WIDTH, 422, "NAME_LONG", code)
        require(SHAPE.fullmatch(text), 422, "NAME_MARKS", code)
        others = {c.casefold() for c in CODES if c != code}
        if code in STATIONS:
            others |= {result[c].casefold() for c in STATIONS if c in result}
        require(text.casefold() not in others, 422, "NAME_TAKEN", code)
        result[code] = text
    return result


def explain(problem):
    """The reason in words, for a program without the web console."""
    return TROUBLE.get(problem.code, "名称没有填对，请检查。").format(LABELS.get(problem.field, "名称"))


# Reading


def patient(work):
    """Windows refuses a file for the moment in which another program reads or replaces it."""
    for pause in (0.02, 0.1, 0.3):
        try:
            return work()
        except PermissionError:
            time.sleep(pause)
    return work()


def stored(path):
    """Names in a plain copy. If it cannot be read, the codes are shown instead."""
    try:
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8192, 409, "NAME_FILE")
        data = json.loads(patient(path.read_bytes))
        return clean(data["names"]) if data["format"] == 1 else {}
    except (OSError, ValueError, KeyError, TypeError, RecursionError, Problem):
        return {}


def unseal(folder, key):
    """The names kept with one generation of business data, or None if nobody has chosen any yet."""
    path = folder / SEALED
    if not path.exists():
        return None
    archive.safe(path)
    data = archive.read(path, key, CONTEXT)
    return dict(revision=int(data["revision"]), values=clean(data["values"]))


def _saved(env):
    return getattr(env, "naming", None) or BLANK


def central(env):
    """On a station PC the central PC decides the names. This is where its copy is kept."""
    home = getattr(getattr(env, "repo", None), "node_home", None)
    return home / FILE if home else None


def current(env):
    """Only the names somebody chose. Everything that is missing keeps its code."""
    copy = central(env)
    return stored(copy) if copy else dict(_saved(env)["values"])


def state(env):
    return dict(revision=_saved(env)["revision"], names=current(env), central=bool(central(env)))


def checked(names, code):
    """Name and code together, for places where people compare a sheet with the signed record."""
    return f"{names[code]} {code}" if names.get(code) else code


def swap(names, text, mark=False):
    """Put the names where a finished sentence has the codes."""
    return CODE.sub(lambda m: checked(names, m[0]) if mark else names.get(m[0], m[0]), text)


def place(names, mark=" · "):
    """Warehouse and shop for the head of a document, or nothing if neither has a name."""
    return mark.join(names[c] for c in (WAREHOUSE, SHOP) if names.get(c))


# Writing


def write(path, names):
    data = archive.encode(dict(format=1, names=clean(names)))
    patient(lambda: archive.atomic(path, data))


def share(env):
    """Leave a copy for the central service, which hands it to the station PCs."""
    home = getattr(getattr(env, "repo", None), "network_home", None)
    names = _saved(env)["values"]
    if home and home.is_dir() and stored(home / FILE) != names:
        try:
            write(home / FILE, names)
        except OSError:
            # The stations go on showing the names they have. The next start tries again.
            print("名称未能同步到中央服务，下次启动时会重试。", flush=True)


def _keep(env, saved):
    repo = getattr(env, "repo", None)
    if repo:
        patient(lambda: archive.store(env.root / SEALED, repo.key, CONTEXT, saved))
    env.naming = saved
    share(env)


@contextmanager
def settled(env):
    """Take new names back if the transaction with their audit entry does not commit."""
    before = _saved(env)
    try:
        yield
    except BaseException:
        if _saved(env) is not before:
            _keep(env, before)
        raise


def change(env, c, x, names, revision):
    """Save names and record who changed what. Call inside `settled` and the transaction of `c`."""
    require(not central(env), 409, "NAME_CENTRAL")
    saved = _saved(env)
    require(type(revision) is int and revision == saved["revision"], 409, "STALE_NAMES")
    values = clean(names)
    before = saved["values"]
    changes = [[k, before.get(k, ""), values.get(k, "")] for k in CODES if before.get(k) != values.get(k)]
    if changes:
        revision += 1
        audit.append(c, x, "SITE_NAMES", SHOP, dict(revision=revision, changes=changes))
        _keep(env, dict(revision=revision, values=values))
    return dict(revision=revision, names=values)


def begin(env, names, actor):
    """Names from the first setup. Nobody can sign in as a supervisor yet, but the entry is the same."""
    if repo := getattr(env, "repo", None):
        # Copies made before this entry no longer match the present state.
        repo.change()
    with settled(env), isolated(env.dsns["api"], "DEMO", "ship_api") as c:
        change(env, c, Context("DEMO", actor, str(uuid4())), names, _saved(env)["revision"])


def load(env, seed=None):
    """Bring back the names of this data, or take over those typed in the Windows program."""
    try:
        env.naming = unseal(env.root, env.repo.key)
        fresh = not _saved(env)["revision"] and not central(env)
        if fresh and seed and (names := stored(seed)):
            begin(env, names, "system")
    except (Problem, OSError, ValueError, KeyError, TypeError, InvalidTag) as exc:
        # Names are only for reading. Whatever happens to them, the warehouse has to open.
        print("名称未能读取，先显示编号。", type(exc).__name__, flush=True)
    if _saved(env)["revision"]:
        share(env)
