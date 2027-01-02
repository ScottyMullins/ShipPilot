"""Customer records and media have their own schema. An absent schema is a closed site."""
import hashlib

from core.common import digest
from pilot import business_media, business_proof
from pilot.trade_schema import layout

TABLES = ("biz_config","biz_order","biz_upload","biz_part","biz_command","biz_event")
DDL = """
create schema ship_business;
revoke all on schema ship_business from public;
create table ship_business.biz_config(
 version integer primary key check(version=1), script text not null, layout text not null,
 revision integer not null, enabled boolean not null, members jsonb not null
);
create table ship_business.biz_order(
 ref text primary key, revision integer not null check(revision>0), state text not null,
 document jsonb not null, changed timestamptz not null default clock_timestamp(), batch uuid not null
);
create index biz_timeline on ship_business.biz_order(changed desc,ref);
create index biz_batch on ship_business.biz_order(batch);
create table ship_business.biz_upload(
 id text primary key, actor text not null, ref text not null references ship_business.biz_order(ref),
 claim text not null, revision integer not null, kind text not null, bytes integer not null,
 sha text not null, sealed boolean not null default false, touched timestamptz not null default clock_timestamp(),
 unique(actor,ref,claim,revision,kind,sha)
);
create index biz_upload_age on ship_business.biz_upload(touched) where not sealed;
create table ship_business.biz_part(
 upload text not null references ship_business.biz_upload(id) on delete cascade, part integer not null,
 body bytea not null, primary key(upload,part),check(part>=0 and length(body) between 1 and 524288)
);
create table ship_business.biz_command(
 command uuid primary key, actor text not null, action text not null, fingerprint text not null,
 result jsonb not null, stamp timestamptz not null default clock_timestamp()
);
create table ship_business.biz_event(
 ref text not null, revision integer not null, command uuid not null,
 entry jsonb not null, checksum text not null, primary key(ref,revision)
);
"""
SCRIPT = hashlib.sha256(DDL.replace("\r\n","\n").encode()).hexdigest()


def exists(c):
    return c.execute("select to_regnamespace('ship_business') is not null").fetchone()[0]


def create(c, *, blank=False):
    c.execute(DDL)
    if not blank:
        c.execute("insert into ship_business.biz_config values(1,%s,%s,0,false,'{}')",
                  (SCRIPT,layout(c,"ship_business")))


def config(c):
    row = c.execute("select script,revision,enabled,members from ship_business.biz_config where version=1").fetchone()
    if not row or row[0] != SCRIPT:
        raise RuntimeError("BUSINESS_VERSION")
    return row[1:]


def reconcile(c):
    cfg = c.execute("select layout from ship_business.biz_config where version=1").fetchone()
    revision, enabled, members = config(c)
    if cfg != (layout(c,"ship_business"),):
        raise RuntimeError("BUSINESS_LAYOUT")
    if c.execute("""select 1 from ship_business.biz_event e left join ship_business.biz_command c
            on c.command=e.command where c.command is null limit 1""").fetchone():
        raise RuntimeError("BUSINESS_COMMAND")
    expected = {"":(revision,digest(dict(enabled=enabled,members=members)))}
    files = {}
    for ref, rev, status, doc in c.execute("select ref,revision,state,document from ship_business.biz_order"):
        if ref != doc["order_no"] or rev != doc["revision"] or status != doc["state"]:
            raise RuntimeError("BUSINESS_ORDER")
        expected[ref] = (rev,digest(doc))
        for cid, leg in [("",doc["ship"])]+[(k,claim["intake"]) for k,claim in doc["claims"].items()]:
            for f in leg["media"]:
                if f["id"] in files or f["order_no"]!=ref or f["claim_no"]!=cid:
                    raise RuntimeError("BUSINESS_FILE_LINK")
                files[f["id"]] = (f["order_no"],f["claim_no"],f["bytes"],f["sha256"])
        for excluded in doc.get("excluded",[]):
            f=excluded["file"]
            if f["id"] in files or f["order_no"]!=ref:
                raise RuntimeError("BUSINESS_EXCLUDED")
            files[f["id"]]=(ref,f["claim_no"],f["bytes"],f["sha256"])
        for cid,case in [("", doc.get("shipment_review",{})),*doc["claims"].items()]:
            if case.get("proof"):
                proof = case["proof"]
                if (proof["manifest"]["order_no"],proof["manifest"]["claim_no"])!=(ref,cid):
                    raise RuntimeError("BUSINESS_MANIFEST")
                business_proof.authenticate(proof,proof["fingerprint"])
    previous = {}
    for ref, rev, entry, checksum in c.execute(
            "select ref,revision,entry,checksum from ship_business.biz_event order by ref,revision"):
        number, prior = previous.get(ref,(0,""))
        if (number+1 != rev or entry["previous"] != prior or digest(entry)!=checksum or
                ref not in expected or rev>expected[ref][0] or
                (rev==expected[ref][0] and entry["after"] != expected[ref][1])):
            raise RuntimeError("BUSINESS_AUDIT")
        previous[ref]=(rev,checksum)
    if any(previous.get(k,(0,""))[0]!=v[0] for k,v in expected.items()):
        raise RuntimeError("BUSINESS_GAP")
    for uid, ref, claim, size, checksum in c.execute(
            "select id,ref,claim,bytes,sha from ship_business.biz_upload where sealed"):
        if files.pop(uid,None)!=(ref,claim,size,checksum):
            raise RuntimeError("BUSINESS_FILE")
        from pilot.vault import expired
        if expired(c,uid):
            continue
        with business_media.original(c,uid,size,checksum):
            pass
    if files:
        raise RuntimeError("BUSINESS_MISSING_ORIGINAL")
