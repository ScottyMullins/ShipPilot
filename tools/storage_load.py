"""Measure indexed order search, timeline paging and committed writes on an isolated database."""

import argparse
import json
import math
import secrets
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import psycopg

from pilot import business_orders as orders, business_store, persist_pg
from pilot.storage_gate import write_lock


def measure(rows=1_000_000, clients=50, rounds=20):
    if not 1 <= clients <= min(70, rows) or not 1 <= rounds <= 500 or rows > 5_000_000:
        raise ValueError("invalid load parameters")
    with tempfile.TemporaryDirectory(prefix="synthetic-storage-") as work:
        if shutil.disk_usage(work).free < rows * 3000 + 2**30:
            raise RuntimeError("Insufficient test space")
        with persist_pg.cluster(Path(work) / "db", secrets.token_hex(32)) as owner:
            with psycopg.connect(owner) as c:
                business_store.create(c)
                c.execute(
                    """insert into ship_business.biz_order (ref,revision,state,document,batch)
                  select 'LD-'||i,1,'READY',jsonb_build_object('order_no','LD-'||i,'revision',1,
                    'details',jsonb_build_object('tracking_no','T-'||i,'quantity',1,'product','sample'),
                    'claims','{}'::jsonb),%s::uuid from generate_series(1,%s::integer) as i""",
                    (uuid4(), rows),
                )
                c.execute("analyze ship_business.biz_order")
                from pilot import vault, object_store

                cfg = dict(
                    site=uuid4().hex,
                    namespace=uuid4().hex,
                    kind="local",
                    path=str(Path(work).resolve()),
                    quota=2**30,
                    reserve=2**20,
                    days=0,
                )
                with object_store.generation(owner, Path(work), secrets.token_bytes(32), None):
                    object_store.attach(c, object_store.Store(cfg, secrets.token_bytes(32)))
                    vault.create(c)
                    vault.reconcile(c)
            ready = Barrier(clients, timeout=90)

            def client(j):
                times = {"lookup": [], "save": [], "timeline": []}
                with psycopg.connect(owner) as db:
                    ready.wait()
                    for i in range(rounds):
                        ref = "LD-" + str(1 + (j + i * 7919) % rows)
                        start = time.perf_counter()
                        with db.transaction():
                            result = orders.listing(db, ref, 1, exact=True)
                            if result["total"] != 1 or orders.get(db, ref)["order_no"] != ref:
                                raise RuntimeError("lookup")
                        times["lookup"].append(time.perf_counter() - start)
                        own = "LD-" + str(j + 1)
                        start = time.perf_counter()
                        with db.transaction():
                            write_lock(
                                db,
                                "command",
                                dict(action="edit", command=str(uuid4()), value=dict(ref=own)),
                                str(j),
                            )
                            update = db.execute(
                                """update ship_business.biz_order set revision=revision+1,
                                document=jsonb_set(document,'{revision}',to_jsonb(revision+1)),changed=clock_timestamp()
                                where ref=%s and revision=%s returning revision""",
                                (own, i + 1),
                            ).fetchone()
                            if update != (i + 2,):
                                raise RuntimeError("lost write")
                        times["save"].append(time.perf_counter() - start)
                        if not i:
                            ready.wait()
                            start = time.perf_counter()
                            with db.transaction():
                                first = orders.listing(db, "", 1)
                                if first["total"] != rows or len(first["items"]) != min(rows, 30):
                                    raise RuntimeError("timeline")
                            times["timeline"].append(time.perf_counter() - start)
                return times

            with ThreadPoolExecutor(clients) as pool:
                result = list(pool.map(client, range(clients)))
            with psycopg.connect(owner) as c:
                counts = c.execute("select count(*),sum(revision-1) from ship_business.biz_order").fetchone()
                if counts != (rows, clients * rounds):
                    raise RuntimeError("write total")
            report = dict(
                rows=rows, clients=clients, workload="PostgreSQL, isolated synthetic orders", metrics={}
            )
            for field in result[0]:
                values = sorted(t for entry in result for t in entry[field])
                report["metrics"][field] = dict(
                    count=len(values),
                    p95_ms=round(1000 * values[math.ceil(0.95 * len(values)) - 1], 3),
                    maximum_ms=round(1000 * max(values), 3),
                )
            report["passed"] = all(m["p95_ms"] <= 2000 for m in report["metrics"].values())
            return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    report = measure(2000, 4, 3) if args.smoke else measure()
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps(report))
    raise SystemExit(0 if report["passed"] else 1)
