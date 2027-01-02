"""Real elapsed-time soak on a disposable enterprise service, with HTTPS, checksums and recovery drills."""

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import psycopg

from pilot import business_media, vault
from tests import enterprise_sites as lab
from tests.business_flow import MANUAL, URL, cmd, ok
from tests.storage_resilience import configure

WEEK = 168 * 3600
LIMIT = 120


def check(condition, code):
    if not condition:
        raise RuntimeError(code)


def clock():
    return datetime.now(timezone.utc)


def record(folder, report):
    report["heartbeat"] = clock().isoformat()
    temp = folder / "state.tmp"
    with temp.open("w", encoding="utf8") as out:
        json.dump(report, out, sort_keys=True)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp, folder / "result.json")
    with (folder / "samples.jsonl").open("a", encoding="utf8") as f:
        f.write(json.dumps(report, sort_keys=True) + "\n")


def enroll(service, secret):
    c = service.login(dict(username="agent1", password=secret))
    c.headers.update({"X-Business-Mode": "BUSINESS", "X-Business-Scope": "1"})
    return c


def originals(service):
    with service.env.freeze.shared(), psycopg.connect(service.env.owner) as c:
        vault.reconcile(c)
        rows = c.execute("""select a.id,u.bytes,u.sha from ship_media_store.vault_asset a
                          join ship_business.biz_upload u on a.id=u.id where a.status='stored'""").fetchall()
        check(len(rows) == 1, "inventory")
        for uid, size, digest in rows:
            with business_media.original(c, uid, size, digest) as f:
                check(hashlib.file_digest(f, "sha256").hexdigest() == digest, "media")
        return len(rows)


def sample_backup(service, report, drill):
    with service.env.freeze:
        repo = service.repo
        check(not repo.data["last_error"], "backup")
        auto = next(x for x in repo.data["backups"] if x["kind"] == "auto")
        age = (clock() - datetime.fromisoformat(auto["at"])).total_seconds()
        check(0 <= age <= 300, "backup_age")
        report["oldest_backup_s"] = max(report["oldest_backup_s"], round(age, 3))
        if drill:
            check(auto["epoch"] > 0, "snapshot")
            repo.drill(auto, "system")
            result = auto["drill"]
            check(result["consistent"] and result["seconds"] <= 3600, "restore")
            report["drills"] += 1
            report["max_restore_s"] = max(report["max_restore_s"], result["seconds"])


def run(folder, smoke):
    check(__debug__, "assertions_required")
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(
        status="preparing",
        target_seconds=60 if smoke else WEEK,
        passed_168h=False,
        synthetic=True,
        loopback_https=True,
        cycles=0,
        writes=0,
        verified_reads=0,
        drills=0,
        max_restore_s=0,
        oldest_backup_s=0,
        max_gap_s=0,
        elapsed_s=0,
    )
    record(folder, report)
    try:
        with tempfile.TemporaryDirectory(prefix="storage-soak-") as work:
            home = Path(work) / "service"
            site = lab.profile()
            with lab.lab(home, site) as first:
                lab.initialize(first)
                lab.shipment(first, "EVIDENCE", str(uuid4()), 600)
                secret = first.people["agent1"][1]
                configure(first, Path(work) / "objects")
                # A failed transfer must leave the source intact, even across a restart.
                from unittest.mock import patch
                from pilot.object_store import Store

                with first.env.freeze, patch.object(Store, "put", side_effect=OSError("isolated fault")):
                    check(vault.process(first.repo), "migration")
                    with psycopg.connect(first.env.owner) as c:
                        check(vault.summary(c, first.repo)["failed"] == 1, "missing_alert")
            with lab.lab(home, site, first=False) as service:
                client = enroll(service, secret)
                until = time.monotonic() + 60
                while True:
                    with psycopg.connect(service.env.owner) as c:
                        if not vault.summary(c, service.repo)["pending"]:
                            break
                    check(time.monotonic() < until, "recovery")
                    time.sleep(1)
                start = last = time.monotonic()
                base = clock()
                report.update(status="running", start=base.isoformat())
                next_drill = next_write = 0
                while True:
                    tick = time.monotonic()
                    elapsed = tick - start
                    gap = tick - last
                    check(0 <= gap <= LIMIT and abs((clock() - base).total_seconds() - elapsed) <= 30, "gap")
                    report["max_gap_s"] = round(max(gap, report["max_gap_s"]), 3)
                    last = tick
                    path = URL + "orders?q=EVIDENCE&page=1&exact=1"
                    response = client.get(path)
                    if response.status_code == 401:
                        client = enroll(service, secret)
                        response = client.get(path)
                    check(ok(response)["total"] == 1, "https")
                    if elapsed >= next_write:
                        key = str(uuid4())
                        value = dict(MANUAL, order_no="SAMPLE-" + str(report["writes"]))
                        check(cmd(client, "create", value, command=key)["count"] == 1, "write")
                        check(cmd(client, "create", value, command=key)["replayed"], "replay")
                        report["writes"] += 1
                        next_write = elapsed + (25 if smoke else 600)
                    check(
                        ok(client.get(URL + "orders?q=&page=1"))["total"] == report["writes"] + 1, "duplicate"
                    )
                    report["verified_reads"] += originals(service)
                    drill = elapsed >= next_drill
                    sample_backup(service, report, drill)
                    if drill:
                        next_drill = elapsed + 6 * 3600
                    report.update(cycles=report["cycles"] + 1, elapsed_s=int(elapsed))
                    record(folder, report)
                    if elapsed >= report["target_seconds"]:
                        break
                    time.sleep(max(0, (15 if smoke else 60) - (time.monotonic() - tick)))
                with service.env.freeze:
                    point = service.repo.backup("manual")
                    service.repo.drill(point, "system")
                    check(point["drill"]["consistent"] and point["drill"]["seconds"] <= 3600, "final_restore")
                    report["max_restore_s"] = max(report["max_restore_s"], point["drill"]["seconds"])
                    report["drills"] += 1
        report.update(
            status="smoke_passed" if smoke else "passed",
            passed_168h=not smoke and report["elapsed_s"] >= WEEK,
        )
    except BaseException as exc:
        report.update(status="failed", failure=type(exc).__name__)
        record(folder, report)
        raise
    record(folder, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.output, args.smoke)))
    except Exception as exc:
        import traceback

        print(
            "Stopped",
            type(exc).__name__,
            [(Path(x.filename).name, x.lineno) for x in traceback.extract_tb(exc.__traceback__)[-6:]],
        )
        sys.exit(1)
