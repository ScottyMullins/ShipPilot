"""Verify sign-in, shared waiting, bilingual documents, own names, the line map and the main window against a fixed list."""

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from tools.baseline_report import BASE, read, require
from tools.verify_baseline import external_temp, run, settings

FILES = (
    "tests/access_flow.py",
    "tests/documents_flow.py",
    "tests/line_flow.py",
    "tests/names_flow.py",
    "tests/window_flow.py",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", required=True, type=Path)
    out = parser.parse_args().reports.resolve()
    require(BASE == Path.cwd().resolve(), "Run from the repository root")
    out.mkdir(parents=True, exist_ok=False)
    parent = Path(os.environ.get("RUNNER_TEMP") or Path(os.environ["LOCALAPPDATA"]) / "Temp")
    parent.mkdir(exist_ok=True, parents=True)
    xml = out / "access.xml"
    with TemporaryDirectory(prefix="sp-", dir=parent) as folder:
        env = settings()
        env.update(external_temp(Path(folder)))
        # Keep initdb's nested generation paths short even under a long Windows package TEMP.
        # Only hand pytest a fresh child of this invocation's private, disposable directory.
        args = ["pytest", "-q", "-W", "error", "-p", "no:cacheprovider", *FILES,
                "--basetemp=" + str(Path(folder) / "t"), "--junitxml=" + str(xml)]
        run(out, "access", [sys.executable, "-B", "-u", "-m", *args], env, timeout=1200)
    cases = list(ET.parse(xml).iter("testcase"))
    names = sorted(c.attrib["name"] for c in cases)
    require(all(not list(c) for c in cases), "A check failed or was skipped")
    require(names == read(BASE / "tests/baseline/v2.0.0.json"), "The list of checks changed")
    result = dict(checks=len(names), simulated=True)
    (out / "result.json").write_text(json.dumps(result) + "\n", encoding="utf8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
