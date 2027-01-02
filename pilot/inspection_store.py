"""Additive, lazy schema for customer inspections. No originals, thumbnails or provider free text."""

import hashlib

from psycopg.types.json import Jsonb

from core.common import digest, now, require, utc
from pilot.trade_schema import layout

TABLES = ("inspection_policy", "inspection_job", "inspection_event")
DDL = """
create schema ship_inspection;
revoke all on schema ship_inspection from public;
create table ship_inspection.inspection_policy(
 seq integer primary key, entry jsonb not null, checksum text not null
);
create table ship_inspection.inspection_job(
 id uuid primary key, ref text not null, claim text not null, version integer not null,
 ticket text not null unique, scope text not null, payload jsonb not null, checksum text not null,
 stamp timestamptz not null default clock_timestamp()
);
create index inspection_case on ship_inspection.inspection_job(ref,claim,stamp desc);
create table ship_inspection.inspection_event(
 job uuid not null references ship_inspection.inspection_job(id), seq integer not null,
 state text not null, entry jsonb not null, checksum text not null, primary key(job,seq)
);
create index inspection_stage on ship_inspection.inspection_event(state,job);
"""
SCRIPT = hashlib.sha256(DDL.replace("\r\n", "\n").encode()).hexdigest()
NEXT = {
    None: {"QUEUED"},
    "QUEUED": {"SENDING", "CANCELLED", "FAILED", "INTERRUPTED"},
    "SENDING": {"DONE", "FAILED", "INTERRUPTED", "WITHHELD"},
    "DONE": {"REVIEWED"},
}
ACTIVE = {"SENDING", "QUEUED"}


def exists(c):
    return c.execute("select to_regnamespace('ship_inspection') is not null").fetchone()[0]


def create(c, *, blank=False):
    c.execute(DDL)


def check(test):
    if not test:
        raise RuntimeError("INSPECTION_INTEGRITY")


def policy(c):
    if not exists(c):
        return dict(seq=0, enabled=False, daily=1)
    record = c.execute("""select seq,entry,checksum from ship_inspection.inspection_policy
                        order by seq desc limit 1""").fetchone()
    check(
        record
        and record[0] == record[1]["seq"]
        and record[1]["script"] == SCRIPT
        and digest(record[1]) == record[2]
    )
    return record[1]


def configure(c, user, command, cfg, enabled, daily, binding):
    previous = policy(c)
    if not previous["seq"]:
        create(c)
    entry = dict(
        seq=previous["seq"] + 1,
        actor=user,
        command=command,
        scope=cfg[0],
        enabled=enabled,
        daily=daily,
        at=utc(now()),
        script=SCRIPT,
        layout=layout(c, "ship_inspection"),
        binding=binding,
        previous=digest(previous) if previous["seq"] else "",
    )
    c.execute(
        "insert into ship_inspection.inspection_policy values(%s,%s,%s)",
        (entry["seq"], Jsonb(entry), digest(entry)),
    )
    return dict(policy=entry["seq"], enabled=enabled)


def record(c, job, state, actor="system", **data):
    old = c.execute(
        """select seq,state,checksum from ship_inspection.inspection_event
                     where job=%s order by seq desc limit 1""",
        (job,),
    ).fetchone()
    if not old:
        old = (
            0,
            None,
            c.execute("select checksum from ship_inspection.inspection_job where id=%s", (job,)).fetchone()[
                0
            ],
        )
    require(state in NEXT.get(old[1], ()), 409, "INSPECT_CHANGED")
    entry = dict(seq=old[0] + 1, previous=old[2], job=job, state=state, actor=actor, at=utc(now()), **data)
    c.execute(
        "insert into ship_inspection.inspection_event values(%s,%s,%s,%s,%s)",
        (job, entry["seq"], state, Jsonb(entry), digest(entry)),
    )


def history(c, job):
    return [
        r[0]
        for r in c.execute(
            """select entry from ship_inspection.inspection_event
                                      where job=%s order by seq""",
            (job,),
        )
    ]


def load(c, job):
    row = c.execute(
        "select payload,checksum from ship_inspection.inspection_job where id=%s for update", (job,)
    ).fetchone()
    require(row, 404, "BIZ_MISSING")
    check(row[0]["job"] == job and digest(row[0]) == row[1])
    return row[0], history(c, job)


def active(c):
    return c.execute("""select j.id::text,e.state from ship_inspection.inspection_event e
        join ship_inspection.inspection_job j on j.id=e.job where e.state in ('QUEUED','SENDING')
        and not exists (select 1 from ship_inspection.inspection_event n where n.job=e.job and n.seq>e.seq)
        order by j.stamp limit 20""").fetchall()


def insert(c, body):
    t = body["permit"]
    require(
        not c.execute(
            "select 1 from ship_inspection.inspection_job where ticket=%s", (t["nonce"],)
        ).fetchone(),
        409,
        "INSPECT_USED",
    )
    c.execute(
        "insert into ship_inspection.inspection_job(id,ref,claim,version,ticket,scope,payload,checksum) "
        "values(%s,%s,%s,%s,%s,%s,%s,%s)",
        (
            body["job"],
            t["ref"],
            t["claim"],
            t["revision"],
            t["nonce"],
            body["basis"],
            Jsonb(body),
            digest(body),
        ),
    )
    record(c, body["job"], "QUEUED", body["actor"])


def reconcile(c):
    current = policy(c)
    check(current["layout"] == layout(c, "ship_inspection"))
    previous = ""
    for i, (n, b, h) in enumerate(
        c.execute("select * from ship_inspection.inspection_policy order by seq"), 1
    ):
        check(n == i == b["seq"] and b["previous"] == previous and h == digest(b) and b["script"] == SCRIPT)
        previous = h
    check(
        not c.execute("""select 1 from ship_inspection.inspection_job j
      left join ship_business.biz_command r on r.command=j.id
      left join ship_business.biz_order o on o.ref=j.ref
      where r.command is null or r.action!='inspect-send' or r.actor!=j.payload->>'actor'
      or o.ref is null or o.revision<j.version limit 1""").fetchone()
    )
    # One streaming join, including jobs with no events. Memory is bounded by the fetch window.
    with c.cursor(name="check_inspections") as cur:
        cur.itersize = 128
        last = None
        for job, ref, claim, version, ticket, scope, b, h, n, state, entry, checksum in cur.execute(
            """select j.id::text,j.ref,j.claim,j.version,j.ticket,j.scope,j.payload,j.checksum,
                      e.seq,e.state,e.entry,e.checksum
               from ship_inspection.inspection_job j
               left join ship_inspection.inspection_event e on e.job=j.id
               order by j.id,e.seq"""
        ):
            if last != job:
                t = b["permit"]
                check(
                    h == digest(b)
                    and b["actor"] == t["actor"]
                    and b["privacy"] is True
                    and (job, ref, claim, version, ticket, scope)
                    == (b["job"], t["ref"], t["claim"], t["revision"], t["nonce"], b["basis"])
                )
                last, prior, previous, expected = job, None, h, 1
            check(
                n == expected == entry["seq"]
                and entry["job"] == job
                and state == entry["state"]
                and state in NEXT.get(prior, ())
                and entry["previous"] == previous
                and checksum == digest(entry)
            )
            if state == "REVIEWED":
                check(entry["actor"] != b["actor"])
            prior, previous, expected = state, checksum, expected + 1
