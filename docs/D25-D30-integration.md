# Concurrent review, exports and recovery

[Engineering guides](README.md) · [简体中文](D25-D30-integration.zh-CN.md)

Use two browser windows in the same D25–D30 lab. In the first, start a draft asking for more evidence. Disconnect that window, submit an update in the second window and reconnect the first. Confirm the reviewer can read the updated record while the draft remains pending explicit reconciliation. Switching stores or identities must clear the previous material, download controls and draft. A page refresh can discard an unsent in-memory draft.

## Follow the event feed

Page through `GET /v1/returns` with `next_cursor` from the same snapshot. Once all pages are loaded, use `resume_cursor` with `GET /v1/events`. Deduplicate event IDs and fetch the authorized case and material details separately. If the server returns 410, reload the snapshot. Ask for confirmation before resubmitting a draft against changed case or evaluation versions.

## Generate and withdraw an export

1. Check every parcel, current assignment, receipt and dispute in the case. A refund-only case has no measured return weight.
2. Submit `POST /v1/exports` with the authorized evidence set. A 202 response schedules the job. Follow the [worker](../worker/export.py) until it verifies the original versions and renders the derivative.
3. Check the redacted output and download permission. Revoke access and test the previous download grant, including an attempted resume. Correct errors with a new reviewed record.

Run the [isolated recovery drill](../ops/recover.md) before deciding whether access may reopen. Reconcile holds, revocations, role assignments and audit heads. Record unresolved items in the [handover log](../ops/oncall.md).
