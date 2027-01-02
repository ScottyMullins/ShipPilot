"""Require every business inspection test and the browser walk to complete without skips."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.baseline_report import BASE, junit, read, require
from tools.verify_baseline import PY, external_temp, run, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, required=True)
    out = parser.parse_args().reports.resolve()
    require(BASE == Path.cwd().resolve(), "Run from the repository root")
    out.mkdir(parents=True, exist_ok=False)
    known = read(BASE / "tests/baseline/v2.7.0.json")
    parent = Path(os.environ.get("RUNNER_TEMP") or os.environ.get("TEMP") or "/tmp")
    xml = out / "inspection.xml"
    with TemporaryDirectory(prefix="sp27-", dir=parent) as folder:
        env = settings()
        env.update(external_temp(Path(folder)))
        run(
            out,
            "inspection",
            [
                *PY,
                "pytest",
                "-q",
                "-W",
                "error",
                "-p",
                "no:cacheprovider",
                "--tb=short",
                "tests/business_inspection.py",
                "--basetemp=" + str(Path(folder) / "t"),
                "--junitxml=" + str(xml),
            ],
            env,
        )
        count = junit(xml, known["tests"])
    result = dict(
        version="2.7.0",
        tests=count,
        simulated=True,
        loopback_https=True,
        real_customers=False,
        live_provider=False,
        paid_calls=0,
        soak_included=False,
        hardware=False,
        integrations=False,
    )
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
