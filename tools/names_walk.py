"""Name the warehouse, the shop and the stations in a real browser: setup, every page, a change and its record."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from lab.server import serve
from phase3.runtime import running
from pilot.persist_service import Repository, locked


def walk(output):
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="names-") as folder:
        home = Path(folder)
        with locked(home), Repository(home).live() as env, serve(env.app) as url, running(env):
            subprocess.run(
                ["node", "tests/names-ui.cjs"],
                check=True,
                timeout=300,
                env=dict(
                    os.environ, NAMES_URL=url, NAMES_SETUP=env.accounts.bootstrap, NAMES_REPORT=str(output)
                ),
            )
    return json.loads((output / "checks.json").read_text("utf8"))


if __name__ == "__main__":
    walk(Path(sys.argv[1]))
