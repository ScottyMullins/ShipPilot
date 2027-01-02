"""One bounded sender per hosted site. A crash, timeout or lost receipt never causes an automatic resend."""

import secrets
import threading
import time
from contextlib import contextmanager

from core.common import Problem, require
from pilot import advice_model as model
from pilot import business_store, enterprise, inspection_risk, recognition
from pilot import inspection as api
from pilot import inspection_store as store


@contextmanager
def transaction(repo):
    with repo.env.freeze.shared(), repo.env.business_pool.checkout() as c:
        c.execute("set local lock_timeout='5s'")
        c.execute("set local statement_timeout='60s'")
        yield c


def lock(c, job):
    c.execute("select pg_advisory_xact_lock_shared(580223,240)")
    ref = c.execute("select ref from ship_inspection.inspection_job where id=%s", (job,)).fetchone()[0]
    c.execute("select pg_advisory_xact_lock(262,hashtext(%s))", (ref,))
    return store.load(c, job)


def refresh(c, repo, t):
    if repo.enterprise:
        require(enterprise.reconcile(c) == enterprise.stamp(repo), 403, "SITE_MISMATCH")
    cfg = business_store.config(c)
    api.actor_ok(repo, cfg, t["actor"], t["account"])
    return api.check_scope(c, repo, cfg, t)


def finish(repo, job, state, **payload):
    with transaction(repo) as c:
        body, events = lock(c, job)
        if events[-1]["state"] not in store.ACTIVE:
            return
        if state == "DONE":
            try:
                refresh(c, repo, body["permit"])
            except Problem:
                state, payload = "WITHHELD", dict(issue="INSPECT_CHANGED")
        store.record(c, job, state, **payload)
        repo.change()


def send(repo, job):
    reference = "business:" + job
    reserved = False
    try:
        # Decode outside the send transaction, then recheck the authorization under the order lock.
        with transaction(repo) as c:
            row = c.execute(
                "select payload from ship_inspection.inspection_job where id=%s", (job,)
            ).fetchone()
            t = row[0]["permit"]
            doc = refresh(c, repo, t)
            photos, views = api.render(repo, c, doc, t["claim"], t["selection"])
            require(t["views"] == views, 409, "AI_PREVIEW")
        with transaction(repo) as c:
            body, events = lock(c, job)
            if events[-1]["state"] != "QUEUED":
                return
            require(not repo.stopped.is_set(), 409, "INSPECT_CHANGED")
            require(body["permit"] == t and t["expires"] > time.time(), 409, "INSPECT_EXPIRED")
            doc = refresh(c, repo, t)
            limit = api.budget(repo, store.policy(c)["daily"], True)["limit"]
            repo.meter.book(reference, limit)
            reserved = True
            store.record(c, job, "SENDING")
            repo.change()
        # No database or snapshot lock is held while awaiting the remote service.
        result = model.cloud(photos, business=True)
        repo.meter.finish(reference, result["usage"], True)
        reserved = False
        answer = inspection_risk.report(doc, t["claim"], views, result)
        finish(repo, job, "DONE", result=answer)
    except (Problem, model.ProviderError) as exc:
        if reserved:
            repo.meter.finish(reference, getattr(exc, "usage", None), False)
        reason = exc.code if isinstance(exc, Problem) else str(exc)
        permitted = recognition.FAILURES | {
            "INSPECT_EXPIRED",
            "BIZ_STALE",
            "BIZ_HOLD",
            "INSPECT_BUSY",
            "VAULT_READ",
            "AI_DISABLED",
            "INSPECT_OFF",
            "INSPECT_CHANGED",
            "BIZ_DENIED",
            "BIZ_DIGEST",
            "AI_PREVIEW",
        }
        finish(repo, job, "FAILED", issue=reason if reason in permitted else "INSPECT_CHANGED")
    except Exception:
        # Keep any uncertain charge reserved. Do not log provider payloads or exceptions.
        finish(repo, job, "INTERRUPTED", issue="INSPECT_UNKNOWN")


def run(repo):
    while not repo.stopped.is_set():
        repo.inspection_wake.wait()
        repo.inspection_wake.clear()
        try:
            while not repo.stopped.is_set():
                with transaction(repo) as c:
                    jobs = store.active(c)
                if not jobs:
                    break
                job, state = jobs[0]
                if state == "SENDING":
                    finish(repo, job, "INTERRUPTED", issue="INSPECT_UNKNOWN")
                else:
                    send(repo, job)
        except Exception:
            repo.inspection_fault.set()
            return


def prepare(repo):
    repo.inspection_key = secrets.token_bytes(32)
    repo.inspection_slot = threading.BoundedSemaphore(2)
    repo.inspection_fault = threading.Event()
    repo.inspection_wake = threading.Event()
    with transaction(repo) as c:
        if store.exists(c):
            store.reconcile(c)
            for job, _ in store.active(c):
                store.record(c, job, "INTERRUPTED", issue="INSPECT_UNKNOWN")
                repo.change()


def start(repo):
    worker = threading.Thread(name="business-inspection", target=run, args=(repo,), daemon=True)
    worker.start()
    return worker
