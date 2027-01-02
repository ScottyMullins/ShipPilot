"""S01–S08 integration on disposable PostgreSQL clusters and local HTTPS."""

import hashlib
import io
import os
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest

from core.common import Problem
from pilot import object_store as objects, vault, incremental, persist_archive as ar
from pilot.storage_gate import Gate
from tests import enterprise_sites as sites
from tests.business_flow import URL, MANUAL, WEIGHT, ok, get, do, cmd


def profile(folder, site=None, **kw):
    folder.mkdir(exist_ok=True)
    return dict(
        dict(
            site=site or uuid4().hex,
            namespace=uuid4().hex,
            kind="local",
            path=str(folder.resolve()),
            days=0,
            quota=10**9,
            reserve=1024**2,
        ),
        **kw,
    )


@pytest.mark.parametrize(
    "key,bad",
    [
        ("quota", True),
        ("days", -1),
        ("days", 36501),
        ("site", ".."),
        ("path", "relative"),
        ("kind", "HTTP"),
        ("reserve", 0),
        ("secret", "s"),
    ],
)
def test_policy(tmp_path, key, bad):
    with pytest.raises(Problem):
        objects.validate(profile(tmp_path, **{key: bad}))


@pytest.mark.parametrize("size", [1, 2**20, 2**20 + 17])
def test_readback(tmp_path, size):
    store = objects.Store(profile(tmp_path), os.urandom(32))
    uid = uuid4().hex
    expected = os.urandom(size)
    sha = hashlib.sha256(expected).hexdigest()
    for i in range(2):
        store.put(uid, size, sha, io.BytesIO(expected))
    actual = io.BytesIO()
    store.decode(uid, size, sha, actual)
    assert actual.read() == expected and store.path(uid).read_bytes() != expected
    store.path(uid).write_bytes(b"damaged")
    with pytest.raises(Problem):
        store.decode(uid, size, sha, None)
    with pytest.raises(Problem):
        store.put("../outside", size, sha, io.BytesIO(expected))


def test_delta_portable(tmp_path):
    key = os.urandom(32)
    first, second = uuid4().hex, uuid4().hex
    info = dict(install=uuid4().hex, files=1, id=first)
    p = tmp_path / "input"
    p.write_bytes(os.urandom(ar.BLOCK) + b"before")
    incremental.pack(tmp_path, key, info, [("folder/a", p)])
    p.write_bytes(p.read_bytes()[:-6] + b"after")
    incremental.pack(tmp_path, key, dict(info, id=second), [("folder/a", p)], first)
    assert os.path.samefile(tmp_path / first / "0", tmp_path / second / "0")
    assert not os.path.samefile(tmp_path / first / "1", tmp_path / second / "1")
    for f in (tmp_path / first).iterdir():
        f.unlink()
    ar.unpack(tmp_path / second, key, second, tmp_path / "restored")
    assert (tmp_path / "restored/folder/a").read_bytes() == p.read_bytes()
    (tmp_path / second / "1").write_bytes(b"bad")
    with pytest.raises(Problem):
        ar.unpack(tmp_path / second, key, second)
    # A damaged old piece cannot poison the next snapshot. Old evidence is left untouched.
    third = uuid4().hex
    incremental.pack(tmp_path, key, dict(info, id=third), [("folder/a", p)], second)
    ar.unpack(tmp_path / third, key, third, tmp_path / "fresh")
    assert (tmp_path / "fresh/folder/a").read_bytes() == p.read_bytes()
    assert (tmp_path / second / "1").read_bytes() == b"bad"


def test_reader_gate():
    gate = Gate()
    with ThreadPoolExecutor(3) as pool:

        def read():
            with gate.shared():
                return True

        with gate.shared():
            assert pool.submit(read).result(timeout=5)
            assert not gate.acquire(False)
            waiting = pool.submit(gate.acquire)
            for _ in range(100):
                if gate.writers:
                    break
                time.sleep(0.01)
            assert gate.writers == 1
            reader = pool.submit(read)
        assert waiting.result(timeout=5)
        assert not reader.done()
        gate.release()
        assert reader.result(timeout=5)


def configure(s, path, **kwargs):
    with s.env.freeze:
        vault.enable(s.repo, profile(path, s.site["site_id"], **kwargs))


def test_verified_migration(tmp_path):
    cfg = sites.profile()
    with sites.lab(tmp_path / "source", cfg) as s:
        sites.initialize(s)
        old = sites.shipment(s, "OLD", str(uuid4()), 500)
        configure(s, tmp_path / "media")
        client = s.people["supervisor1"][0]
        assert ok(client.get(URL + "storage"))["pending"] == 1
        with s.env.freeze:
            assert vault.process(s.repo)
            assert not vault.process(s.repo)
        assert ok(client.get(URL + "storage"))["pending"] == 0
        assert client.get(URL + "archive", params=dict(ref="OLD", claim="", revision=7)).content == old[0]
        with s.env.freeze:
            with psycopg.connect(s.env.owner) as c:
                assert c.execute("select count(*) from ship_business.biz_part").fetchone() == (0,)
            b = s.repo.backup("manual")
            s.repo.drill(b, "operator1")
            assert b["drill"]["consistent"]
            assert s.repo.backup("manual")
    with sites.lab(tmp_path / "source", cfg, first=False) as s:
        assert s.repo.vault_active
        with psycopg.connect(s.env.owner) as c:
            vault.reconcile(c)


def test_hold_retire(tmp_path):
    cfg = sites.profile()
    with sites.lab(tmp_path / "site", cfg) as s:
        sites.initialize(s)
        configure(s, tmp_path / "media", days=1)
        first = s.people["supervisor1"][0]
        second = s.people["second1"][0]
        agent = s.people["agent1"][0]
        sites.shipment(s, "ACTIVE", str(uuid4()), 510)

        def policy(client, action, v, status=200):
            return cmd(
                client,
                "retention",
                dict(ref="ACTIVE", operation=action, reason="Training", revision=7, version=v),
                status,
            )

        ok(agent.get(URL + "storage"), 403)
        with s.env.freeze:
            assert vault.process(s.repo)
        assert policy(agent, "propose", 0, 409)["code"] == "VAULT_RETAINED"
        with psycopg.connect(s.env.owner) as c:
            c.execute("update ship_business.biz_order set changed=now()-interval '2 days'")
        policy(agent, "propose", 0)
        policy(first, "approve", 1)
        policy(first, "approve", 2, 403)
        policy(second, "freeze", 2)
        assert policy(agent, "propose", 3, 409)["code"] == "VAULT_HELD"
        policy(first, "unfreeze", 3)
        policy(second, "approve", 4, 409)
        policy(agent, "propose", 4)
        policy(first, "approve", 5)
        policy(second, "approve", 6)
        ok(first.get(URL + "archive", params=dict(ref="ACTIVE", claim="", revision=7)), 410)
        with s.env.freeze:
            assert vault.process(s.repo)
            assert ok_summary(s)["removed"] == 1
            assert s.repo.backup("manual")
        assert get(first, "ACTIVE")["expired"]
        do(agent, "claim", "ACTIVE", 7, "New return", "R01", 410)
        sites.shipment(s, "OPEN", str(uuid4()), 500)
        with s.env.freeze:
            assert vault.process(s.repo)
        with psycopg.connect(s.env.owner) as c:
            c.execute("update ship_business.biz_order set changed=now()-interval '3 days' where ref='OPEN'")
        cmd(agent, "retention", dict(ref="OPEN", operation="propose", reason="Review", revision=7, version=0))
        do(agent, "claim", "OPEN", 7, "Unresolved", "R02")
        assert not get(first, "OPEN")["storage"]["request"]
        assert (
            cmd(
                agent,
                "retention",
                dict(ref="OPEN", operation="propose", reason="Review", revision=8, version=2),
                409,
            )["code"]
            == "VAULT_OPEN"
        )


def ok_summary(s):
    with psycopg.connect(s.env.owner) as c:
        return vault.summary(c, s.repo)


def test_transfer_without_source(tmp_path):
    from pilot.site_transfer import handover, restore
    from pilot.business_media import original

    site = sites.profile()
    key = os.urandom(32)
    home = tmp_path / "first"
    out = tmp_path / "exports"
    moved = tmp_path / "copy"
    with sites.lab(home, site) as s:
        sites.initialize(s)
        configure(s, tmp_path / "remote", days=20)
        _, pin, _ = sites.shipment(s, "REMOTE", str(uuid4()), 555)
        with s.env.freeze:
            assert vault.process(s.repo)
        snapshot = out / handover(s.repo, out, key)
    (tmp_path / "remote").rename(tmp_path / "disconnected")
    restore(snapshot, moved, key, site, pin, "operator1", sites.password())
    moved.rename(tmp_path / "final")
    with sites.lab(tmp_path / "final", site, first=False) as t:
        assert t.repo.vault_active
        assert ok_summary(t)["retention_days"] == 0
        with psycopg.connect(t.env.owner) as c:
            vault.reconcile(c)
            row = c.execute("select id,bytes,sha from ship_business.biz_upload").fetchone()
            with original(c, *row) as f:
                assert hashlib.sha256(f.read()).hexdigest() == row[2]
            assert c.execute("select enabled from ship_business.biz_config").fetchone() == (False,)


def test_retry_and_capacity(tmp_path, monkeypatch):
    with sites.lab(tmp_path / "source", sites.profile()) as s:
        sites.initialize(s)
        configure(s, tmp_path / "media", quota=2**20)
        m = s.people["supervisor1"][0]
        old = sites.shipment(s, "QUEUE", str(uuid4()), 500)
        with s.env.freeze, monkeypatch.context() as patch:

            def fail(*a):
                raise OSError("interrupted")

            patch.setattr(objects.Store, "put", fail)
            assert vault.process(s.repo)
            metric = ok_summary(s)
            assert metric["failed"] == 1 and "QUEUE" in metric["alerts"]
            from tools.storage_health import inspect

            assert "QUEUE" in vault.monitor(s.repo)["alerts"]
            assert "QUEUE" in inspect(s.repo.home)
            report = (s.repo.home / "media-health.json").read_text("utf8")
            assert s.site["site_id"] not in report and "agent1" not in report
        assert m.get(URL + "archive", params=dict(ref="QUEUE", claim="", revision=7)).content == old[0]
        with s.env.freeze:
            with psycopg.connect(s.env.owner) as c:
                c.execute("update ship_media_store.vault_asset set retry_at=now()")
            assert vault.process(s.repo)
            assert ok_summary(s)["failed"] == 0
        cmd(m, "create", dict(MANUAL, order_no="NEXT"))
        entry = dict(ref="NEXT", revision=1, claim="", bytes=2**20, sha256="1" * 64, kind="jpg")
        assert ok(m.post(URL + "begin", json=entry), 507)["code"] == "VAULT_QUOTA"
        assert ok_summary(s)["reserved"] == 0
        with psycopg.connect(s.env.owner) as c:
            vault.reconcile(c)


def test_contention_and_resume(tmp_path):
    from tests.business_flow import begin, part

    with sites.lab(tmp_path / "site", sites.profile()) as s:
        sites.initialize(s)
        configure(s, tmp_path / "media")
        m = s.people["supervisor1"][0]
        key = str(uuid4())
        with ThreadPoolExecutor(max_workers=6) as pool:
            replies = list(
                pool.map(lambda _: cmd(m, "create", dict(MANUAL, order_no="RACE"), command=key), range(6))
            )
            assert sum(not r.get("replayed") for r in replies) == 1
            assert ok(m.get(URL + "orders?q=&page=1"))["total"] == 1
            assert ok(m.get(URL + "orders?q=RACE&page=1&exact=1"))["total"] == 1
            assert ok(m.get(URL + "orders?q=RAC&page=1&exact=1"))["total"] == 0
            ok(m.get(URL + "orders?q=RACE&page=1&exact=yes"), 422)
            data = os.urandom(1048580)
            initial = begin(m, "RACE", 1, data, "mp4")
            uid = initial["upload"]
            n = initial["chunk"]
            part(m, uid, 1, data[n : 2 * n])
            assert begin(m, "RACE", 1, data, "mp4")["parts"] == [1]
            assert part(m, uid, 1, data[n : 2 * n])["replayed"]
            part(m, uid, 1, b"A" * n, 409)
            assert ok_summary(s)["reserved"] == len(data)
            ok(m.post(URL + "abandon", json=dict(upload=uid)))
            assert ok_summary(s)["reserved"] == 0
            assert get(m, "RACE")["videoLimitMiB"] == 256
            large = dict(ref="RACE", claim="", revision=1, kind="mov", sha256="1" * 64, bytes=256 * 1024**2)
            handle = ok(m.post(URL + "begin", json=large))
            ok(m.post(URL + "begin", json=dict(large, bytes=large["bytes"] + 1)), 413)
            ok(m.post(URL + "abandon", json=dict(upload=handle["upload"])))

            def save(j):
                token = str(uuid4())
                body = dict(
                    action="weight",
                    command=token,
                    value=dict(claim="", ref="RACE", revision=1, value=dict(WEIGHT, gross_g=501 + j)),
                )
                return m.post(URL + "command", json=body, headers={"Idempotency-Key": token}).status_code

            assert sorted(pool.map(save, range(4))) == [200, 409, 409, 409]
            assert get(m, "RACE")["revision"] == 2


def test_s3_transport(monkeypatch):
    from botocore.stub import Stubber, ANY
    from botocore.response import StreamingBody

    cfg = dict(
        site=uuid4().hex,
        namespace=uuid4().hex,
        kind="s3",
        quota=10**7,
        reserve=2**20,
        days=0,
        bucket="acceptance",
        region="us-west-2",
        endpoint="https://storage.example.org",
    )
    for url in (
        "http://invalid",
        "https://test@example.org",
        "https://host/extra",
        "https://invalid?secret=1",
    ):
        with pytest.raises(Problem):
            objects.validate(dict(cfg, endpoint=url))
    monkeypatch.setenv("SHIP_STORAGE_ACCESS", "test")
    monkeypatch.setenv("SHIP_STORAGE_SECRET", "test")
    uid = uuid4().hex
    raw = b"opaque"
    sha = hashlib.sha256(raw).hexdigest()
    store = objects.Store(cfg, os.urandom(32))
    remote = store.remote(uid)
    cipher = ar.seal(store.key, store.prefix + uid + "/0", raw)
    put = dict(remote, Body=ANY, IfNoneMatch="*")
    with Stubber(store.client) as stub:
        for again in (False, True):
            if again:
                stub.add_client_error(
                    "put_object", "PreconditionFailed", http_status_code=412, expected_params=put
                )
            else:
                stub.add_response("put_object", {}, put)
            stub.add_response("get_object", {"Body": StreamingBody(io.BytesIO(cipher), len(cipher))}, remote)
            store.put(uid, len(raw), sha, io.BytesIO(raw))
        stub.add_response("delete_object", {}, remote)
        stub.add_client_error("head_object", "NotFound", http_status_code=404, expected_params=remote)
        store.remove(uid)
        stub.assert_no_pending_responses()
    store.client.close()


def test_storage_browser(tmp_path):
    import subprocess, json

    with sites.lab(tmp_path / "browser", sites.profile()) as s:
        sites.initialize(s)
        configure(s, tmp_path / "media")
        actor = "supervisor1"
        cmd(s.people["agent1"][0], "create", dict(MANUAL, order_no="NOTE-10"))
        payload = dict(
            url=s.url,
            pin=s.pin,
            actor=dict(name=actor, password=s.people[actor][1]),
            otp=sites.otp(s.seeds[actor], 1),
        )
        subprocess.run(
            ["node", "tests/vault-ui.cjs"], input=json.dumps(payload), text=True, timeout=110, check=True
        )


def test_offline_maintenance(tmp_path):
    from tools.site_storage import maintain

    with sites.lab(tmp_path / "source", sites.profile()) as s:
        sites.initialize(s)
        sites.shipment(s, "FIRST", str(uuid4()), 501)
        folder = tmp_path / "share"
        folder.mkdir()
        policy = dict(kind="nas", quota=2**28, reserve=2**20, path=str(folder.resolve()))
        with s.env.freeze:
            assert not maintain(s.repo, "status", 10)["enabled"]
            with pytest.raises(Problem):
                maintain(s.repo, "configure", 10, dict(policy, days=2))
            assert maintain(s.repo, "configure", 10, policy)["pending"] == 1
            assert maintain(s.repo, "migrate", 10)["pending"] == 0
            assert maintain(s.repo, "verify", 10)["retention_days"] == 0
            assert maintain(s.repo, "retry", 1)["attempted"] == 0
            assert (
                maintain(s.repo, "configure", 1, dict(quota=2**28, reserve=2**20, days=7))["retention_days"]
                == 7
            )
            with psycopg.connect(s.env.owner) as c:
                assert c.execute("select legacy from ship_media_store.vault_asset").fetchone() == (True,)
                c.execute("update ship_business.biz_order set changed=now()-interval '30 days'")
        why = cmd(
            s.people["agent1"][0],
            "retention",
            dict(ref="FIRST", operation="propose", reason="Not eligible", revision=7, version=0),
            409,
        )
        assert why["code"] == "VAULT_RETAINED"


def test_missing_mount(tmp_path):
    root = tmp_path / "share"
    store = objects.Store(profile(root, kind="nas"), os.urandom(32))
    store.prepare()
    assert store.free() > 0
    root.rename(tmp_path / "unmounted")
    root.mkdir()
    with pytest.raises(Problem):
        store.space(1)
    assert not list(root.iterdir())


def test_backup_space_and_policy(tmp_path):
    from types import SimpleNamespace
    from unittest.mock import patch

    with sites.lab(tmp_path / "site", sites.profile()) as s:
        sites.initialize(s)
        configure(s, tmp_path / "store")
        assert s.repo.state()["interval_minutes"] <= 4
        with s.env.freeze:
            with patch("shutil.disk_usage", return_value=SimpleNamespace(free=1)):
                with pytest.raises(Problem, match="VAULT_SPACE"):
                    vault.backup_space(s.repo)
                report = ok_summary(s)
                assert {"CAPACITY", "STAGING"} <= set(report["alerts"])
            before = s.repo.data["last_auto"]
            s.repo.data["last_auto"] = None
            try:
                assert "BACKUP" in ok_summary(s)["alerts"]
            finally:
                s.repo.data["last_auto"] = before
        m = s.people["supervisor1"][0]
        sites.shipment(s, "OPEN", str(uuid4()), 500)
        assert (
            cmd(
                m,
                "retention",
                dict(ref="OPEN", operation="propose", reason="Default protection", revision=7, version=0),
                409,
            )["code"]
            == "VAULT_HELD"
        )
        assert ok(m.get(URL + "storage"))["retention_days"] == 0


def test_load_contract():
    from tools.storage_load import measure

    result = measure(250, 3, 2)
    assert result["metrics"]["lookup"]["count"] == 6
    assert result["metrics"]["save"]["count"] == 6
    assert result["metrics"]["timeline"]["count"] == 3
    assert result["passed"]
