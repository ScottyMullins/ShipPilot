"""Two independent HTTPS workstations on a disposable site. Stub only the provider transport."""

import base64
import json
import os
import ssl
import subprocess
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import httpx
import psycopg

from pilot import advice_model as model
from pilot.trade_write import generate
from tests.advice_flow import envelope
from tests.recognition_flow import USAGE
from tools.advice_sample import samples
from tools.baseline_report import require


def exercise(env, users, url, ca, child, ledger):
    require(url.startswith("https://127.0.0.1:"), "Not an isolated HTTPS fixture")
    with env.freeze, psycopg.connect(env.owner) as db:
        generate(db, 773, "2026-06-01", 1000)
        env.repo.change()
    # Submit from the service desk. Use a separate cookie jar from the two browser profiles.
    with httpx.Client(
        base_url=url, trust_env=False, verify=ssl.create_default_context(cafile=str(ca)),
        headers={"X-Workbench": "1", "Origin": url}, timeout=90
    ) as service:
        require(service.post("/identity/login", json=users["service"]).status_code == 200, "Service sign-in")
        service.headers["X-User"] = users["service"]["username"]
        require(service.get("/lab/state").json().get("hosted") is True, "Missing hosted status")
        state = service.get("/dossier/state?source=SIM&oid=1").json()
        command = str(uuid4())
        body = dict(
            source="SIM", oid=state["oid"], version=state["version"], revision=state["revision"],
            action="submit", cid="1", command_id=command, note="Synthetic return. Review the photo.",
            image=base64.b64encode(samples()[0]).decode("ascii"),
        )
        result = service.post("/dossier/actions", json=body, headers={"Idempotency-Key": command})
        require(result.status_code == 200, f"Evidence submission {result.status_code}")
        require(service.get("/advice/state?source=SIM&oid=1&cid=1").status_code == 403, "Service role escalation")
        require(service.post("/identity/logout", json={}).status_code == 200, "Service sign-out")
    print("PASS service submitted evidence over HTTPS", flush=True)
    calls = []
    endpoint = "https://astra.invalid/v1/chat/completions"

    def provider(request):
        require(request.method == "POST" and str(request.url) == endpoint, "Wrong model destination")
        data = json.loads(request.content)
        require(data["model"] == "gpt-6.3-astra" and data["reasoning_effort"] == "xhigh", "Model drift")
        content = data["messages"][1]["content"]
        require(len(content) == 2 and content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"),
                "Expected one image")
        jpeg = base64.b64decode(content[1]["image_url"]["url"].split(",")[1], validate=True)
        require(jpeg.startswith(b"\xff\xd8") and b"MO-00000001" not in request.content
                and b"Synthetic return" not in request.content, "Evidence privacy")
        calls.append(len(jpeg))
        return httpx.Response(200, json=dict(envelope(), usage=USAGE, reasoning_effort="xhigh"))

    transport = httpx.MockTransport(provider)
    client = SimpleNamespace(
        Client=lambda **kw: httpx.Client(transport=transport, **kw), Timeout=httpx.Timeout,
        HTTPError=httpx.HTTPError, TimeoutException=httpx.TimeoutException,
    )
    previous = ledger.summary()
    # One prior, metered request is seeded by the hosting fixture. The second uses the day's quota.
    with (
        patch.object(model, "httpx", client),
        patch.object(model, "_CREDENTIALS", (endpoint, "synthetic-only")),
        patch.dict(os.environ, SHIP_AI_CLOUD="1", SHIP_AI_DAILY="2"),
    ):
        subprocess.run(["node", "tests/online-ui.cjs"], check=True, timeout=420, env=child)
    final = ledger.summary()
    require(len(calls) == 1 and final["today"] == previous["today"] + 1, "Duplicate or missing provider call")
    require(final["tokens"] == previous["tokens"] + 320, "Usage not recorded exactly once")
    print("PASS single Astra request with xhigh, preview only, usage counted once", flush=True)
