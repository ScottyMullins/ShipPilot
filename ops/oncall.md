# On-call response and shift handover

[Engineering guides](../docs/README.md) · [简体中文](oncall.zh-CN.md)

Start with station availability, pending uploads and free disk space. Check the oldest worker task, unpublished events, receipts awaiting verification, at-risk cases and audit chain. The local duty view refreshes every five seconds. Record the last successful refresh if it stops. Verify any external audit anchor independently.

## Triage by symptom

| Signal | Immediate action | Before resuming |
| --- | --- | --- |
| Camera stopped writing, ambiguous station assignment or inconsistent weight | Stop new work on that station. Preserve the parcel, session and originals. Use an approved spare with a fresh permit. | Check serials, framing, zero, reference weight and the last two parcels. Record the handoff and reviewer. |
| Backlog increases while free space falls | Record the oldest item and net growth. Limit intake and arrange capacity. Preserve every unreceipted original. | Confirm effective upload exceeds new data and reconcile each receipt. |
| Invalid receipt, duplicate task or wrong object | Suspend affected exports. Retain request ID, version, lease generation and digest. Query status before retrying. | Verify the signature against a trusted key, the assignment and each object. Check that the business action took effect once. |
| Revoked access still works, wrong store or audit gap | Stop affected writes and distribution. Withdraw the suspect package and preserve access records. | Check recipients and bytes sent. Arrange any required notification through approved channels. |
| Deadline near, overdue or unknown | Assign the case and state exactly what is missing. | Confirm the next person, action, due time and handover record. |
| Stale dashboard | Stop intake manually and check `/livez`, `/readyz` and station status. | Confirm repeated fresh readings and obtain the site lead's approval. |

Estimate safe recording time by dividing free bytes above reserve by recent hourly net growth. Mark it unknown when growth is zero or the observation window is inadequate.

## Transfer responsibility

Record the store, gate revision, open sessions and in-flight work before pausing new intake. Check the revision advanced and explicitly scoped work in unaffected stores still behaves as expected. List shared tasks separately. Resuming simulated writes leaves cleanup and distribution gated.

Use the [shift sign-off sheet](../docs/shift-signoff.csv) to record the operator, backup, times, incident scope, ticket and next review. Keep actual names and contact details in the site's controlled copy.
