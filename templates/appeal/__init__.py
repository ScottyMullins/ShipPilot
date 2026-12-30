"""One fixed, raster-only template. No user HTML, URLs, fonts or embedded source files.

The names of the warehouse, the shop and the stations are the only words in it that somebody typed.
"""

import os
from io import BytesIO
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

from core.common import require
from pilot import site_names
from pilot.appeal_words import speaker


def single(sources, role):
    matches = [m for m in sources if m["purpose"] == role]
    return matches[0] if len(matches) == 1 else None


def render(s, issues):
    page = Image.new("RGB", (1240, 1754), "white")
    g = ImageDraw.Draw(page)
    fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    english = s.get("template", "").endswith("-EN")
    say = speaker("en" if english else "zh-CN")

    def txt(x, y, value, size=29, color="#152f43", bold=False, width=1100):
        path = os.getenv("P1_REPORT_FONT") or str(fonts / ("msyhbd.ttc" if bold else "msyh.ttc"))
        f = ImageFont.truetype(path, size)
        while size > 16 and g.textlength(str(value), font=f) > width:
            size -= 1
            f = ImageFont.truetype(path, size)
        g.text((x, y), str(value), font=f, fill=color)

    def gram(v):
        return say("待补称") if v is None else f"{v:,} g"

    def box(y, h, fill):
        g.rounded_rectangle((68, y, 1172, y + h), 18, fill)

    mode = say("仅供内部预览" if issues else ("内部归档" if s["purpose"] == "INTERNAL" else "已核准材料"))
    names = site_names.clean(s.get("names", {}))
    place = site_names.place(names, "     ·     ")
    g.rectangle((0, 0, 1240, 195), "#123347")
    txt(78, 18 if place else 40, say("退件核对单"), 60, "white", True)
    if place:
        txt(78, 101, place, 30, "white", width=780)
    txt(
        78,
        147 if place else 128,
        f"{say('订单尾号')}  {s['tail']}     ·     {say('案件版本')} {s['case_version']}"
        f"     ·     {say('时间按 UTC 标注')}",
        26,
        "#c9e9ee",
    )
    txt(875, 63, mode, 35, "#ffda95", True, 300)
    txt(78, 236, f"{say('争点')}    {say(s['topic'])}", 39, bold=True)
    src = single(s["sources"], "SHIPMENT")
    ret = single(s["sources"], "RETURN")
    full = s["whole"]
    delta = (
        src["net"] - ret["net"]
        if src and ret and full and src["net"] is not None and ret["net"] is not None
        else None
    )
    box(335, 178, "#e4f4ee")
    txt(100, 365, say("净重差额   发货减退回"), 28, "#0d6759", True, 510)
    txt(
        100,
        408,
        gram(round(delta, 3)) if delta is not None else say("不作整箱比较"),
        52,
        "#0c6051",
        True,
        510,
    )
    state = {
        "IN_REVIEW": "复核中",
        "NEED_INFO": "待补证",
        "WAIT_RETURN": "待退件",
        "DECIDED": "已有意见",
        "CANCELLED": "已撤销",
        "CLOSED": "已办结",
    }.get(s["state"], "待核实")
    txt(650, 370, f"{say('审核状态')}   {say(state)}", 28, width=500)
    txt(650, 430, say("仅列称量事实，差额不能单独定责"), 26, width=500)
    for j, m in enumerate([src, ret]):
        x = 80 + j * 563
        txt(x, 573, "02   " + say("退回") if j else "01   " + say("发货"), 38, bold=True)
        if m is None:
            multi = sum(m["purpose"] == ("RETURN" if j else "SHIPMENT") for m in s["sources"]) > 1
            txt(
                x,
                652,
                say(
                    "多份记录，请逐箱核对"
                    if multi
                    else ("仅退款，不适用" if j and s["refund_only"] else "未提供对应材料")
                ),
                width=520,
            )
            continue
        at = m["time"][:19].replace("T", " ") + " UTC"
        if names.get(m.get("station")):
            at += "   ·   " + site_names.checked(names, m["station"])
        txt(x, 640, at, 24, width=520)
        txt(
            x,
            688,
            say("已校时" if m["clock"] == "SYNCED" else "工位时钟待核")
            + f"   ·   {say('称量版本')} {m['weight_version']}",
            24,
            width=520,
        )
        for i, (key, label) in enumerate(
            [
                ("gross", "毛重"),
                ("packaging", "包材"),
                ("ice", "冰袋"),
                ("other", "其他辅材"),
                ("net", "净重"),
            ]
        ):
            y = 753 + i * 70
            txt(x, y, say(label), 30, bold=i == 4, width=245)
            txt(x + 260, y, gram(m[key]), 30, "#0b6a5c" if i == 4 else "#152f43", True)
    box(1149, 207, "#fff1dd" if issues else "#e4f4ee")
    txt(100, 1174, say("材料限制" if issues else "材料已按快照核对"), 32, bold=True)
    tags = dict(
        MISSING_MEDIA="影像缺件",
        PLATFORM_NOT_VERIFIED="平台要求未核实",
        UNVERIFIED="原件未核验",
        UNAPPROVED="审批未通过",
        FROZEN="争议冻结",
        NEED_INFO="待补证",
        STALE="依据已变",
        WEIGHT="称量待核",
        MAPPING="待核归属",
        CLOCK="时钟待核",
        SCOPE="范围待核",
        MULTIPLE="多箱待逐件核对",
    )
    named = [say(tags[t]) if t in tags else t for t in sorted(set(issues))]
    text = (", " if english else "、").join(named) or say("只可按授权用途读取。执行提交后须另记平台回执。")
    lines = wrap(text, 66) if english else [text[i * 32 : (i + 1) * 32] for i in range(3)]
    for i, line in enumerate(lines[:3]):
        txt(100, 1230 + i * 38, line, 26)
    txt(80, 1405, f"{say('证据索引')}    {len(s['sources'])} {say('份清单')}", 32, bold=True)
    for i, m in enumerate(s["sources"][:3]):
        txt(
            82,
            1464 + i * 47,
            f"{i + 1:02}    "
            + say("发货" if m["purpose"] == "SHIPMENT" else "退回")
            + "     "
            + m["sha"][:16]
            + f"     {len(m['objects'])} {say('件素材')}    "
            + say("缺项待核" if m["missing"] else "已登记"),
            24,
        )
    txt(
        82,
        1636,
        say(
            "下一步    内部核对缺项、补证并复核，禁止外发。"
            if issues
            else "附件来源及版本见校验清单，原件由授权人员查看。"
        ),
        28,
        "#12574f",
        True,
    )
    txt(82, 1697, f"{say('快照')}  {s['snapshot_id']}", 19)
    png = BytesIO()
    pdf = BytesIO()
    page.save(png, format="PNG")
    page.save(pdf, format="PDF", resolution=150, title="Evidence", quality=92)
    return pdf.getvalue(), png.getvalue()


def redact(raw, box=None):
    # A visible rectangle must come from the approved version-specific mask.
    with Image.open(BytesIO(raw)) as im:
        require(im.width * im.height <= 16000000, 422, "IMAGE_SIZE")
        out = Image.new("RGB", im.size, "#203745")
        if box:
            x, y, right, bottom = box
            require(0 <= x < right <= im.width and 0 <= y < bottom <= im.height, 422, "MASK")
            out.paste(im.crop(box).convert("RGB"), (x, y))
        out.thumbnail((1200, 1200))
        buf = BytesIO()
        out.save(buf, "PNG")
        return buf.getvalue()
