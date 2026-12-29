"""What waits at each stop of the line map, one desk at a time. Read only."""

import json
from datetime import timedelta

import psycopg
from fastapi import Request
from fastapi.responses import JSONResponse

from core import binding, cases
from core.common import now, utc
from edge.runtime import transaction
from pilot import gate, handoff, trade_schema, watch

HEADERS = {"Cache-Control": "private, no-store"}
SHOWN = 6
SOON = timedelta(hours=2)
CASE = """select r.return_id ref, r.order_id, r.status note, r.deadline_at due,
  (select max(a.created_at) from case_action a
   where a.tenant_id=r.tenant_id and a.return_id=r.return_id) since
  from return_case r where r.shop_id='SHOP-A' and """
ARRIVED = """exists(select from binding b join evidence e using(tenant_id,evidence_id)
  where b.tenant_id=r.tenant_id and b.return_id=r.return_id and b.ended_at is null and e.station_id='RC-02'"""
UNCHECKED = (
    ARRIVED
    + """ and not exists(select from inspection i where i.tenant_id=r.tenant_id
  and i.return_id=r.return_id and i.evidence_id=e.evidence_id))"""
)
# A box stands at one stop at a time, so each query leaves out what already waits further along.
STOPS = {
    "shipping-capture": """select p.package_id ref, o.order_id, 'TO_PACK' note, null::timestamptz due,
        o.event_at since from parcel p join sale_order o using(tenant_id,order_id)
        where o.shop_id='SHOP-A' and p.active and p.package_id<>all(%(packed)s) and not exists(
          select from binding b where b.tenant_id=p.tenant_id and b.package_id=p.package_id
          and b.ended_at is null and b.return_id is null)""",
    "returns-capture": CASE + f"r.status='WAIT_RETURN' and r.kind='RETURN_REFUND' and not {ARRIVED})",
    "returns-inspect": CASE.replace("r.status note", "'UNINSPECTED' note")
    + f"r.kind='RETURN_REFUND' and r.status in ('WAIT_RETURN','IN_REVIEW','NEED_INFO') and {UNCHECKED}",
    "risk-triage": CASE + f"r.status in ('OPEN','IN_REVIEW') and not {UNCHECKED}",
    "service-docket": CASE + "r.status='NEED_INFO'",
    "service-appeal": CASE + "r.status='DECIDED'",
}
# The practice orders have their own book, so each desk counts the step it takes there.
ORDERS = {
    "shipping": "select count(*) from trade_order where state='WAIT'",
    "returns": "select count(*) from trade_case where state='OPEN' and kind='RETURN'",
}
UNREVIEWED = "select count(*) from trade_case where state<>'REVIEWED'"
# Who may read the single rows of a desk. The totals alone follow the desk itself.
READERS = {
    "shipping": {"shipping"},
    "returns": {"returns"},
    "service": {"service", "risk", "approve"},
    "risk": {"service", "risk", "approve"},
    "manage": {"manage"},
}


def row(stop, ref, note, order=None, since=None, due=None, late=False):
    return dict(stop=stop, ref=ref, order=order, note=note, since=since, due=due, late=late)


def tally(rows):
    return dict(count=len(rows), late=sum(r["late"] for r in rows))


def waiting(c, stop, values):
    """Count everything at the stop, but read only the rows the board may show."""
    found = c.execute(
        f"""select *, count(*) over() total, count(*) filter(where urgent) over() late from (
        select q.*, note<>'TO_PACK' and (due is null or due<%(soon)s) urgent from ({STOPS[stop]}) q) w
        order by urgent desc, due nulls last, since nulls last, ref limit {SHOWN}""",
        values,
    ).fetchall()
    items = [
        row(
            stop,
            r["ref"],
            r["note"],
            r["order_id"],
            utc(r["since"]) if r["since"] else None,
            utc(r["due"]) if r["due"] else None,
            r["urgent"],
        )
        for r in found
    ]
    return dict(count=found[0]["total"], late=found[0]["late"]) if found else tally([]), items


def claims(c, x):
    rights = cases.shops(c, x)
    return [
        row("risk-binding", str(t["evidence_id"]), "CLAIM", since=utc(t["created_at"]))
        for t in c.execute(
            """select t.*,e.mapping_version,e.version as ev from binding_task t
            join evidence e using(tenant_id,evidence_id) where t.status='PENDING' order by t.created_at"""
        ).fetchall()
        if binding.visible(c, x, t, rights)
    ]


def practice(env, desk):
    repo = getattr(env, "repo", None)
    if not repo or getattr(repo, "node_station", None):
        return None
    with psycopg.connect(env.owner) as c:
        c.execute("set transaction read only")
        c.execute("set local search_path=ship_trade,pg_catalog")
        if not trade_schema.exists(c):
            return None
        return c.execute(ORDERS.get(desk, UNREVIEWED)).fetchone()[0]


def sealed(edge, stop, station, actor):
    """Records that are sealed here but still lack a receipt, and the parcels they already cover."""
    rows, packed = [], []
    for r in edge.execute(
        """select s.evidence_id, s.state, m.sealed_utc, m.binding_json, t.state transfer, t.frozen, d.data
        from local_session s left join sealed_manifest m using(tenant,evidence_id)
        left join transfer t using(tenant,evidence_id) left join session_meta d using(tenant,session_id)
        where s.tenant='DEMO' and s.station=? and s.state in ('SEALED','QUARANTINED')
        and coalesce(t.state,'')<>'VERIFIED' order by m.sealed_utc""",
        (station,),
    ):
        owner, data = json.loads(r["binding_json"] or "{}"), json.loads(r["data"] or "{}")
        if owner.get("package_id"):
            packed.append(owner["package_id"])
        if actor and data.get("actor") != actor:
            continue
        held = "QUARANTINED" in (r["state"], r["transfer"]) or bool(r["frozen"])
        name = owner.get("order_id") or data.get("scan", {}).get("local_ticket_id")
        rows.append(
            row(stop, r["evidence_id"], "HELD" if held else "UPLOAD", name, r["sealed_utc"], late=held)
        )
    return rows, packed


def alarms(env, edge, c):
    """Open alarms, shift handovers, device faults and corrections that a supervisor has to settle."""
    stop, rows, trouble = "manage-control", [], []
    for station in gate.OWNERS:
        state = watch.load(edge, station)[0]
        if state["incident"]:
            rows.append(row(stop, station, "INCIDENT", late=True))
        elif state["handover"]:
            rows.append(row(stop, station, "HANDOVER"))
        if env.supervisor.problems(station) or env.supervisor.checks[station]["issues"]:
            trouble.append(row("manage-stations", station, "DEVICE", late=True))
    for r in c.execute(
        """select j.return_id, r.order_id, k.due_at from correction k join delivery d using(tenant_id,delivery_id)
        join export_job j using(tenant_id,export_id) join return_case r using(tenant_id,return_id)
        where k.notified_at is null and r.shop_id='SHOP-A' order by k.due_at"""
    ):
        soon = r["due_at"] < now() + SOON
        rows.append(row(stop, r["return_id"], "NOTICE", r["order_id"], due=utc(r["due_at"]), late=soon))
    return rows, trouble


def read(env, c, x, desk, person):
    """A supervisor sees how much waits everywhere. Everyone else sees only their own desk."""
    lead = desk == "manage"
    actor, rights = (person["username"], set(person["permissions"])) if person else (None, None)
    counts, board = {}, []

    def put(stop, total, items, open_to=None):
        counts[stop] = total
        if rights is None or rights & (open_to or READERS[stop.split("-")[0]]):
            board.extend(items[:SHOWN])

    with transaction(env.edge) as edge:
        packed = []
        for name, (_, _, station) in handoff.ACTORS.items():
            if station and (lead or name == desk):
                stop = name + "-archive"
                rows, covered = sealed(edge, stop, station, None if lead else actor)
                packed += covered
                # A station may hold parcels of no shop yet, so a supervisor gets the number only.
                put(stop, tally(rows), [] if lead else rows)
        if lead:
            rows, trouble = alarms(env, edge, c)
            put("manage-control", tally(rows), rows)
            put("manage-stations", tally(trouble), trouble)
    values = dict(soon=now() + SOON, packed=packed)
    for stop in STOPS:
        if lead or stop.startswith(desk + "-"):
            put(stop, *waiting(c, stop, values))
    if lead or (desk == "risk" and (rights is None or "approve" in rights)):
        rows = claims(c, x)
        put("risk-binding", tally(rows), rows, {"approve"})
    orders = practice(env, desk)
    if orders is not None:
        counts[desk + "-orders"] = dict(count=orders, late=0)
    return dict(desk=desk, at=utc(now()), stops=counts, board=board, simulated=True)


def install(env):
    @env.app.get("/workbench/line")
    def line(request: Request, desk: str):
        with handoff.access(env, request, desk) as (c, x, _):
            person = request.state.principal if hasattr(env, "accounts") else None
            return JSONResponse(read(env, c, x, desk, person), headers=HEADERS)
