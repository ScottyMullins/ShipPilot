"""Validate the selected simulator suites without exporting private test attachments."""
import json
import sys
from pathlib import Path


def cases(node):
    if node.get("nodeType") == "Test Case":
        yield node["name"].split("(")[0], node.get("result", "").lower()
    for child in node.get("children", []):
        yield from cases(child)


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text())
    results = [case for top in data["testNodes"] for case in cases(top)]
    names = {name for name, _ in results}
    required = {"testHeartbeatIsBoundedAndResets", "testTrustErrorsCannotRetry",
                "testRecoveryRequiresMatchingAccountRoleAndSubject", "testRetryUsesSameReadAndNeverReplaysLogin",
                "testOnlineEntryHasNoOfflineBypass", "testRoleMatrixAndMandatoryChange",
                "testLostResponseRetriesIdenticalRequestAndDoesNotDuplicate",
                "testConflictKeepsDraftExpiryClearsSession", "testRejectUnsafeOriginBeforeSending",
                "testRotationInvalidatesOldCookieAndLogoutForgetsNewCookie",
                "testInspectorMarkUsesInclusiveBoundsAndReviewerGetsAdvice", "testEveryTextExistsInBothLanguages"}
    if required - names or any(result != "passed" for _, result in results):
        raise SystemExit(f"Missing {sorted(required - names)}, unsuccessful {[n for n, r in results if r != 'passed']}")
    print(f"Verified {len(results)} simulator cases with no failures or skips.")
