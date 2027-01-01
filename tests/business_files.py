"""Generated, non-customer inputs for the production file boundary."""

from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED

import av
import pytest
from PIL import Image

from core.common import Problem
from pilot.business_import import COLUMNS, MAX_ROWS, parse
from pilot.business_media import inspect

HEADER = ",".join(COLUMNS)+"\n"
ROW = "00012,AX2,Paper,2,210,3.90,USD,000000217,Parcel"
N = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def workbook(row=ROW, extra="", count=1, blank=()):
    out = BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{N}" xmlns:r="{R}"><sheets>'+
                   '<sheet name="Orders" sheetId="1" r:id="rId1"/>'*count+'</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships><Relationship Id="rId1" Type="{R}/worksheet" Target="/xl/worksheets/sheet1.xml"/></Relationships>')
        header = "".join(f'<c r="{chr(65+i)}1" t="inlineStr"><is><t>{v}</t></is></c>' for i,v in enumerate(COLUMNS))
        fields = row.split(",")
        z.writestr("xl/sharedStrings.xml",f'<sst xmlns="{N}"><si><t>{fields[0]}</t></si></sst>')
        cells = '<c r="A2" t="s"><v>0</v></c>'
        for i,v in enumerate(fields[1:],1):
            if i in blank:
                cells += f'<c r="{chr(65+i)}2" t="inlineStr"></c>'
                continue
            kind = "n" if i in (3,4,5) else "str"
            cells += f'<c r="{chr(65+i)}2" t="{kind}">{extra if i==1 else ""}<v>{v}</v></c>'
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{N}"><sheetData><row r="1">{header}</row><row r="2">{cells}</row></sheetData></worksheet>')
    return out.getvalue()


def photo(fmt="PNG"):
    b = BytesIO()
    Image.new("RGB",(256,240),"steelblue").save(b,format=fmt)
    return b.getvalue()


def movie():
    b = BytesIO()
    with av.open(b, "w", format="mp4") as out:
        s = out.add_stream("mpeg4",rate=10)
        s.cctx.width, s.cctx.height = 128,128
        for i in range(7):
            f = av.VideoFrame.from_image(Image.new("RGB",(128,128),(i*20,120,90)))
            out.mux(s.encode(f))
        out.mux(s.encode())
    return b.getvalue()


def test_excel_csv_same():
    a = parse("csv", (HEADER +ROW).encode("utf-8-sig"))
    b = parse("xlsx",workbook())
    assert a["orders"] == b["orders"] and a["errors"]==b["errors"]==[]
    x, = b["orders"]
    assert (x["order_no"],x["tracking_no"],x["total"],x["expected_g"])==("00012","000000217",780,420)


@pytest.mark.parametrize("kind,data",[
    ("xls",b"test"),("csv",b"\xff"),("csv",b"a,b\n1,2"), ("csv",HEADER.encode()),
    ("csv",(HEADER+("a\n"*(MAX_ROWS+1))).encode()), ("csv",(HEADER.replace("currency","sku")+ROW).encode()),
    ("xlsx",b"<bad/>"),("xlsx",workbook(count=2)), ("xlsx",workbook()[:-18]),
    ("csv",b"a"*(4*1024**2+1)),
])
def test_bad_file(kind,data):
    with pytest.raises(Problem):
        parse(kind,data)


@pytest.mark.parametrize("i,bad",[
    (0,"=1"),(1,"-99"),(2,"+SUM()"),(3,"0"),(3,"-1"),(3,"1.2"),(4,"-1"),(4,"1e2"),
    (5,"$1.20"),(5,"3.922"),(5,"NaN"),(6,"JPY"),(6,"xxx"),(7,"@ref"),(8,"@bad"),
])
def test_reject_row(i,bad):
    row = ROW.split(",")
    row[i] = bad
    info = parse("csv",(HEADER+",".join(row)).encode())
    assert info["errors"]==[{"row":2,"field":"unit_price" if bad=="JPY" else COLUMNS[i]}]


def test_formula_rejected_even_with_cached_result():
    assert parse("xlsx",workbook(extra="<f>1+2</f>"))["errors"]==[{"row":2,"field":"sku"}]


def test_blank_inline_optional():
    result = parse("xlsx", workbook(blank=(7,8)))
    assert result["errors"] == []
    assert result["orders"][0]["tracking_no"] == result["orders"][0]["carrier"] == ""


def test_blank_inline_required():
    result = parse("xlsx", workbook(blank=(1,7,8)))
    assert result["errors"] == [{"row":2,"field":"sku"}]
    assert result["orders"] == []


def test_multi_item_and_collision():
    result = parse("csv",(HEADER+"\n".join([ROW,ROW.replace("AX2","AX3"),ROW,ROW.replace("USD","CAD")])).encode())
    assert result["orders"][0]["total"]==1560
    assert result["errors"]==[{"row":4,"field":"duplicate_sku"},{"row":5,"field":"order_conflict"}]


@pytest.mark.parametrize("ext,fmt",[("png","PNG"),("jpg","JPEG")])
def test_original_photo(ext,fmt):
    assert inspect(BytesIO(photo(fmt)),ext)==dict(width=256,height=240)


@pytest.mark.parametrize("kind,data",[("jpg",b"jpg"),("png",photo("JPEG")),("mp4",photo()),
                                       ("mov",b"1234ftyp" + bytes(100)),("jpg",photo("JPEG")[:-50])])
def test_reject_media(kind,data):
    with pytest.raises(Problem):
        inspect(BytesIO(data),kind)


def test_local_movie():
    movie_bytes = movie()
    info = inspect(BytesIO(movie_bytes),"mp4")
    assert info["duration_ms"]==700 and info["width"]==128
    with pytest.raises(Problem):
        inspect(BytesIO(movie_bytes[:-200]),"mp4")
