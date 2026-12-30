# Pause services, switch versions and roll back

[Engineering guides](README.md) · [简体中文](H07-service-shutdown-and-rollback.zh-CN.md)

H07 controls the local business service and station components. For hosted Linux releases, use [the online upgrade procedure](ONLINE-UPGRADE.md). Keep business data, pending evidence and controls intact when changing code.

## Prepare the scope

Record current component versions, pending transfers, receipts and the affected stations. Pause new intake with a specific reason. Let open recordings seal. Review the pending queue with its owner and confirm that both the candidate and fallback readers can resume it.

| Blocker | Check before retrying |
| --- | --- |
| `STATION_BUSY` or `SCAN_WAITING` | Complete or explicitly resolve the current parcel |
| `JOB_RUNNING`, `TRANSFER_ACTIVE` or `CLEANUP_ACTIVE` | Allow the operation to finish and recheck its status |
| `READER_ACTIVE` or `DELIVERY_UNCERTAIN` | Close authorized readers and reconcile delivery receipts |
| `PENDING_CHANGE` or `INTEGRITY` | Review the existing request or isolate damaged records |

## Switch with two administrators

The requester chooses the service and station versions, checks the changes and records a reason. Verify the backup and signed manifest. A second administrator reviews the exact combination, in-flight list and latest checks before execution.

An `APPLIED` result still requires a known-order lookup, receipt check and queue comparison. For `ROLLED_BACK`, confirm the prior combination is healthy and retains work recorded since the switch. For `ISOLATED`, keep new intake, downloads and release of holds suspended. Preserve the execution ID, control files and originals for investigation.

Save the latest signed JSON before another switch. Verify it using an independently retained fingerprint as described in [recovery reconciliation](H06-reconciliation-and-isolated-recovery.md). Reopen only the scopes that passed.
