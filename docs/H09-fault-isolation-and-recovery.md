# Isolate failed components and recover safely

[Engineering guides](README.md) · [简体中文](H09-fault-isolation-and-recovery.zh-CN.md)

When assistance stops responding, check the receipt, deadline and latest case revision before repeating any action. A received parcel can continue through manual review. Prioritize overdue cases and those due in the next hour.

## Continue within the available scope

| Component isolated | Safe handling |
| --- | --- |
| Analysis queue | Stop dispatch and route unresolved tasks for manual review. Recheck the latest state for recently completed work. |
| Image model | Compare visible waybill, seal and original frames manually. Request specific missing views. |
| Relationship lookup | Use the previous supported query when available. Keep unverified associations pending. |
| Timestamp provider | Preserve the pending request. Keep receipt and capture times distinct from a third-party issuance time. |

Existing package access still requires valid authorization. A changed case may invalidate the old grant. Obtain review of the latest version before issuing a replacement.

## Restore only tested components

One account administrator selects the affected components, checks any wider service suspension and runs the recovery probes. If any selected check fails, leave the selected group isolated and investigate. A second administrator checks the request ID, scope, reason, time, backlog and probe results independently. A stale request, restart or role change requires another status check.

After recovery, confirm the backlog advances once per task. A supervisor reviews timestamp requests by evidence ID, station, receipt time and manifest digest. Keep unconfirmed issuance pending. Record the last successful event, unresolved cases and responsible person in the [on-call handover](../ops/oncall.md).
