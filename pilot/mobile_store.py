"""Optional versioned, append-only mobile annotations; included in the regular PG snapshot."""

import hashlib

from pilot.trade_schema import layout

TABLES = ("mobile_config", "mobile_event")
DDL = """
create schema ship_mobile;
revoke all on schema ship_mobile from public;
create table ship_mobile.mobile_config(
  version integer primary key check(version=1), script text not null, layout text not null
);
create table ship_mobile.mobile_event(
  command uuid primary key, scope text not null check(scope='DEMO/SHOP-A/WH1'),
  source text not null check(source in ('SIM','DESK')),
  oid text not null, cid text not null, revision integer not null check(revision>0),
  actor text not null, action text not null check(action in ('mark','note')),
  request_hash text not null, portion jsonb, note text not null check(length(note)<=500),
  stamp timestamptz not null default clock_timestamp(),
  unique(scope,source,oid,cid,revision)
);
"""
SCRIPT = hashlib.sha256(DDL.replace("\r\n", "\n").encode()).hexdigest()


def exists(c):
    return c.execute("select to_regnamespace('ship_mobile') is not null").fetchone()[0]


def create(c, *, blank=False):
    c.execute(DDL)
    if not blank:
        c.execute(
            "insert into ship_mobile.mobile_config values(1,%s,%s)",
            (SCRIPT, layout(c, "ship_mobile")),
        )


def reconcile(c):
    config = c.execute("select version,script,layout from ship_mobile.mobile_config").fetchall()
    if config != [(1, SCRIPT, layout(c, "ship_mobile"))]:
        raise RuntimeError("MOBILE_SCHEMA_DRIFT")
    if c.execute("""select 1 from ship_mobile.mobile_event group by scope,source,oid,cid
                   having count(*)<>max(revision) limit 1""").fetchone():
        raise RuntimeError("MOBILE_REVISION_GAP")
