"""Synthetic HTTPS desk traffic. Each worker has a distinct account, session and order."""

import argparse
import json
import math
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from tests import enterprise_sites as lab
from tests.business_flow import URL, MANUAL, cmd, ok
from tests.storage_resilience import configure


def exercise(folder, count=50):
    assert __debug__ and 1 <= count <= 50
    with lab.lab(folder / "traffic", lab.profile()) as s:
        lab.initialize(s)
        configure(s, folder / "media")
        members = {}
        for i in range(count):
            name = f"desk{i:03d}"
            secret = lab.password()
            lab.create(s.env.accounts, s.admin, name, "SERVICE", secret)
            client = s.login(dict(username=name, password=secret))
            ok(client.post("/identity/password", json=dict(current=secret, password=lab.password())))
            members[name] = client
        manager = s.people["supervisor1"][0]
        cmd(manager, "configure", dict(enabled=True, revision=1, members=[*s.people, *members]))
        ready = Barrier(count, timeout=90)

        def worker(name):
            c = members[name]
            c.headers.update({"X-Business-Mode": "BUSINESS", "X-Business-Scope": "2"})
            token = str(uuid4())
            ref = "QA-" + name
            value = dict(MANUAL, order_no=ref)
            ready.wait()
            start = time.perf_counter()
            entry = cmd(c, "create", value, command=token)
            write = time.perf_counter() - start
            assert entry["ref"] == ref and not entry.get("replayed")
            assert cmd(c, "create", value, command=token)["replayed"]
            ready.wait()
            samples = []
            for _ in range(5):
                start = time.perf_counter()
                page = ok(c.get(URL + "orders", params=dict(page=1, exact=1, q=ref)))
                samples.append(time.perf_counter() - start)
                assert page["total"] == 1 and page["items"][0]["ref"] == ref
            return write, samples

        with ThreadPoolExecutor(count) as pool:
            rows = list(pool.map(worker, members))
        totals = ok(next(iter(members.values())).get(URL + "orders?q=&page=1"))
        assert totals["total"] == count

        def stats(values):
            values = sorted(values)
            return dict(
                samples=len(values),
                p95_ms=round(1000 * values[math.ceil(0.95 * len(values)) - 1], 3),
                max_ms=round(1000 * max(values), 3),
            )

        query = stats(t for _, samples in rows for t in samples)
        write = stats(t for t, _ in rows)
        return dict(
            synthetic=True,
            https="loopback",
            staff=count,
            orders=totals["total"],
            replayed=count,
            query=query,
            write=write,
            passed=query["p95_ms"] <= 2000 and write["p95_ms"] <= 2000,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Assertions required")
    with tempfile.TemporaryDirectory(prefix="traffic-") as folder:
        result = exercise(Path(folder))
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result))
    raise SystemExit(0 if result["passed"] else 1)
