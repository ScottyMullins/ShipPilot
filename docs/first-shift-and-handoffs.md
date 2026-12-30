# First-shift duty and cross-role handoffs

[Engineering guides](README.md) · [简体中文](first-shift-and-handoffs.zh-CN.md)

When the primary camera stops writing, prevent the next parcel from entering while preserving the current recording and transaction. Use the WH1 engineering drill to verify that a supervisor can register the fault and a second person can independently approve recovery.

## Prove the station is ready

1. At ST-03, start the simulated interruption. Check the alert owner, first occurrence, affected parcel and last receipt. Claim the alert.
2. Repeat the failed scenario first. Inspect the affected orders. Then run the normal retest and compare the two parcels' locked weights, first frames, binding revisions and four recordings.
3. A different supervisor checks the passing result within five minutes. Retest after expiry, a new occurrence, a configuration change or a different pilot batch. An interrupted new test invalidates the prior result.
4. Check the station permit before accepting new work. A stopped limited batch requires [fresh checks and approval](pilot-rehearsal.md).

## Transfer unresolved work

Finish the active parcel before initiating a handover. The receiving supervisor checks the station, first alert time, outstanding evidence and recent actions, then accepts. Until acceptance the original lead can withdraw the request. Pending alerts follow the new owner, who must claim and retest them. Handover does not issue a new permit.

Keep the signed export and separately trusted public-key fingerprint. Verify the report with `.\.venv\Scripts\python.exe -m pilot.verify_report $report --key $pin` after setting the two variables. Check the [shift contract](../contracts/shift.json) and replay the synthetic chain with `.\verify-shift.cmd --shift-only --ui --reports artifacts/shift-local`.
