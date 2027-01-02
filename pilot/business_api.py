"""Separate permission and request boundary for the business ledger."""

import tempfile

import psycopg
from cryptography.exceptions import InvalidSignature
from psycopg.types.json import Jsonb
from starlette.responses import StreamingResponse

from core.common import Problem, digest, require
from pilot import business_store as store, business_orders as orders, business_media as media
from pilot import business_proof as proof, switch_policy
from pilot.identity import reply
from pilot.identity_policy import members
from pilot.business_orders import allowed, valid, fields, state

STAFF = {"shipping","returns","risk","service","manage"}
ROUTE = "/business/v1/"


def policy(env, user, cfg):
    revision, enabled, grants = cfg
    rights = set(user["permissions"])
    manager = {"manage","approve"} <= rights
    name = user["username"]
    selected = grants.get(name)==user["revision"]
    # An unrelated practice supervisor cannot take over an activated site.
    owner = manager and (not grants or name in grants)
    profile = getattr(getattr(env, "repo", None), "enterprise", None)
    if profile:
        owner = manager and name == profile["custodian"]
    result = dict(enabled=enabled, authorized=enabled and selected, owner=owner, revision=revision)
    if owner:
        available = members(env,STAFF)
        result.update(members=sorted(grants), candidates=sorted(available))
    return result


def configure(c,env,user,cfg,cmd,b):
    fields(b,"enabled members revision")
    allowed(policy(env,user,cfg)["owner"])
    valid(type(b["enabled"]) is bool and type(b["revision"]) is int and type(b["members"]) is list)
    require(b["revision"]==cfg[0],409,"BIZ_STALE")
    names=b["members"]
    valid(all(type(v) is str for v in names) and len(names)==len(set(names)) and user["username"] in names)
    eligible=members(env,STAFF)
    allowed(set(names)<=set(eligible))
    values={r["username"]:r["revision"] for r in env.accounts.directory() if r["username"] in names}
    if not cfg[0]:
        store.create(c)
    ver=cfg[0]+1
    c.execute("update ship_business.biz_config set revision=%s,enabled=%s,members=%s",(ver,b["enabled"],Jsonb(values)))
    orders.event(c,user["username"],"configure",cmd,"",ver,dict(enabled=b["enabled"],members=values))
    return dict(revision=ver, enabled=b["enabled"])


def present(c, ref, rights):
    doc=orders.get(c,ref)
    from pilot import vault
    if info:=vault.policy(c,ref):
        from pilot.object_store import MAXIMUM
        doc["videoLimitMiB"]=MAXIMUM//1024**2
        if info["closed"]:
            doc["expired"]=True
        if rights & {"service","manage"}:
            from pilot.object_store import bound
            doc["storage"]=dict(info,retention_days=bound(c).cfg["days"])
    if "manage" not in rights:
        doc.pop("excluded",None)
    cases=list(doc["claims"].values())
    if "shipment_review" in doc:
        cases.append(doc["shipment_review"])
    for claim in cases:
        signed=claim.pop("proof",None)
        if signed and claim["state"]=="APPROVED" and not doc.get("expired"):
            claim["archive"]={k:signed[k] for k in ("fingerprint","sha256")}
    if not rights & {"risk","service","manage"}:
        for key in ("currency","total"):
            doc["details"].pop(key)
        for line in doc["details"]["lines"]:
            line.pop("price_hundredths")
        for case in cases:
            for name in ("review","request","returned","withdrawn","reason"):
                case.pop(name,None)
    if "manage" in rights or "audit" in rights:
        doc["history"]=orders.history(c,ref)
    return doc


def stream(file,name,mime,checksum):
    file.seek(0)
    def body():
        while chunk:=file.read(256*1024):
            yield chunk
    class Download(StreamingResponse):
        async def __call__(self,*args,**kwargs):
            try:
                await super().__call__(*args,**kwargs)
            finally:
                file.close()
    return Download(body(),media_type=mime,headers={
        "Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff",
        "Content-Disposition":'attachment; filename="'+name+'"',
        "X-Content-SHA256":checksum,
    })


def download(c, env, rights, q, archive):
    fields(q,"ref claim revision" if archive else "ref claim revision id")
    doc = orders.get(c,q["ref"],orders.sheet.integer(q["revision"],1,999999999))
    from pilot import vault
    require(not (vault.policy(c,q["ref"]) or {}).get("closed"),410,"VAULT_EXPIRED")
    case=doc["claims"].get(q["claim"]) if q["claim"] else doc.get("shipment_review")
    require(not q["claim"] or case,404,"BIZ_MISSING")
    target=tempfile.SpooledTemporaryFile(max_size=1024**2)
    try:
        if archive:
            allowed({"manage","approve"}<=rights)
            state(case and case["state"]=="APPROVED")
            pin=proof.fingerprint(env.anchor_sign.public_key().public_bytes_raw())
            record=case["proof"]["manifest"]
            if profile := getattr(getattr(env,"repo",None),"enterprise",None):
                from pilot.enterprise import scope
                require(record.get("site")==scope(profile) and record.get("purpose")=="CUSTOMER",409,"BIZ_DIGEST")
            require(record["order_no"]==doc["order_no"] and record["claim_no"]==q["claim"],409,"BIZ_DIGEST")
            try:
                checksum=proof.write_package(c,case["proof"],pin,target)
            except (InvalidSignature,ValueError,TypeError,KeyError) as exc:
                raise Problem(409,"BIZ_DIGEST") from exc
            return stream(target,"ShipPilot-"+checksum[:16]+".zip","application/zip",checksum)
        allowed("manage" in rights or "originals" in rights or ("returns" if q["claim"] else "shipping") in rights)
        leg=case["intake"] if q["claim"] else doc["ship"]
        item=next((f for f in leg["media"] if f["id"]==q["id"]),None)
        require(item,404,"BIZ_MISSING")
        with media.original(c,item["id"],item["bytes"],item["sha256"]) as f:
            import shutil
            shutil.copyfileobj(f,target,1024**2)
        return stream(target,item["id"]+"."+item["kind"],media.MIMES[item["kind"]],item["sha256"])
    except BaseException:
        target.close()
        raise


def receipt(c,user,cmd):
    return c.execute("select actor,fingerprint,result from ship_business.biz_command where command=%s",
                     (orders.uuid_text(cmd),)).fetchone()


def execute(c,env,user,rights,cfg,op,b,cmd):
    name=user["username"]
    if op.startswith("inspect-"):
        from pilot import inspection
        valid(op in inspection.COMMANDS)
        return inspection.command(c,env.repo,user,rights,cfg,op,b,cmd)
    if op=="retention":
        from pilot import vault
        return vault.manage(c,env,name,rights,cmd,data=b)
    if op=="configure":
        return configure(c,env,user,cfg,cmd,b)
    if op in ("create","import"):
        allowed(rights & {"manage","service"})
        return orders.new_orders(c,name,cmd,op,b)
    if op=="undo":
        allowed("manage" in rights)
        return orders.undo(c,name,cmd,b)
    return orders.mutate(c,env,name,rights,cmd,op,b)


def dispatch(c,repo,req,user,data):
    env=repo.env
    path=req.url.path
    rights=set(user["permissions"])
    name=user["username"]
    allowed(rights & STAFF and not getattr(repo,"node_station",None))
    profile = getattr(repo, "enterprise", None)
    if profile:
        from pilot import enterprise
        allowed(all(user.get(k) == v for k, v in enterprise.scope(profile).items()))
        allowed(req.headers.getlist("x-enterprise-site") == [profile["site_id"]])
    else:
        allowed((user["tenant"],user["shop"],user["warehouse"])==("DEMO","SHOP-A","WH1"))
    valid(path.startswith(ROUTE))
    route=path[len(ROUTE):]
    q=dict(req.query_params)
    post=req.method=="POST"
    valid(req.method in ("GET","POST") and (not post or not q))
    c.execute("set local lock_timeout='4s'")
    c.execute("set local statement_timeout='60s'")
    if post:
        from pilot.storage_gate import write_lock
        write_lock(c,route,data,name)
    else:
        c.execute("set transaction isolation level repeatable read, read only")
    if profile:
        allowed(enterprise.reconcile(c) == enterprise.stamp(repo))
    cfg=store.config(c) if store.exists(c) else (0,False,{})
    if not post and route=="access":
        valid(not q)
        return reply(policy(env,user,cfg))
    configuring=post and route=="command" and data.get("action")=="configure"
    if configuring:
        allowed(policy(env,user,cfg)["owner"])
    else:
        allowed(cfg[1] and cfg[2].get(name)==user["revision"])
        require(req.headers.getlist("x-business-mode")==["BUSINESS"],403,"BIZ_MODE")
        require(req.headers.getlist("x-business-scope")==[str(cfg[0])],409,"BIZ_ACCESS_CHANGED")
    if not post:
        if route=="inspection":
            from pilot import inspection
            return reply(inspection.read(c,repo,user,rights,cfg,q))
        if route=="storage":
            fields(q,"")
            allowed("manage" in rights)
            from pilot import vault
            return reply(vault.summary(c,repo))
        if route=="orders":
            fields(q, "q page exact" if "exact" in q else "q page")
            valid(q.get("exact","0") in ("0","1"))
            return reply(orders.listing(c,q["q"],q["page"],exact=q.get("exact")=="1"))
        if route=="order":
            fields(q,"ref")
            return reply(present(c,q["ref"],rights))
        if route=="receipt":
            fields(q,"command")
            row=receipt(c,name,q["command"])
            return reply(dict(status="confirmed",result=row[2]) if row and row[0]==name else dict(status="unknown"))
        if route in ("archive","original"):
            require(not switch_policy.suspended(env,"exports") and not repo.data.get("protection"),409,"BIZ_HOLD")
            return download(c,env,rights,q,route=="archive")
        raise Problem(404,"BIZ_MISSING")
    if route=="preview":
        allowed(rights & {"manage","service"})
        return reply(orders.read_sheet(c,data))
    require(not repo.data.get("protection") and not switch_policy.suspended(env,"service"),409,"BIZ_HOLD")
    if route in ("inspect-preview","inspect-view"):
        from pilot import inspection
        return reply(inspection.preview(c,repo,user,rights,cfg,data,route=="inspect-view"))
    if route=="abandon":
        fields(data,"upload")
        uid=data["upload"]
        orders.upload(c,uid,name)
        c.execute("delete from ship_business.biz_upload where id=%s and actor=%s and not sealed",(uid,name))
        result=dict(abandoned=True)
    elif route in ("begin","part"):
        op=orders.begin if route=="begin" else orders.put
        result=op(c,name,rights,data)
    elif route=="command":
        fields(data,"action command value")
        cmd=orders.uuid_text(data["command"])
        valid(req.headers.getlist("idempotency-key")==[cmd] and type(data["action"]) is str)
        fp=digest(data)
        prior=receipt(c,name,cmd) if cfg[0] else None
        if prior:
            require(prior[:2]==(name,fp),409,"BIZ_COLLISION")
            return reply(dict(**prior[2],replayed=True))
        result=execute(c,env,user,rights,cfg,data["action"],data["value"],cmd)
        c.execute("""insert into ship_business.biz_command(command,actor,action,fingerprint,result)
                   values(%s,%s,%s,%s,%s)""",(cmd,name,data["action"],fp,Jsonb(result)))
    else:
        raise Problem(404,"BIZ_MISSING")
    repo.change()
    return reply(result)


def handle(repo,req,user,data):
    try:
        pool=getattr(repo.env,"business_pool",None)
        with (pool.checkout() if pool else psycopg.connect(repo.env.owner)) as c:
            response=dispatch(c,repo,req,user,data)
        if (req.method=="POST" and req.url.path==ROUTE+"command" and data.get("action")=="inspect-send"
                and hasattr(repo,"inspection_wake")):
            repo.inspection_wake.set()
        return response
    except Problem:
        raise
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
        raise Problem(422,"BIZ_FIELDS") from exc
    except (RuntimeError,OSError,psycopg.Error) as exc:
        raise Problem(503,"BIZ_STORAGE") from exc
