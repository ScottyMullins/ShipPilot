"""Read-only post-switch check through the existing local Nginx TLS virtual host."""

import hashlib
import json
import re
import subprocess
from pathlib import Path

from pilot.hosted import domain
from tools.baseline_report import require

PUBLIC = Path(__file__).resolve().parents[1] / "public"


def check(get, public=PUBLIC):
    status = json.loads(get("/identity/status"))
    require(status.get("secure") is True and status.get("setup") is False
            and status.get("hosted") is True and "user" in status and status["user"] is None
            and "names" not in status, "Online sign-in contract failed")
    page = get("/")
    require(page == (public / "index.html").read_bytes(), "Unexpected web build")
    files = re.findall(r'(?:src|href)="(/assets/[A-Za-z0-9_.-]+\.(?:css|js))"', page.decode("utf8"))
    require(any(f.endswith(".js") for f in files) and any(f.endswith(".css") for f in files),
            "Missing entry points")
    for name in files:
        require(hashlib.sha256(get(name)).digest() == hashlib.sha256((public / name[1:]).read_bytes()).digest(),
                "Web asset mismatch")


def main():
    site = json.loads(Path("/etc/shippilot/site.json").read_bytes())
    host = domain(site["domain"])

    def get(path):
        return subprocess.run(
            ["curl", "--disable", "--silent", "--show-error", "--fail", "--noproxy", "*",
             "--max-time", "15", "--max-filesize", "4194304", "--resolve", f"{host}:443:127.0.0.1",
             f"https://{host}{path}"], stdout=subprocess.PIPE, check=True, timeout=20,
        ).stdout

    check(get)
    print("PASS HTTPS sign-in, page and entry assets")


if __name__ == "__main__":
    main()
