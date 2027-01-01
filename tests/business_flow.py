"""Business mode on isolated real PostgreSQL and the normal login gateway. Generated data only."""

import base64
import hashlib
import io
import zipfile
from contextlib import ExitStack
from uuid import uuid4

import httpx
import psycopg
import pytest
from PIL import Image

from lab.cluster import temporary
from lab.server import serve
from pilot import persist_pg as pg
from pilot.persist_service import Repository, locked
from pilot.business_import import COLUMNS
from pilot.business_proof import verify
from tests.business_files import photo, movie, workbook, ROW, HEADER
from tools.trade_walk import team

URL="/business/v1/"
MANUAL=dict(zip(COLUMNS,ROW.split(",")))
WEIGHT=dict(gross_g=530,tare_g=90,other_g=20)


def ok(response, code=200):
    assert response.status_code==code,(response.status_code,response.text[:180])
    return response.json()


def cmd(client, action, value, code=200, command=None):
    k=command or str(uuid4())
    return ok(client.post(URL+"command",json=dict(action=action,value=value,command=k),
                          headers={"Idempotency-Key":k}),code)


def do(client,action,ref,rev,value=None,cid="",code=200):
    return cmd(client,action,dict(ref=ref,revision=rev,value=value,claim=cid),code)


def b64(data):
    return base64.b64encode(data).decode()


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    root=tmp_path_factory.mktemp("business")
    with locked(root),Repository(root).live() as env,serve(env.app) as url, ExitStack() as stack:
        people=team(env,with_admin=True)
        clients={}
        for role,u in people.items():
            # Roles take turns. Retire idle connections before the lab's five-second timeout.
            c=stack.enter_context(httpx.Client(base_url=url,timeout=90,trust_env=False,
                limits=httpx.Limits(keepalive_expiry=1.0),
                headers={"X-Workbench":"1","Origin":url,"Sec-Fetch-Site":"same-origin"}))
            ok(c.post("/identity/login",json=u))
            c.headers["X-User"]=u["username"]
            clients[role]=c
        m=clients["manage"]
        access=ok(m.get(URL+"access"))
        assert not access["enabled"] and not access["authorized"]
        ok(m.get(URL+"orders?q=&page=1"),403)
        cfg=dict(enabled=True,revision=0,members=access["candidates"])
        cmd(clients["risk"],"configure",cfg,403)
        assert cmd(m,"configure",cfg)["revision"]==1
        assert ok(m.get(URL+"orders?q=&page=1"),403)["code"]=="BIZ_MODE"
        for c in clients.values():
            c.headers.update({"X-Business-Mode":"BUSINESS","X-Business-Scope":"1"})
        assert ok(m.get(URL+"orders?q=&page=1"))["total"]==0
        yield clients,env


def get(c,ref,code=200):
    return ok(c.get(URL+"order",params={"ref":ref}),code)


def begin(c,ref,rev,data,kind,cid=""):
    b=dict(ref=ref,revision=rev,claim=cid,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),kind=kind)
    return ok(c.post(URL+"begin",json=b))


def part(c,uid,pos,raw,code=200):
    return ok(c.post(URL+"part",json=dict(upload=uid,part=pos,content=b64(raw))),code)


def attach(c,ref,rev,raw,kind,cid=""):
    result=begin(c,ref,rev,raw,kind,cid)
    uid,size=result["upload"],result["chunk"]
    for i in range(0,len(raw),size):
        part(c,uid,i//size,raw[i:i+size])
    return do(c,"attach",ref,rev,uid,cid)


@pytest.mark.parametrize("who",["ops","admin","risk","shipping","returns"])
def test_access(live,who):
    clients,_=live
    cmd(clients[who],"create",MANUAL,403)


def test_import(live):
    clients,_=live
    s,m=clients["service"],clients["manage"]
    b=dict(kind="csv",content=b64((HEADER+ROW+"\n"+ROW).encode()))
    x=ok(s.post(URL+"preview",json=b))
    assert x["errors"]==[dict(row=3,field="duplicate_sku")]
    cmd(s,"import",dict(b,sha256=x["sha256"]),409)
    get(m,"00012",404)
    b=dict(kind="xlsx",content=b64(workbook()))
    x=ok(s.post(URL+"preview",json=b))
    assert not x["errors"]
    cmd(s,"import",dict(b,sha256="0"*64),409)
    k=str(uuid4())
    args=dict(b,sha256=x["sha256"])
    result=cmd(s,"import",args,command=k)
    assert result["count"]==1
    assert cmd(s,"import",args,command=k)["replayed"]
    assert ok(s.get(URL+"receipt?command="+k))["result"]==result
    assert ok(m.get(URL+"receipt?command="+k))["status"]=="unknown"
    cmd(s,"import",dict(args,sha256="0"*64),409,k)
    cmd(s,"import",args,409)
    assert ok(s.post(URL+"preview",json=b))["errors"][0]["field"]=="duplicate_order"
    assert "total" not in get(clients["shipping"],"00012")["details"]
    assert get(m,"00012")["details"]["total"]==780
    assert ok(m.get(URL+"orders?q=000000217&page=1"))["total"]==1
    assert cmd(m,"undo",dict(batch=k,reason="Wrong import"))["count"]==1
    assert get(m,"00012")["state"]=="CANCELLED"


def test_two_order_batch(live):
    clients,_=live
    m=clients["manage"]
    b=dict(kind="csv",content=b64((HEADER+ROW.replace("00012","Q01")+"\n"+ROW.replace("00012","Q02")).encode()))
    x=ok(m.post(URL+"preview",json=b))
    result=cmd(m,"import",dict(b,sha256=x["sha256"]))
    assert result["count"]==2
    do(m,"weight","Q01",1,WEIGHT)
    cmd(m,"undo",dict(batch=result["batch"],reason="Wrong file"),409)
    assert get(m,"Q02")["state"]=="PACKING"


def test_single_order(live):
    clients,_=live
    s=clients["service"]
    record=dict(MANUAL,order_no="011")
    cmd(s,"create",record)
    cmd(s,"create",record,409)
    do(s,"edit","011",1,dict(record,carrier="Other"))
    do(s,"cancel","011",1,"Obsolete",code=409)
    do(s,"cancel","011",2,"Obsolete")
    do(clients["shipping"],"weight","011",3,WEIGHT,code=409)
    assert get(s,"011")["details"]["carrier"]=="Other"


@pytest.mark.parametrize("key,bad",[("tare_g",-1),("gross_g",110),("other_g","1.0"),("gross_g",True),("gross_g",1000000000)])
def test_bad_weight(live,key,bad):
    clients,_=live
    s=clients["shipping"]
    ref="bad"+uuid4().hex
    cmd(clients["service"],"create",dict(MANUAL,order_no=ref))
    do(s,"weight",ref,1,dict(WEIGHT,**{key:bad}),code=422)
    assert get(s,ref)["ship"]["weight"] is None


def test_interrupted_file(live):
    clients,_=live
    m,s=clients["manage"],clients["shipping"]
    ref="RESUME"
    cmd(m,"create",dict(MANUAL,order_no=ref))
    f=io.BytesIO()
    Image.new("RGB",(620,580),"teal").save(f,format="PNG",compress_level=0)
    raw=f.getvalue()
    a=begin(s,ref,1,raw,"png")
    uid,n=a["upload"],a["chunk"]
    assert len(raw)>n
    part(s,uid,0,raw[:n])
    assert part(s,uid,0,raw[:n])["replayed"]
    part(s,uid,0,b"x"*n,409)
    part(m,uid,0,raw[:n],404)
    do(s,"attach",ref,1,uid,code=409)
    again=begin(s,ref,1,raw,"png")
    assert again["upload"]==uid and again["parts"]==[0]
    for i in range(n,len(raw),n):
        part(s,uid,i//n,raw[i:i+n])
    do(s,"attach",ref,1,uid)
    q=dict(ref=ref,revision=2,claim="",id=uid)
    assert m.get(URL+"original",params=q).content==raw
    ok(clients["risk"].get(URL+"original",params=q),403)
    part(s,uid,0,raw[:n],404)
    do(s,"seal",ref,2,code=409)


def test_reject_swapped_bytes(live):
    clients,_=live
    m=clients["manage"]
    cmd(m,"create",dict(MANUAL,order_no="SWAP"))
    a=begin(m,"SWAP",1,photo(),"png")
    part(m,a["upload"],0,b"x"*len(photo()))
    assert do(m,"attach","SWAP",1,a["upload"],code=409)["code"]=="BIZ_DIGEST"
    assert not get(m,"SWAP")["ship"]["media"]


def test_end_to_end_archive(live,tmp_path):
    clients,env=live
    s,r,a,v,m=(clients[k] for k in ("shipping","returns","service","risk","manage"))
    ref="PROOF-001"
    cmd(a,"create",dict(MANUAL,order_no=ref))
    do(s,"seal",ref,1,code=409)
    do(r,"weight",ref,1,WEIGHT,code=403)
    do(s,"weight",ref,1,WEIGHT)
    attach(s,ref,2,photo(),"png")
    do(s,"seal",ref,3)
    do(a,"claim",ref,4,"Missing item","C1")
    do(a,"claim",ref,5,"Damaged item","C2")
    do(r,"weight",ref,6,dict(WEIGHT,gross_g=475),"C1")
    video=movie()
    attach(r,ref,7,video,"mp4","C1")
    do(r,"seal",ref,8,None,"C1")
    do(v,"review",ref,9,"Short by 55 g","C1")
    do(m,"request",ref,10,"Request","C1")
    do(m,"approve",ref,11,"Self approve","C1",403)
    do(m,"return",ref,11,"Check","C1")
    do(v,"review",ref,12,"Confirmed","C1")
    do(a,"request",ref,13,"Request","C1")
    do(m,"approve",ref,14,"Release","C1")
    doc=get(m,ref)
    assert doc["claims"]["C2"]["intake"]["weight"] is None
    assert doc["claims"]["C1"]["intake"]["weight"]["net_g"]==365
    q=dict(ref=ref,claim="C1",revision=15)
    ok(a.get(URL+"archive",params=q),403)
    ok(m.get(URL+"archive",params=dict(q,claim="C2")),409)
    with psycopg.connect(env.owner) as c:
        original_doc=c.execute("select document from ship_business.biz_order where ref=%s",(ref,)).fetchone()[0]
        c.execute("""update ship_business.biz_order set document=jsonb_set(document,
                  '{claims,C1,proof,signature}',to_jsonb(repeat('0',128))) where ref=%s""",(ref,))
    try:
        assert ok(m.get(URL+"archive",params=q),409)["code"]=="BIZ_DIGEST"
    finally:
        from psycopg.types.json import Jsonb
        with psycopg.connect(env.owner) as c:
            c.execute("update ship_business.biz_order set document=%s where ref=%s",(Jsonb(original_doc),ref))
    response=m.get(URL+"archive",params=q)
    assert response.status_code==200
    pin=doc["claims"]["C1"]["archive"]["fingerprint"]
    checksum=hashlib.sha256(response.content).hexdigest()
    assert response.headers["x-content-sha256"]==checksum
    assert verify(io.BytesIO(response.content),pin,checksum)["files"]==2
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        assert "C2" not in z.read("manifest.json").decode()
        assert [z.read(f) for f in z.namelist() if f.endswith(".mp4")]==[video]
    with pytest.raises(ValueError):
        verify(io.BytesIO(response.content),"0"*64,checksum)
    with pytest.raises(ValueError):
        verify(io.BytesIO(response.content),pin,"0"*64)
    with env.freeze:
        backup=tmp_path/"pg"
        summary=pg.dump(env.owner,backup)
        with temporary() as owner:
            pg.migrate(owner)
            assert pg.restore(owner,backup)==summary
            with psycopg.connect(owner) as c:
                assert c.execute("select count(*) from ship_business.biz_order where ref=%s",(ref,)).fetchone()==(1,)
    do(m,"withdraw",ref,15,"Withdrawn","C1")
    ok(m.get(URL+"archive",params=dict(q,revision=16)),409)

def test_standalone_shipment(live):
    clients,env=live
    m,a,r=clients["manage"],clients["service"],clients["risk"]
    ref="SHIP-ONLY"
    cmd(a,"create",dict(MANUAL,order_no=ref))
    do(m,"weight",ref,1,WEIGHT)
    do(m,"weight",ref,2,dict(WEIGHT,gross_g=540))
    item=photo("JPEG")
    attach(m,ref,3,item,"jpg")
    do(m,"seal",ref,4)
    do(r,"review",ref,5,"Documented")
    do(a,"request",ref,6,"Archive")
    uid=get(m,ref)["ship"]["media"][0]["id"]
    with psycopg.connect(env.owner) as c:
        c.execute("update ship_business.biz_part set body=%s where upload=%s",(b"x"*len(item),uid))
    try:
        assert do(m,"approve",ref,7,"Check",code=409)["code"]=="BIZ_DIGEST"
        assert get(m,ref)["shipment_review"]["state"]=="REQUESTED"
    finally:
        with psycopg.connect(env.owner) as c:
            c.execute("update ship_business.biz_part set body=%s where upload=%s",(item,uid))
    do(m,"approve",ref,7,"Complete")
    doc=get(m,ref)
    pin=doc["shipment_review"]["archive"]["fingerprint"]
    assert doc["ship"]["previous_weights"][0]["gross_g"]==530
    q=dict(ref=ref,claim="",revision=8)
    res=m.get(URL+"archive",params=q)
    assert res.status_code==200
    sha=res.headers["x-content-sha256"]
    assert verify(io.BytesIO(res.content),pin,sha)["files"]==1
    do(a,"claim",ref,8,"Check packaging","A")
    do(a,"claim",ref,9,"Duplicate"," A ",409)
    after=m.get(URL+"archive",params=dict(q,revision=9))
    assert after.content==res.content
    for target in ("manifest.json","signature.json","shipment/"+uid+".jpg","extra"):
        altered=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(res.content)) as src, zipfile.ZipFile(altered,"w") as dst:
            for path in src.namelist():
                data=src.read(path)
                if path==target:
                    data=data[:-1]+bytes([data[-1]^1])
                dst.writestr(path,data)
            if target=="extra":
                dst.writestr("extra",b"x")
        with pytest.raises(ValueError):
            verify(altered,pin,hashlib.sha256(altered.getvalue()).hexdigest())


def test_late_upload_and_revision(live):
    clients,_=live
    m=clients["manage"]
    for ref in ("A-2","B-2"):
        cmd(m,"create",dict(MANUAL,order_no=ref))
    data=photo()
    uid=begin(m,"A-2",1,data,"png")["upload"]
    part(m,uid,0,data)
    do(m,"attach","B-2",1,uid,code=409)
    do(m,"weight","A-2",1,WEIGHT)
    do(m,"attach","A-2",2,uid,code=409)
    part(m,uid,0,data,409)
    assert not get(m,"A-2")["ship"]["media"] and not get(m,"B-2")["ship"]["media"]


def test_scope_change_closes_old_pages(live):
    clients,_=live
    m,r=clients["manage"],clients["returns"]
    cfg=ok(m.get(URL+"access"))
    names=cfg["members"]
    cmd(m,"configure",dict(enabled=True,members=[m.headers["X-User"]],revision=cfg["revision"]))
    ok(r.get(URL+"orders?q=&page=1"),403)
    ok(m.get(URL+"orders?q=&page=1"),409)
    cmd(m,"configure",dict(enabled=False,members=names,revision=cfg["revision"]+1))
    ok(m.get(URL+"orders?q=&page=1"),403)
    cmd(m,"configure",dict(enabled=True,members=names,revision=cfg["revision"]+2))
    for c in clients.values():
        c.headers["X-Business-Scope"]=str(cfg["revision"]+3)
    assert ok(r.get(URL+"orders?q=&page=1"))["page"]==1

def test_exclude_before_sealing(live):
    clients,env=live
    m,s,a=clients["manage"],clients["shipping"],clients["service"]
    ref="CORRECT"
    cmd(m,"create",dict(MANUAL,order_no=ref))
    attach(s,ref,1,photo(),"png")
    uid=get(m,ref)["ship"]["media"][0]["id"]
    value=dict(id=uid,reason="Wrong parcel")
    do(s,"exclude",ref,2,value,code=403)
    do(m,"exclude",ref,2,dict(value,reason="   "),code=422)
    do(m,"exclude",ref,2,value)
    assert "excluded" not in get(s,ref)
    assert get(m,ref)["excluded"][0]["file"]["id"]==uid
    ok(m.get(URL+"original",params=dict(ref=ref,revision=3,claim="",id=uid)),404)
    do(s,"weight",ref,3,WEIGHT)
    do(s,"seal",ref,4,code=409)
    attach(s,ref,4,photo("JPEG"),"jpg")
    do(s,"seal",ref,5)
    do(m,"exclude",ref,6,value,code=409)
    do(m,"review",ref,6,"Check")
    do(a,"request",ref,7,"File")
    do(m,"approve",ref,8,"OK")
    result=m.get(URL+"archive",params=dict(ref=ref,revision=9,claim=""))
    assert result.status_code==200
    with zipfile.ZipFile(io.BytesIO(result.content)) as z:
        assert uid.encode() not in z.read("manifest.json")
        assert not any(name.endswith(".png") for name in z.namelist())
    with env.freeze:
        assert pg.verify(env.owner)["business"]["biz_upload"]>0


def test_replace_corrupt_staging(live):
    clients,_=live
    m,s=clients["manage"],clients["shipping"]
    ref="REPLACE"
    cmd(m,"create",dict(MANUAL,order_no=ref))
    data=photo()
    uid=begin(s,ref,1,data,"png")["upload"]
    part(s,uid,0,b"0"*len(data))
    do(s,"attach",ref,1,uid,code=409)
    ok(m.post(URL+"abandon",json=dict(upload=uid)),404)
    ok(s.post(URL+"abandon",json=dict(upload=uid)))
    attach(s,ref,1,data,"png")
    new=get(m,ref)["ship"]["media"][0]["id"]
    assert new!=uid
    ok(s.post(URL+"abandon",json=dict(upload=new)),404)


def test_noncanonical_target_rejected(live):
    clients,_=live
    m=clients["manage"]
    ref="EXACT"
    cmd(m,"create",dict(MANUAL,order_no=ref))
    do(m,"weight",ref,1,WEIGHT)
    attach(m,ref,2,photo(),"png")
    do(m,"seal",ref,3)
    do(m,"claim",ref,4,"Sample","C1")
    do(m,"weight",ref,5,WEIGHT," C1",422)
    raw=photo()
    b=dict(ref=ref,revision=5,claim="C1 ",bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),kind="png")
    ok(m.post(URL+"begin",json=b),422)
    assert get(m,ref)["revision"]==5
