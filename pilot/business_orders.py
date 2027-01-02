"""Operations on a single business order. No reads or writes to practice order tables."""

from uuid import uuid4

from psycopg.types.json import Jsonb

from core.common import digest, now, utc, require
from pilot import business_import as sheet, business_media as media, business_proof as proof


def allowed(test):
    require(test,403,"BIZ_DENIED")


def valid(test):
    require(test,422,"BIZ_FIELDS")


def state(test):
    require(test,409,"BIZ_STATE")


def fields(obj, names):
    valid(type(obj) is dict and set(obj)==set(names.split()))


def actor(name):
    return {"by":name,"at":utc(now())}


def event(c, name, op, cmd, ref, rev, obj, claim="", why=""):
    prior = c.execute("select checksum from ship_business.biz_event where ref=%s and revision=%s",
                      (ref,rev-1)).fetchone()
    state((rev==1) == (not prior))
    body = dict(**actor(name), action=op, command=cmd, ref=ref, claim=claim, revision=rev,
                previous=prior[0] if prior else "", after=digest(obj), reason=why)
    c.execute("insert into ship_business.biz_event values(%s,%s,%s,%s,%s)",
              (ref,rev,cmd,Jsonb(body),digest(body)))


def history(c, ref):
    return [row[0] for row in c.execute("select entry from ship_business.biz_event where ref=%s order by revision",(ref,))]


def get(c, ref, rev=None):
    row=c.execute("select revision,document from ship_business.biz_order where ref=%s",
                  (sheet.identifier(ref),)).fetchone()
    require(row,404,"BIZ_MISSING")
    if rev is not None:
        require(type(rev) is int and rev==row[0],409,"BIZ_STALE")
    return row[1]


def listing(c, q, page, *, exact=False):
    page=sheet.integer(page,1,1000000)
    term=sheet.text(q,80,True)
    where = """where %s='' or strpos(lower(ref),lower(%s))>0
        or strpos(lower(document#>>'{details,tracking_no}'),lower(%s))>0
        or (document->'claims') ? %s"""
    args=(term,term,term,term)
    if exact:
        where="where ref=%s"
        args=(sheet.identifier(term),)
    from pilot import vault
    if not term and vault.exists(c):
        total=c.execute("select orders from ship_media_store.vault_store").fetchone()[0]
    else:
        total=c.execute("select count(*) from ship_business.biz_order "+where,args).fetchone()[0]
    rows=c.execute("""select ref,revision,state,document#>>'{details,tracking_no}',changed
        from ship_business.biz_order """+where+" order by changed desc,ref limit 30 offset %s",
        (*args,(page-1)*30))
    return dict(page=page,total=total,items=[
        dict(ref=r,revision=v,state=s,tracking_no=t,at=utc(touched)) for r,v,s,t,touched in rows])


def conflict(c, orders):
    refs=[o["order_no"] for o in orders]
    return {r[0] for r in c.execute("select ref from ship_business.biz_order where ref=any(%s::text[])",(refs,))}


def read_sheet(c, data):
    fields(data,"kind content")
    result=sheet.parse(data["kind"],sheet.decode64(data["content"],sheet.MAX_FILE))
    used=conflict(c,result["orders"])
    result["errors"].extend(dict(row=o["row"],field="duplicate_order") for o in result["orders"] if o["order_no"] in used)
    return result


def manual(data):
    fields(data," ".join(sheet.COLUMNS))
    valid(all(isinstance(v,str) for v in data.values()))
    line=sheet.normalize({k:v.strip() for k,v in data.items()})
    order={k:line.pop(k) for k in ("order_no","currency","tracking_no","carrier")}
    return dict(order,lines=[line],total=line["price_hundredths"]*line["quantity"],
                expected_g=sheet.integer(line["unit_g"]*line["quantity"],1,999999999))


def leg(cid):
    return dict(claim_no=cid,weight=None,media=[],sealed=None)


def new_orders(c, user, cmd, op, data):
    if op=="import":
        fields(data,"kind content sha256")
        parsed=read_sheet(c,dict(kind=data["kind"],content=data["content"]))
        require(not parsed["errors"] and parsed["sha256"]==data["sha256"],409,"BIZ_RECHECK")
        orders=parsed["orders"]
    else:
        orders=[manual(data)]
        require(not conflict(c,orders),409,"BIZ_DUPLICATE")
    for item in orders:
        ref=item.pop("order_no")
        origin=dict(**actor(user),method="manual" if op=="create" else data["kind"],batch=cmd)
        if op=="import":
            origin.update(row=item.pop("row"),file_sha256=parsed["sha256"])
        doc=dict(order_no=ref,revision=1,state="PACKING",details=item,source=origin,ship=leg(""),claims={})
        c.execute("insert into ship_business.biz_order(ref,revision,state,document,batch) values(%s,1,'PACKING',%s,%s)",
                  (ref,Jsonb(doc),cmd))
        event(c,user,op,cmd,ref,1,doc)
    # Undo and cancellation retain the original row. Only creation changes cardinality.
    from pilot import vault
    if vault.exists(c):
        c.execute("update ship_media_store.vault_store set orders=orders+%s",(len(orders),))
    return dict(batch=cmd,count=len(orders),ref=ref if len(orders)==1 else "")


def store(c, ref, doc):
    c.execute("""update ship_business.biz_order set revision=%s,state=%s,document=%s,
                 changed=clock_timestamp() where ref=%s""",(doc["revision"],doc["state"],Jsonb(doc),ref))


def undo(c, user, cmd, data):
    fields(data,"batch reason")
    batch=uuid_text(data["batch"])
    why=sheet.text(data["reason"],250)
    rows=c.execute("select ref,document from ship_business.biz_order where batch=%s",(batch,)).fetchall()
    state(rows and all(d["revision"]==1 and d["source"]["method"] in ("csv","xlsx") for _,d in rows))
    state(not c.execute("select 1 from ship_business.biz_upload u join ship_business.biz_order o using(ref) where o.batch=%s and (u.sealed or u.touched>=now()-interval '24 hours')",(batch,)).fetchone())
    for ref,doc in rows:
        doc.update(revision=2,state="CANCELLED")
        store(c,ref,doc)
        event(c,user,"undo",cmd,ref,2,doc,why=why)
    return dict(count=len(rows))


def uuid_text(value):
    import re
    valid(type(value) is str and re.fullmatch("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}",value))
    return value


def writable(doc,cid,rights):
    allowed("manage" in rights or ("returns" if cid else "shipping") in rights)
    if cid:
        valid(sheet.identifier(cid)==cid)
        claim=doc["claims"].get(cid)
        state(claim and claim["state"]=="RECEIVING")
        return claim["intake"]
    state(doc["state"]=="PACKING")
    return doc["ship"]


def weigh(data,user):
    fields(data,"gross_g tare_g other_g")
    gross,tare,other=(sheet.integer(data[k],0,999999999) for k in ("gross_g","tare_g","other_g"))
    require(gross>tare+other,422,"BIZ_WEIGHT")
    return dict(gross_g=gross,tare_g=tare,other_g=other,net_g=gross-tare-other,method="manual",**actor(user))


def mutate(c,env,user,rights,cmd,op,b):
    fields(b,"ref claim revision value")
    ref,cid,v=b["ref"],b["claim"],b["value"]
    valid(isinstance(cid,str) and type(b["revision"]) is int)
    valid(sheet.identifier(ref)==ref)
    doc=get(c,ref,b["revision"])
    from pilot import vault
    policy=vault.policy(c,ref)
    if policy:
        require(not policy["closed"],410,"VAULT_EXPIRED")
        if policy["request"]:
            c.execute("update ship_media_store.vault_case set request=null,version=version+1 where ref=%s",(ref,))
    doc["revision"]+=1
    why=""
    claim=doc["claims"].get(cid) if cid else doc.get("shipment_review")
    manager="manage" in rights
    if op in ("edit","cancel"):
        allowed(manager or "service" in rights)
        state(not cid and doc["state"]=="PACKING" and not doc["ship"]["media"] and not doc["ship"]["weight"])
        if op=="edit":
            item=manual(v)
            state(item.pop("order_no")==ref and len(doc["details"]["lines"])==1)
            doc["details"]=item
        else:
            why=sheet.text(v,250)
            doc["state"]="CANCELLED"
    elif op in ("weight","attach","seal","exclude"):
        current=writable(doc,cid,rights)
        if op=="weight":
            if current["weight"]:
                current.setdefault("previous_weights",[]).append(current["weight"])
                state(len(current["previous_weights"])<=100)
            current["weight"]=weigh(v,user)
        elif op=="exclude":
            allowed(manager)
            fields(v,"id reason")
            why=sheet.text(v["reason"],250)
            item=next((f for f in current["media"] if f["id"]==v["id"]),None)
            require(item,404,"BIZ_MISSING")
            current["media"].remove(item)
            doc.setdefault("excluded",[]).append(dict(file=item,reason=why,**actor(user)))
            state(len(doc["excluded"])<=64)
        elif op=="attach":
            state(len(current["media"])<32)
            current["media"].append(finish(c,user,ref,cid,b["revision"],v))
        else:
            valid(v is None)
            require(current["weight"] and current["media"],409,"BIZ_INCOMPLETE")
            current["sealed"]=actor(user)
            if cid:
                claim["state"]="REVIEW"
            else:
                doc["state"]="SHIPPED"
                doc["shipment_review"]=dict(state="REVIEW",claim_no="")
    elif op=="claim":
        allowed(manager or "service" in rights)
        cid=sheet.identifier(cid)
        state(doc["state"]=="SHIPPED" and cid not in doc["claims"] and len(doc["claims"])<100)
        doc["claims"][cid]=dict(claim_no=cid,intake=leg(cid),state="RECEIVING",reason=sheet.text(v,250),opened=actor(user))
    else:
        state(claim and doc["state"]=="SHIPPED")
        status=claim["state"]
        action=dict(**actor(user),note=sheet.text(v,500))
        if op=="review":
            allowed("risk" in rights or manager)
            state(status=="REVIEW")
            claim.update(review=action,state="REVIEWED")
        elif op=="request":
            allowed("service" in rights or manager)
            state(status=="REVIEWED")
            claim.update(request=action,state="REQUESTED")
        elif op=="approve":
            allowed(manager and "approve" in rights)
            state(status=="REQUESTED")
            allowed(claim["request"]["by"]!=user)
            claim.update(proof=proof.seal(c,env,doc,claim,action),state="APPROVED")
        elif op=="return":
            allowed(manager and "approve" in rights)
            state(status in ("REVIEWED","REQUESTED"))
            claim.update(state="REVIEW",returned=action)
            claim.pop("request",None)
        elif op=="withdraw":
            allowed(manager and "approve" in rights)
            state(status=="APPROVED")
            claim.update(state="REVIEW",withdrawn=action)
            claim.pop("request",None)
        else:
            valid(False)
        why=action["note"]
    store(c,ref,doc)
    event(c,user,op,cmd,ref,doc["revision"],doc,cid,why)
    return dict(ref=ref,claim=cid,revision=doc["revision"])


def begin(c, user, rights, b):
    import re
    fields(b,"ref claim revision kind bytes sha256")
    ref,cid,rev,kind,size,sha=(b[k] for k in ("ref","claim","revision","kind","bytes","sha256"))
    valid(isinstance(cid,str) and type(rev) is int and type(kind) is str and kind in media.MIMES)
    valid(type(sha) is str and re.fullmatch("[0-9a-f]{64}",sha))
    from pilot.object_store import MAXIMUM, bound
    video_limit=MAXIMUM if bound(c) else media.LIMIT
    require(type(size) is int and 0<size<=(media.IMAGE_LIMIT if kind in ("jpg","png") else video_limit),413,"BIZ_SIZE")
    valid(sheet.identifier(ref)==ref)
    stage=writable(get(c,ref,rev),cid,rights)
    state(len(stage["media"])<32)
    require(not any(x["sha256"]==sha for x in stage["media"]),409,"BIZ_DUPLICATE")
    require(sum(x["bytes"] for x in stage["media"])+size<=proof.MAX_ARCHIVE//2,413,"BIZ_SIZE")
    c.execute("delete from ship_business.biz_upload where not sealed and touched<now()-interval '24 hours'")
    where=(user,ref,cid,rev,kind,sha)
    found=c.execute("""select id,bytes from ship_business.biz_upload where
        (actor,ref,claim,revision,kind,sha)=(%s,%s,%s,%s,%s,%s) and not sealed""",where).fetchone()
    if found:
        uid,length=found
        valid(length==size)
    else:
        qty,reserved=c.execute("select count(*),coalesce(sum(bytes),0) from ship_business.biz_upload where not sealed and actor=%s",(user,)).fetchone()
        from pilot.vault import reserve
        reserve(c,size)
        require(qty<16 and reserved+size<=proof.MAX_ARCHIVE,429,"BIZ_QUOTA")
        uid=uuid4().hex
        c.execute("insert into ship_business.biz_upload(id,actor,ref,claim,revision,kind,bytes,sha) values(%s,%s,%s,%s,%s,%s,%s,%s)",
                  (uid,*where[:5],size,sha))
    parts=[r[0] for r in c.execute("select part from ship_business.biz_part where upload=%s order by part",(uid,))]
    return dict(upload=uid,parts=parts,chunk=media.CHUNK)


def upload(c,uid,user):
    valid(isinstance(uid,str) and len(uid)==32)
    row=c.execute("""select ref,claim,revision,kind,bytes,sha from ship_business.biz_upload
            where id=%s and actor=%s and not sealed and touched>=now()-interval '24 hours'""",(uid,user)).fetchone()
    require(row,404,"BIZ_MISSING")
    return row


def put(c,user,rights,b):
    fields(b,"upload part content")
    uid,i=b["upload"],b["part"]
    ref,cid,rev,_,size,_=upload(c,uid,user)
    writable(get(c,ref,rev),cid,rights)
    valid(type(i) is int and 0<=i and i*media.CHUNK<size)
    raw=sheet.decode64(b["content"],media.CHUNK)
    valid(len(raw)==min(media.CHUNK,size-i*media.CHUNK))
    old=c.execute("select body from ship_business.biz_part where upload=%s and part=%s",(uid,i)).fetchone()
    if old:
        require(raw==bytes(old[0]),409,"BIZ_PART_CONFLICT")
    else:
        c.execute("insert into ship_business.biz_part values(%s,%s,%s)",(uid,i,raw))
    c.execute("update ship_business.biz_upload set touched=now() where id=%s",(uid,))
    return dict(part=i,replayed=bool(old))


def finish(c,user,ref,cid,rev,uid):
    o,q,v,kind,size,sha=upload(c,uid,user)
    require((ref,cid,rev)==(o,q,v),409,"BIZ_STALE")
    with media.original(c,uid,size,sha) as f:
        metadata=media.inspect(f,kind)
    c.execute("update ship_business.biz_upload set sealed=true where id=%s",(uid,))
    from pilot.vault import queue
    queue(c,uid,ref)
    return dict(id=uid,kind=kind,bytes=size,sha256=sha,origin="upload",order_no=ref,claim_no=cid,
                **metadata,**actor(user))
