"""A signed business package is a snapshot of operator-supplied evidence, never device attestation."""

import hashlib
import re
import shutil
import zipfile

import rfc8785
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from core.common import Problem, decode
from pilot.business_media import LIMIT, MIMES, original

FORMAT = "shippilot.business/1"
DOMAIN = b"ShipPilot / business evidence / 1\x00"
MAX_ARCHIVE = 512*1024**2


def ensure(value):
    if not value:
        raise ValueError("Invalid business evidence")


def sha(stream):
    h = hashlib.sha256()
    while chunk := stream.read(1024**2):
        h.update(chunk)
    return h.hexdigest()


def fingerprint(public):
    return hashlib.sha256(public).hexdigest()


def inventory(data):
    ensure(data["format"] == FORMAT and data["mode"] == "BUSINESS" and data["simulated"] is False
           and data["device_attested"] is False and data["order_no"] and isinstance(data["claim_no"],str))
    ensure(bool(data["claim_no"]) == ("return" in data))
    ensure(data["approval"]["by"] != data["request"]["by"])
    files = {}
    sections = [("shipment","")]
    if data["claim_no"]:
        sections.append(("return",data["claim_no"]))
    for field, cid in sections:
        leg = data[field]
        ensure(leg["claim_no"] == cid and leg["media"] and leg["weight"]["method"] == "manual")
        w = leg["weight"]
        ensure(all(type(w[k]) is int and 0 <= w[k] <= 999999999
                   for k in ("net_g","gross_g","tare_g","other_g")))
        ensure(w["net_g"] == w["gross_g"]-w["tare_g"]-w["other_g"] > 0)
        for item in leg["media"]:
            uid = item["id"]
            ensure(re.fullmatch("[a-f0-9]{32}",uid) and item["origin"] == "upload" and
                   item["kind"] in MIMES and item["order_no"] == data["order_no"] and
                   item["claim_no"] == cid and 0 < item["bytes"] <= LIMIT and
                   re.fullmatch("[a-f0-9]{64}",item["sha256"]))
            name = field+"/"+uid+"."+item["kind"]
            ensure(name not in files)
            files[name] = item
    ensure(sum(v["bytes"] for v in files.values()) <= MAX_ARCHIVE)
    return files


def seal(c, env, order, claim, action):
    data = dict(format=FORMAT, mode="BUSINESS", simulated=False, device_attested=False,
                order_no=order["order_no"], claim_no=claim["claim_no"], revision=order["revision"],
                order=order["details"], source=order["source"], shipment=order["ship"],
                review=claim["review"], request=claim["request"], approval=action)
    profile = getattr(getattr(env, "repo", None), "enterprise", None)
    if profile:
        from pilot.enterprise import scope
        data["site"] = scope(profile)
        data["purpose"] = "CUSTOMER"
    else:
        data["purpose"] = "UNVERIFIED"
    if claim["claim_no"]:
        data.update({"return":claim["intake"], "opened":claim["opened"], "reason":claim["reason"]})
    for item in inventory(data).values():
        with original(c,item["id"],item["bytes"],item["sha256"]):
            pass
    key = env.anchor_sign
    public = key.public_key().public_bytes_raw()
    manifest = rfc8785.dumps(data)
    return dict(manifest=data, signature=key.sign(DOMAIN+manifest).hex(),
                public_key=public.hex(), fingerprint=fingerprint(public), sha256=hashlib.sha256(manifest).hexdigest())


def authenticate(proof, pin):
    public = bytes.fromhex(proof["public_key"])
    if fingerprint(public) != pin or proof["fingerprint"] != pin:
        raise ValueError("Untrusted signing key")
    raw = rfc8785.dumps(proof["manifest"])
    ensure(hashlib.sha256(raw).hexdigest() == proof["sha256"])
    Ed25519PublicKey.from_public_bytes(public).verify(bytes.fromhex(proof["signature"]), DOMAIN+raw)
    return inventory(proof["manifest"])


def write_package(c, proof, pin, file):
    files = authenticate(proof, pin)
    with zipfile.ZipFile(file, "w", compression=zipfile.ZIP_STORED) as z:
        for name,item in files.items():
            with original(c,item["id"],item["bytes"],item["sha256"]) as src, z.open(zipfile.ZipInfo(name),"w") as dst:
                shutil.copyfileobj(src,dst,1024**2)
        z.writestr(zipfile.ZipInfo("manifest.json"),rfc8785.dumps(proof["manifest"]))
        z.writestr(zipfile.ZipInfo("signature.json"),rfc8785.dumps({k:v for k,v in proof.items() if k!="manifest"}))
    file.seek(0)
    digest = sha(file)
    file.seek(0)
    return digest


def verify(file, pin, expected):
    try:
        return _verify(file, pin, expected)
    except InvalidSignature as exc:
        raise ValueError("Untrusted signature") from exc
    except (Problem, zipfile.BadZipFile, KeyError, TypeError, AttributeError, UnicodeError,
            RuntimeError, OverflowError, RecursionError, OSError) as exc:
        raise ValueError("Invalid business evidence") from exc


def _verify(file, pin, expected):
    ensure(re.fullmatch("[a-f0-9]{64}", pin) and re.fullmatch("[a-f0-9]{64}", expected))
    file.seek(0, 2)
    ensure(file.tell() <= MAX_ARCHIVE+4*1024**2)
    file.seek(0)
    if sha(file) != expected:
        raise ValueError("ZIP checksum mismatch")
    file.seek(0)
    with zipfile.ZipFile(file) as z:
        names = z.namelist()
        ensure(len(names) == len(set(names)) <= 66)
        ensure(all(f.compress_type == zipfile.ZIP_STORED and not f.flag_bits & 1 for f in z.infolist()))
        ensure(z.getinfo("manifest.json").file_size <= 2*1024**2 and z.getinfo("signature.json").file_size <= 2048)
        raw = z.read("manifest.json")
        proof = decode(z.read("signature.json"))
        ensure(set(proof)=={"signature","public_key","fingerprint","sha256"})
        data = decode(raw)
        ensure(raw == rfc8785.dumps(data))
        files = authenticate(dict(proof,manifest=data),pin)
        ensure(set(names) == set(files) | {"manifest.json","signature.json"})
        for name,item in files.items():
            ensure(z.getinfo(name).file_size==item["bytes"])
            with z.open(name) as stream:
                ensure(sha(stream)==item["sha256"])
        return dict(order_no=data["order_no"],claim_no=data["claim_no"],revision=data["revision"],
                    files=len(files),manifest_sha256=proof["sha256"],
                    purpose=data.get("purpose","UNVERIFIED"),site=data.get("site"))
