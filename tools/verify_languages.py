"""Verify fresh English profiles, opt-in Chinese and unchanged form values."""

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.baseline_report import BASE, read, require
from tools.verify_baseline import external_temp, run, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", required=True, type=Path)
    out = parser.parse_args().reports.resolve()
    require(BASE == Path.cwd().resolve(), "Run from the repository root")
    out.mkdir(parents=True, exist_ok=False)
    parent = Path(os.environ.get("RUNNER_TEMP") or Path(os.environ["LOCALAPPDATA"]) / "Temp")
    parent.mkdir(exist_ok=True, parents=True)
    py = [sys.executable, "-B", "-u", "-m"]
    with TemporaryDirectory(prefix="sp-language-", dir=parent) as folder:
        env = settings()
        env.update(external_temp(Path(folder)))
        run(out, "desktop", [*py, "pytest", "-q", "-W", "error", "-p", "no:cacheprovider",
                             "tests/test_languages.py", "--junitxml=" + str(out / "desktop.xml")], env)
        run(out, "web", [*py, "tools.hosting_walk", str(out / "web"), "--languages"], env)
    checks = read(out / "web/language-checks.json")
    require(checks == read(BASE / "tests/baseline/languages.json"), "Language checks changed")
    import xml.etree.ElementTree as ET

    cases = list(ET.parse(out / "desktop.xml").iter("testcase"))
    require(len(cases) == 4 and all(not list(x) for x in cases), "Desktop checks missing or skipped")
    result = dict(desktop=len(cases), browser=len(checks), simulated=True)
    (out / "result.json").write_text(json.dumps(result) + "\n", encoding="utf8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
