"""A printable cover sheet for the evidence package. English and Chinese side by side, no scripts or links."""

import re
from html import escape

from pilot import site_names

DECISIONS = {
    "AGREE": ("支持这次退货", "Accept the return"),
    "DISPUTE": ("建议申诉", "Dispute the return"),
    "MORE": ("需要补充证据", "More evidence needed"),
}
STEPS = {
    "seal": ("封存原片", "Footage sealed"),
    "submit": ("补充材料", "Evidence added"),
    "judge": ("风控意见", "Risk opinion"),
    "request": ("申请制包", "Package requested"),
    "approve": ("主管批准", "Approved"),
    "reject": ("退回重核", "Sent back"),
    "withdraw": ("撤回授权", "Withdrawn"),
}
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#eef1f3;color:#17212b;
font:15px/1.6 "Segoe UI",-apple-system,Roboto,Arial,"PingFang SC","Microsoft YaHei","Noto Sans CJK SC",sans-serif}
main{max-width:860px;margin:24px auto;padding:36px 44px 40px;background:#fff}
h1{margin:0;font-size:30px;line-height:1.25}h2{margin:34px 0 10px;font-size:18px}p{margin:4px 0}
small,.en{color:#5a6873;font-size:13px;font-weight:400}.trial{margin:18px 0 0;padding:9px 14px;background:#fff3dc;color:#70430a}
.key{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin:26px 0 14px}.key b{display:block;font-size:34px;line-height:1.25}
.key .gap b{color:#a85a08}.bar{display:grid;grid-template-columns:120px 1fr;gap:4px 14px;align-items:center}
.bar i{display:block;height:20px;background:#17406b}.bar i.back{background:#d98a1f}
table{width:100%;border-collapse:collapse}td{padding:10px 12px 10px 0;border-top:1px solid #dbe2e7;vertical-align:top}
td:first-child{width:158px;white-space:nowrap}q{quotes:none;display:block;margin-top:2px;white-space:pre-wrap;overflow-wrap:anywhere}
.warn{color:#8a4a06;font-weight:600}code{font:13px Consolas,Menlo,monospace;overflow-wrap:anywhere}
@media print{body{background:#fff}main{margin:0;padding:0;max-width:none}}
@media(max-width:640px){main{margin:0;padding:22px 18px}.key{grid-template-columns:1fr;gap:8px}}
"""


def warning(text):
    """The rules write these two sentences in Chinese. Give them an English twin."""
    match = re.fullmatch(r"(发货|退货)账面 (\S+) 克，模拟采集 (\S+) 克", text)
    if match:
        side = "Shipping" if match[1] == "发货" else "Return"
        return both((text, f"{side}: listed {match[2]} g, measured {match[3]} g"))
    if text == "退货登记与验货结果不同，请核对原片":
        return both((text, "The return entry and the inspection differ. Check the footage"))
    return escape(text)


def both(pair):
    zh, en = pair
    return f'{escape(zh)} <span class="en">{escape(en)}</span>'


def grams(value):
    return f"{value:,} g" if isinstance(value, int) else "—"


def post(names, code):
    """A station by its name. The code next to it is the one in the signed record."""
    return f"<b>{escape(names[code])}</b> <code>{escape(code)}</code>" if names.get(code) else escape(code)


def build(ticket, label, order, case, history, files, names=None, *, amount=""):
    names = names or {}
    sealed = {bool(e["cid"]): e["body"] for e in history if e["action"] == "seal"}
    sent = sealed.get(False, {}).get("net_g")
    back = sealed.get(True, {}).get("net_g")
    refund = case["kind"] in ("REFUND", "REFUND_ONLY")
    gap = sent - back if isinstance(sent, int) and isinstance(back, int) else None
    if refund:
        third = ("仅退款", "Refund only", "—")
    elif gap is None:
        third = ("相差", "Difference", "—")
    elif gap > 0:
        third = ("退回少了", "Lighter by", grams(gap))
    elif gap < 0:
        third = ("退回多了", "Heavier by", grams(-gap))
    else:
        third = ("相差", "Difference", "0 g")
    top = max(sent or 0, back or 0, 1)
    bars = "".join(
        f'<span>{both(name)}</span><i class="{style}" style="width:{max(1, round(value / top * 100))}%"></i>'
        for name, style, value in ((("发出", "Sent"), "", sent), (("退回", "Returned"), "back", back))
        if isinstance(value, int)
    )
    rows = []
    for e in history:
        body = e["body"]
        lines = [f"<b>{both(STEPS.get(e['action'], (e['action'], e['action'])))}</b>"]
        if body.get("decision") in DECISIONS:
            lines.append(f"<b>{both(DECISIONS[body['decision']])}</b>")
        if e["action"] == "seal":
            lines.append(f"{post(names, body['station'])} · <b>{grams(body['net_g'])}</b>")
            lines.append(f"<small>回执 Receipt</small> <code>{escape(str(body['receipt']))}</code>")
        if body.get("note"):
            lines.append(f"<q>{escape(body['note'])}</q>")
        lines.extend(f'<span class="warn">{warning(w)}</span>' for w in body.get("warnings") or ())
        rows.append(
            f"<tr><td>{escape(e['at'])}<br><small>{escape(e['actor'])}</small></td>"
            f"<td>{'<br>'.join(lines)}</td></tr>"
        )
    total = sum(map(len, files.values()))
    place = escape(site_names.place(names))
    where = f"<p><b>{place}</b></p>\n" if place else ""
    booked = f" · <b>{grams(order.get('net'))}</b>" if isinstance(order.get("net"), int) else ""
    if not refund and case.get("net") is not None:
        booked += f' · {both(("账面退回净重", "Listed return weight"))} <b>{grams(case["net"])}</b>'
    if amount:
        booked += f' · {both(("申请金额", "Claim amount"))} <b>{escape(amount)}</b>'
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{escape(ticket)} · {escape(label)}</title><style>{STYLE}</style></head><body><main>
<small>发货留证 · 证据核对单 / ShipPilot · Evidence sheet</small>
{where}<h1>{escape(ticket)} <span class="en">{escape(label)}</span></h1>
<p>{both(("下单时间", "Ordered"))} {escape(str(order["ordered"]))}　{both(("账面重量", "Listed weight"))}{booked or " —"}</p>
<p class="trial"><b>这是模拟演练的记录。</b>没有提交给平台，不能当作签收或退款凭据。<br>
<b>This is a rehearsal record.</b> It was not sent to any platform and proves no delivery or refund.</p>
<div class="key"><div>{both(("发出", "Sent"))}<b>{grams(sent)}</b></div>
<div>{both(("退回", "Returned"))}<b>{grams(back) if not refund else "—"}</b></div>
<div class="gap">{both(third[:2])}<b>{third[2]}</b></div></div>
<div class="bar">{bars}</div>
<h2>{both(("经过", "What happened"))}</h2><table>{"".join(rows)}</table>
<h2>{both(("怎样核验", "How to verify"))}</h2>
<p><b>{len(files)}</b> 个原件，共 <b>{total / 1048576:.1f} MB</b>，逐个列在 <code>manifest.json</code>，签名在 <code>proof.json</code>。
<b>向工位单独索取公钥指纹</b>，再用核验工具检查整个压缩包。</p>
<p><b>{len(files)}</b> originals, <b>{total / 1048576:.1f} MB</b>, are listed in <code>manifest.json</code> and signed in
<code>proof.json</code>. <b>Ask the station for its key fingerprint separately</b>, then check the whole archive.</p>
</main></body></html>
"""
