"""Generated sheets in both languages. Synthetic pictures only, no lab, hardware or PG required."""

import itertools
import re

import pytest
from PIL import Image

from pilot import appeal_render, dossier_sheet
from pilot.appeal_words import ENGLISH, speaker
from templates.appeal import render

HAN = re.compile(r"[\u3400-\u9fff]")
FLAGS = ["MISSING_MEDIA", "PLATFORM_NOT_VERIFIED", "WEIGHT", "SCOPE", "CLOCK", "MULTIPLE", "MAPPING"]


def source(purpose, net):
    return dict(
        purpose=purpose,
        net=net,
        gross=None if net is None else net + 480,
        packaging=180,
        ice=300,
        other=0,
        time="2026-12-29T05:19:32.000Z",
        clock="SYNCED" if purpose == "SHIPMENT" else "LOST",
        weight_version=2,
        sha="a" * 64,
        objects=[1] * 11,
        missing=[] if purpose == "SHIPMENT" else ["x"],
    )


def snapshot(**changes):
    base = dict(
        template="DEMO-PREVIEW-1-EN",
        purpose="INTERNAL",
        tail="***2601",
        case_version=3,
        topic="核对净重差异",
        sources=[source("SHIPMENT", 2500), source("RETURN", 1500)],
        whole=True,
        state="IN_REVIEW",
        refund_only=False,
        snapshot_id="e81e50fd-e239-4cce-9790-3bf610f18f0f",
    )
    return base | changes


@pytest.fixture
def drawn(monkeypatch):
    """Collect every caption that reaches the page."""
    from PIL import ImageDraw

    seen = []
    original = ImageDraw.ImageDraw.text

    def text(self, xy, value, *args, **kw):
        seen.append(value)
        return original(self, xy, value, *args, **kw)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    return seen


@pytest.mark.parametrize(
    "case",
    [
        dict(),
        dict(state="NEED_INFO", topic="封签核对", whole=False),
        dict(state="WAIT_RETURN", topic="货品数量核对", sources=[source("SHIPMENT", None)]),
        dict(state="DECIDED", topic="核对退件依据", refund_only=True, sources=[]),
        dict(state="CANCELLED", topic="核对称量范围与缺失材料", purpose="SUBMISSION"),
        dict(state="CLOSED", sources=[source("SHIPMENT", 2500)] * 2 + [source("RETURN", 1500)] * 2),
        dict(state="UNKNOWN"),
    ],
)
@pytest.mark.parametrize(
    "issues", [[], FLAGS, ["UNVERIFIED", "UNAPPROVED", "FROZEN", "NEED_INFO", "STALE"]]
)
def test_review_sheet_has_no_chinese_left_in_english(drawn, case, issues):
    pdf, png = render(snapshot(**case), issues)
    assert pdf.startswith(b"%PDF") and png.startswith(b"\x89PNG")
    assert drawn and not [value for value in drawn if HAN.search(value)]


def test_review_sheet_keeps_its_chinese_version(drawn):
    render(snapshot(template="DEMO-PREVIEW-1"), FLAGS)
    assert "退件核对单" in drawn and "争点    核对净重差异" in drawn


def shots(*names):
    return {n: (Image.new("RGB", (320, 180), "#456"), dict(ms=12345, frame=37)) for n in names}


@pytest.mark.parametrize(
    "note,mark", list(itertools.product(("WEIGHT", "SEAL", "COUNT"), ("NONE", "RETURN")))
)
@pytest.mark.parametrize(
    "refund,weights", [(False, (2500, 1500)), (False, (1500, 1500)), (True, (2500, None))]
)
def test_summary_has_no_chinese_left_in_english(drawn, note, mark, refund, weights):
    spec = dict(
        language="en", ship_g=weights[0], return_g=weights[1], refund_only=refund, comparable=not refund
    )
    spec.update(mask="STRICT", mark=mark, x=20, y=80, note=note, compact=False, reference="8FA2C01B")
    for present in ((), ("ship", "seal"), ("ship", "seal", "return")):
        appeal_render.draw_summary(spec, shots(*present))
    assert drawn and not [value for value in drawn if HAN.search(value)]


def test_every_caption_is_translated_once():
    assert all(HAN.search(k) and v.strip() and not HAN.search(v) for k, v in ENGLISH.items())
    assert speaker("zh-CN")("退回") == "退回" and speaker("en")("退回") == "Returned"
    with pytest.raises(KeyError):
        speaker("en")("没有登记的文字")


def history(**changes):
    seal = dict(station="ST-03", net_g=2500, receipt="09bf3ba2")
    back = dict(
        station="RC-02", net_g=1500, receipt="373771c1", warnings=["退货账面 1800 克，模拟采集 1500 克"]
    )
    note = dict(decision="DISPUTE", note='<img src="https://example.invalid/x">少了 4 个')
    return [
        dict(cid="", action="seal", at="2026-12-29 05:19:32", actor="甲", body=seal),
        dict(cid="1", action="seal", at="2026-12-30 03:19:08", actor="乙", body=back | changes),
        dict(cid="1", action="judge", at="2026-12-30 09:02:11", actor="丙", body=note),
    ]


def sheet(events, kind="RETURN_REFUND"):
    order = dict(ordered="2026-12-28 21:15", net=2500)
    return dossier_sheet.build("MO-00000001", "MA-00000001", order, dict(kind=kind), events, {"a": b"x"})


def test_cover_sheet_states_the_difference_in_both_languages():
    page = sheet(history())
    for text in ("退回少了", "Lighter by", "1,000 g", "建议申诉", "Dispute the return", "listed 1800 g"):
        assert text in page
    assert "Heavier by" in sheet(history(net_g=2600)) and "仅退款" in sheet(history()[:1], "REFUND_ONLY")


def test_cover_sheet_cannot_load_or_run_anything():
    page = sheet(history())
    assert "<img" not in page and "&lt;img" in page
    assert not re.search(r"<(script|link|iframe|object|a)\b|url\(|@import", page)
    assert "default-src 'none'" in page
