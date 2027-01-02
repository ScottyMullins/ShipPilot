"""A waiting snapshot blocks new participants. Other sites keep independent gates."""

import threading
from contextlib import contextmanager

from core.common import require


class Gate:
    def __init__(self):
        self.ready = threading.Condition()
        self.writers = 0
        self.taken = False
        self.readers = 0

    def acquire(self, blocking=True, timeout=-1):
        with self.ready:
            self.writers += 1
            try:
                if not self.ready.wait_for(
                    lambda: not self.taken and not self.readers,
                    0 if not blocking else None if timeout < 0 else timeout,
                ):
                    return False
                self.taken = True
                return True
            finally:
                self.writers -= 1
                self.ready.notify_all()

    def release(self):
        with self.ready:
            if not self.taken:
                raise RuntimeError("Gate is not locked")
            self.taken = False
            self.ready.notify_all()

    def locked(self):
        with self.ready:
            return self.taken or self.readers > 0

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *exc):
        self.release()

    @contextmanager
    def shared(self):
        with self.ready:
            require(self.ready.wait_for(lambda: not self.writers and not self.taken, 60), 503, "BIZ_BUSY")
            self.readers += 1
        try:
            yield
        finally:
            with self.ready:
                self.readers -= 1
                self.ready.notify_all()


def write_lock(c, route, data, name):
    """Configuration and multi-order changes exclude all other writers. Single orders can overlap."""
    action = data.get("action")
    single = route == "command" and action not in ("configure", "import", "undo", "inspect-policy", "inspect-send")
    if not single and route not in ("begin", "part", "abandon", "preview", "inspect-preview", "inspect-view"):
        c.execute("select pg_advisory_xact_lock(580223,240)")
        return
    c.execute("select pg_advisory_xact_lock_shared(580223,240)")

    def lock(kind, text):
        if isinstance(text, str):
            c.execute("select pg_advisory_xact_lock(%s::int, hashtext(%s))", (kind, text))

    if route in ("inspect-preview", "inspect-view"):
        lock(262, data.get("ref"))
    if single:
        lock(261, data.get("command"))
        value = data.get("value")
        if isinstance(value, dict):
            if action == "create":
                name = value.get("order_no")
                from pilot.business_import import identifier

                lock(262, identifier(name))
            else:
                lock(262, value.get("ref"))
    elif route == "begin":
        lock(263, name)
        lock(262, data.get("ref"))
    elif route in ("part", "abandon"):
        uid = data.get("upload")
        if isinstance(uid, str):
            record = c.execute(
                "select ref from ship_business.biz_upload where id=%s and actor=%s", (uid, name)
            ).fetchone()
            if record:
                lock(262, record[0])


class BusinessPool:
    """One PostgreSQL generation, never shared between customers. Session state is transaction-local."""

    def __init__(self, owner, capacity=16):
        from queue import LifoQueue

        self.owner = owner
        self.idle = LifoQueue(capacity)

    @contextmanager
    def checkout(self):
        from queue import Empty, Full
        import psycopg
        from time import monotonic

        db = None
        while db is None:
            try:
                created, prior = self.idle.get_nowait()
            except Empty:
                created = monotonic()
                db = psycopg.connect(self.owner, prepare_threshold=None)
            else:
                if prior.closed or monotonic() - created > 300:
                    prior.close()
                else:
                    db = prior
        try:
            with db.transaction():
                yield db
        except BaseException:
            db.close()
            raise
        else:
            try:
                self.idle.put_nowait((created, db))
            except Full:
                db.close()

    def close(self):
        from queue import Empty

        while True:
            try:
                _, db = self.idle.get_nowait()
            except Empty:
                return
            db.close()
