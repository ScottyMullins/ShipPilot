"""Strict, bounded spreadsheet reader for business orders. No workbook code is executed."""

import base64
import csv
import io
import re
import unicodedata
import zipfile
import zlib
from decimal import Decimal
from hashlib import sha256
from pathlib import PurePosixPath
from xml.etree import ElementTree as XML

from core.common import Problem, require
from pilot.region import CURRENCIES, WHOLE

COLUMNS = ("order_no", "sku", "product", "quantity", "unit_g", "unit_price", "currency", "tracking_no", "carrier")
ALIASES = dict(zip(("订单号", "商品编码", "商品名称", "数量", "单重克", "单价", "币种", "运单号", "承运商"), COLUMNS))
ALIASES.update({"订单编号": "order_no", "单重(g)": "unit_g", "物流单号": "tracking_no", "商品名": "product"})
MAX_FILE = 4 * 1024**2
MAX_ROWS = 5000
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def check(ok, code="BIZ_FILE"):
    require(ok, 422, code)


def decode64(value, limit):
    check(type(value) is str and 0 < len(value) <= (limit+2)//3*4)
    try:
        data = base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise Problem(422, "BIZ_FILE") from exc
    check(0 < len(data) <= limit)
    return data


def text(value, size=80, optional=False):
    check(type(value) is str)
    value = unicodedata.normalize("NFC", value.strip())
    check(len(value) <= size and (value or optional) and value.isprintable() and value[:1] not in ("=", "-", "+", "@"))
    return value


def identifier(value):
    clean = text(value)
    check(re.fullmatch(r"[\w][\w./:-]{0,79}", clean) and ".." not in clean)
    return clean


def integer(value, low, high):
    check(type(value) in (int, str) and re.fullmatch(r"[0-9]{1,9}", str(value)))
    value = int(value)
    check(low <= value <= high)
    return value


def _xml(z, name):
    raw = z.read(name)
    # Accept UTF-8 OOXML only. Block entities, DTDs and unexpected encodings before parsing.
    check(b"\0" not in raw and not re.search(br"<!\s*(?:DOCTYPE|ENTITY)", raw, re.I))
    raw.decode("utf-8-sig")
    check(not re.search(br"<\?xml[^>]*encoding\s*=\s*['\"](?!utf-8['\"])", raw[:256], re.I))
    return XML.fromstring(raw)


def _strings(node):
    check(node is not None)
    return "".join(t.text or "" for t in node.iter(SHEET+"t"))


def excel(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = z.infolist()
        check(0 < len(files) <= 128 and len(set(z.namelist())) == len(files))
        check(sum(f.file_size for f in files) <= 16*1024**2)
        for f in files:
            path = PurePosixPath(f.filename)
            check(not path.is_absolute() and ".." not in path.parts and "\\" not in f.filename and
                  not f.flag_bits & 1 and f.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
            check(not f.filename.lower().endswith((".bin", ".xlsm")) and "externallinks/" not in f.filename.lower())
            if f.filename.endswith(".rels"):
                check(all(rel.get("TargetMode", "Internal") == "Internal" for rel in _xml(z, f.filename)))
        book = _xml(z, "xl/workbook.xml")
        sheets = list(book.iter(SHEET+"sheet"))
        check(len(sheets) == 1 and sheets[0].get("state", "visible") == "visible", "BIZ_SINGLE_SHEET")
        targets = [rel.get("Target") for rel in _xml(z, "xl/_rels/workbook.xml.rels")
                   if rel.get("Id") == sheets[0].get(REL) and rel.get("Type", "").endswith("/worksheet")]
        check(len(targets) == 1 and re.fullmatch(r"(?:/xl/)?worksheets/[\w-]+\.xml", targets[0] or ""))
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = [_strings(n) for n in _xml(z, "xl/sharedStrings.xml").findall(SHEET+"si")]
        styles = []
        if "xl/styles.xml" in z.namelist():
            root = _xml(z, "xl/styles.xml")
            styles = [s.get("numFmtId", "0") for s in root.findall(SHEET+"cellXfs/"+SHEET+"xf")]
        sheet = _xml(z, "xl/"+targets[0].removeprefix("/xl/"))
        check(sheet.tag == SHEET+"worksheet" and sheet.find(SHEET+"mergeCells") is None)
        last = 0
        for row in sheet.findall(SHEET+"sheetData/"+SHEET+"row"):
            number = integer(row.get("r"), last+1, 1048576)
            last = number
            check(row.get("hidden", "0") in ("0", "false"))
            cells, numeric = {}, set()
            for cell in row.findall(SHEET+"c"):
                addr = re.fullmatch(r"([A-Z])([0-9]+)", cell.get("r", ""))
                check(addr and addr[2] == str(number))
                idx = ord(addr[1])-65
                check(idx not in cells)
                kind = cell.get("t", "n")
                v = cell.findtext(SHEET+"v", "")
                if cell.find(SHEET+"f") is not None or kind not in ("s", "inlineStr", "n", "str"):
                    v = "=invalid"
                elif kind == "s":
                    v = shared[integer(v, 0, len(shared)-1)]
                elif kind == "inlineStr":
                    # Spreadsheet writers can emit an explicitly blank inline cell without an is node.
                    inline = cell.find(SHEET+"is")
                    check(inline is not None or (not len(cell) and not (cell.text or "").strip()))
                    v = _strings(inline) if inline is not None else ""
                elif kind == "n" and v:
                    numeric.add(idx)
                    if "s" in cell.attrib:
                        style = integer(cell.get("s"), 0, len(styles)-1)
                        if styles[style] not in ("0", "1", "2", "3", "4", "49"):
                            v = "=format"
                cells[idx] = v
            yield number, [cells.get(i, "") for i in range(max(cells, default=-1)+1)], numeric


def csv_rows(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    for row in reader:
        yield reader.line_num, row, set()


def normalize(row):
    code = row["currency"].upper()
    check(code in CURRENCIES, "currency")
    price = row["unit_price"]
    check(re.fullmatch(r"(?:0|[1-9][0-9]{0,7})(?:\.[0-9]{1,2})?", price), "unit_price")
    cents = int(Decimal(price)*100)
    check(code not in WHOLE or cents % 100 == 0, "unit_price")
    clean = {}
    for key, parser in [
        ("order_no", identifier), ("sku", identifier), ("product", lambda x: text(x, 160)),
        ("tracking_no", lambda x: identifier(x) if x else ""),
        ("carrier", lambda x: text(x, 64, True)),
        ("quantity", lambda x: integer(x, 1, 100000)),
        ("unit_g", lambda x: integer(x, 1, 10000000)),
    ]:
        try:
            clean[key] = parser(row.get(key, ""))
        except Problem as exc:
            raise Problem(422, key) from exc
    return dict(clean, currency=code, price_hundredths=cents)


def parse(kind, raw):
    check(kind in ("csv", "xlsx") and 0 < len(raw) <= MAX_FILE)
    orders, errors, seen = {}, [], set()
    count = 0
    try:
        stream = csv_rows(raw) if kind == "csv" else excel(raw)
        _, header, _ = next(stream)
        header = [ALIASES.get(v.strip().lower(), v.strip().lower()) for v in header]
        check(len(header) == len(set(header)) and set(COLUMNS[:7]) <= set(header) <= set(COLUMNS), "BIZ_HEADER")
        for n, row, numeric in stream:
            if not any(row):
                continue
            count += 1
            check(count <= MAX_ROWS, "BIZ_ROWS")
            try:
                check(len(row) <= len(header), "columns")
                doc = dict(zip(header, (v.strip() for v in row+[""]*(len(header)-len(row)))))
                for i in numeric:
                    check(header[i] not in {"order_no","tracking_no","sku"} or
                          re.fullmatch(r"[0-9]{1,15}", doc[header[i]]), header[i])
                line = normalize(doc)
                ref = line.pop("order_no")
                meta = {k:line.pop(k) for k in ("currency","tracking_no","carrier")}
                order = orders.setdefault(ref, dict(order_no=ref, **meta, lines=[], row=n, total=0, expected_g=0))
                check(all(meta[k] == order[k] for k in meta), "order_conflict")
                check((ref, line["sku"]) not in seen, "duplicate_sku")
                seen.add((ref,line["sku"]))
                check(len(order["lines"]) < 100, "line_limit")
                order["lines"].append(line)
                order["total"] += line["price_hundredths"]*line["quantity"]
                order["expected_g"] += line["unit_g"]*line["quantity"]
                check(order["expected_g"] <= 999999999 and order["total"] < 2**53, "total")
            except Problem as exc:
                errors.append(dict(row=n, field=exc.code))
    except (zlib.error, EOFError, ValueError, IndexError, KeyError, StopIteration, csv.Error, XML.ParseError, zipfile.BadZipFile,
            RuntimeError, OSError, NotImplementedError, OverflowError, LookupError) as exc:
        raise Problem(422,"BIZ_FILE") from exc
    check(count > 0, "BIZ_EMPTY")
    return dict(sha256=sha256(raw).hexdigest(), rows=count, orders=list(orders.values()), errors=errors)
