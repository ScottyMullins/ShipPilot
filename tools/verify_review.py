"""Reconcile a frozen set of order, evidence, text input and region checks."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from tools.baseline_report import BASE, read, require
from tools.verify_baseline import PY, external_temp, run, settings

FILES = ["tests/s1_" + name + ".py" for name in ("cases", "receipts", "regions", "browser")]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, required=True)
    out = parser.parse_args().reports.resolve()
    require(Path.cwd().resolve() == BASE, "Run from the repository root")
    out.mkdir(exist_ok=False, parents=True)
    inventory = read(BASE / "tests/baseline/review.json")
    parent = Path(os.environ.get("RUNNER_TEMP") or Path(os.environ["LOCALAPPDATA"]) / "Temp")
    xml = out / "review.xml"
    with TemporaryDirectory(prefix="s1-", dir=parent) as folder:
        env = settings()
        env.update(external_temp(Path(folder)))
        run(out, "adapters", ["node", "--test", "--test-reporter=tap",
                             "tests/s1-region-client.cjs", "tests/s1-integrity.cjs",
                             "tests/s1-r2-cases.cjs", "tests/s1-r2-proof.cjs"], env)
        rows = (out / "adapters.log").read_text("utf8").splitlines()
        names = sorted(row.split(" - ", 1)[1] for row in rows if row.startswith("ok ") and " - " in row)
        require(names == inventory["adapters"] and "# skipped 0" in rows and "# todo 0" in rows
                and "# cancelled 0" in rows, "Adapter coverage changed")
        run(out, "review", [*PY, "pytest", "-s", "-q", "-W", "error", "-p", "no:cacheprovider",
                           "--tb=short", *FILES, "--basetemp=" + str(Path(folder) / "t"),
                           "--junitxml=" + str(xml)], env)
        cases = list(ElementTree.parse(xml).iter("testcase"))
        actual = sorted(c.attrib["classname"] + "::" + c.attrib["name"] for c in cases)
        require(actual == inventory["cases"] and all(not list(c) for c in cases),
                "Review inventory changed or skipped")
        run(out, "regional", [*PY, "tests.s1_regions"], env)
        labels = [line[5:] for line in (out / "regional.log").read_text("utf8").splitlines()
                  if line.startswith("PASS ")]
        require(sorted(labels) == inventory["regional"], "Regional browser coverage changed")
    result = dict(cases=len(actual), adapters=len(names), regional_browser=len(labels),
                  simulated=True, physical_devices=False)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
