"""Bounded, aggregate observations. No device identifiers, subjects or network addresses."""

from collections import deque
from threading import Lock
from time import monotonic

from core.common import now, utc

CLIENTS = ("windows", "android", "ios")


class LinkHealth:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.lock = Lock()
        self.samples = {key: deque(maxlen=120) for key in CLIENTS}

    def observe(self, platform, status, elapsed):
        if platform not in CLIENTS:
            return
        with self.lock:
            self.samples[platform].append((self.clock(), utc(now()), status == 200,
                                           min(60000, max(0, int(1000 * elapsed)))))

    def report(self):
        result = {}
        with self.lock:
            clock = self.clock()
            for client, items in self.samples.items():
                rows = [v for v in items if clock - v[0] <= 3600]
                latencies = sorted(r[3] for r in rows)
                previous = rows[-1] if rows else None
                result[client] = dict(
                    probes=len(rows), successful=sum(v[2] for v in rows),
                    last=previous[1] if previous else None,
                    p95_ms=latencies[(len(rows) * 95 - 1) // 100] if rows else None,
                    state=("unknown" if not previous or clock - previous[0] > 150 else
                           "warning" if not previous[2] or previous[3] >= 2000 else "ok"),
                )
        return result
