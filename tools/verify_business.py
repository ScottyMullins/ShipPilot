"""Run the closed-by-default business desk on an isolated database and loopback HTTPS."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.baseline_report import BASE, junit, read, require, same
from tools.verify_baseline import PY, external_temp, run, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, required=True)
    out = parser.parse_args().reports.resolve()
    require(BASE == Path.cwd().resolve(), "Run from the repository root")
    out.mkdir(parents=True, exist_ok=False)
    inventory = read(BASE / "tests/baseline/v2.4.0.json")
    parent = Path(os.environ.get("RUNNER_TEMP") or os.environ.get("TEMP") or "/tmp")
    xml = out / "business.xml"
    with TemporaryDirectory(prefix="sp24-", dir=parent) as folder:
        env = settings()
        env.update(external_temp(Path(folder)))
        run(out, "orders", [*PY, "pytest", "-q", "-W", "error", "-p", "no:cacheprovider",
                            "--tb=short", "tests/business_files.py", "tests/business_flow.py",
                            "tests/backup_schedule.py",
                            "--basetemp=" + str(Path(folder) / "t"), "--junitxml=" + str(xml)], env)
        count = junit(xml, inventory["tests"])
        run(out, "desk", [*PY, "tools.hosting_walk", str(out / "ui"), "--business"], env)
        names = read(out / "ui/local.json") + read(out / "ui/business.json")
        same(inventory["browser"], names, "Business browser checks")
        require(len(set(names)) == len(names) > 0, "Missing or duplicate checks")
    result = dict(version="2.4.0", tests=count, browser=len(names), synthetic=True, hardware=False,
                  integrations=False, loopback_https=True)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
