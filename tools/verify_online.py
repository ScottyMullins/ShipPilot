"""Verify the Windows online build and the shared service without any live login or provider."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from tools.baseline_report import BASE, read, require
from tools.verify_baseline import PY, external_temp, run, settings

BROWSER = {
    "partial-receipt-held", "restart-no-resubmit", "exactly-one-order",
    "same-command-restored", "receipt-clears-intent", "service-probes",
    "manage-english", "chinese-status", "offline-warning", "no-automatic-login",
    "manage-shared-weight", "risk-english", "risk-shared-weight", "supervisor-cloud",
    "risk-review-only", "no-simulation", "preview-only", "consent-required", "consent-cleared",
    "accepted", "server-only", "quota-manual", "same-job", "draft-retained", "feedback-persists",
    "no-repeat", "outage-stays-visible", "read-only-recovery", "independent-sign-out", "same-origin", "no-browser-errors",
    "region-default", "region-marketplaces", "region-invalid", "region-reload", "region-zh",
    *("region-" + code for code in "US GB CA AU JP SG FR DE CN RU KR HK".split()),
    *(f"{area}-{width}" for area in ("login", "review", "region") for width in (1360, 768, 360, 320)),
}


def verify_service_results(xml):
    cases = list(ET.parse(xml).iter("testcase"))
    online = [c for c in cases if c.get("classname") == "tests.test_online_service"]
    mobile = [c.get("name") for c in cases if c.get("classname") == "tests.mobile_online"]
    regional = [c.get("classname") for c in cases if c.get("classname") in ("tests.markets_flow", "tests.region_flow")]
    require(regional.count("tests.markets_flow") == 28 and regional.count("tests.region_flow") == 29,
            "Regional settings checks changed")
    require(len(online) == 13 and len(online) + len(mobile) + len(regional) == len(cases), "Unexpected online service suite")
    require(all(not list(c) for c in cases), "Failed or skipped service test")
    require(sorted(mobile) == read(BASE / "tests/baseline/mobile-v1.json"), "Mobile API checks changed")
    return len(online), len(mobile), len(regional)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", required=True, type=Path)
    parser.add_argument("--window-tests", action="store_true", help="Include WebView2 integration with test pages")
    args = parser.parse_args()
    require(Path.cwd().resolve() == BASE, "Run from the repository root")
    out = args.reports.resolve()
    out.mkdir(exist_ok=False, parents=True)
    temp = Path(os.environ.get("RUNNER_TEMP") or Path(os.environ["LOCALAPPDATA"]) / "Temp")
    temp.mkdir(exist_ok=True, parents=True)
    xml = out / "online.xml"
    with TemporaryDirectory(prefix="sp-online-", dir=temp) as folder:
        env = settings()
        env.update(external_temp(Path(folder)))
        desktop = [*PY, "tools.build_online", "--out", str(out / "client")]
        if args.window_tests:
            desktop.append("--window-tests")
        run(out, "client", desktop, env)
        if args.window_tests:
            run(out, "input-window", [*PY, "tools.verify_review_window"], env)
            require("PASS WebView2 composition" in (out / "input-window.log").read_text("utf8"),
                    "WebView2 input fixture did not report completion")
        run(out, "online", [*PY, "pytest", "-q", "-W", "error", "-p", "no:cacheprovider",
                            "tests/test_online_service.py", "tests/mobile_online.py",
                            "tests/region_flow.py", "tests/markets_flow.py",
                            "--basetemp=" + str(Path(folder) / "t"), "--junitxml=" + str(xml)], env)
        run(out, "online-ui", [*PY, "tools.hosting_walk", str(out / "browser"), "--online"], env)
    service, mobile, regional = verify_service_results(xml)
    ui = read(out / "browser/checks.json")
    require(ui["simulated"] is True and ui["provider"] == "stub", "Not an isolated provider")
    require(set(ui["notes"]) == BROWSER and len(ui["notes"]) == len(BROWSER), "Missing UI check")
    require("PASS 39 online client policy checks" in (out / "client.log").read_text("utf-8"),
            "Missing desktop check")
    result = dict(desktop_policy=39, webview2=args.window_tests, service=service, mobile=mobile, regional=regional, browser=len(BROWSER),
                  simulated=True, provider="stub", live_login=False)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
