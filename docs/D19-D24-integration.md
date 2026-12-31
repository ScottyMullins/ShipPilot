# Retention, binding and case review

[Engineering guides](README.md) · [简体中文](D19-D24-integration.zh-CN.md)

The D19–D24 workflow uses the [business contracts](../contracts) through [workflow routing](../core/workflow.py). The local `/lab/desk` view aggregates lab data for the browser. Integrations should use the versioned business endpoints.

## Keep revisions separate

- `evidence_id` and `manifest_sha256` identify the retained material. A new capture gets its own manifest.
- `mapping_version` identifies an assignment. Use a binding request and its resolution to correct a parcel claim. Preserve the earlier assignment.
- `case_version` and `round_no` identify the decision in progress. Refer results from a closed round to a reviewer.
- `intake_id`, `input_version` and `weight_version` connect the custody handoff, inspection and sealed weight. Keep individual parcels separate.
- Recheck `eval_id` whenever evidence or policy changes, even when the case version appears unchanged.

## Exercise a disputed return

1. Place a hold through `POST /v1/evidence/{id}/holds`. Check all outstanding holds at review time. A scheduled review does not release material automatically.
2. Submit and resolve a binding request before recording the custody transfer and unpacking. Check item counts against the actual intake. Route missing data for review.
3. Test the [retention checks](../core/retention.py) and [station cleanup client](../edge/cleanup.py) only on disposable copies. An open reader, unexpired retention period, hold or missing verified receipt must prevent unsafe removal.

Repeat a timed-out write with the original `Idempotency-Key` and unchanged payload. On 409, read the new state and have the operator reconcile it before writing. On 503, preserve the local copy. Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_workflow24.py tests/test_policy24.py` from the repository root to replay the workflow and policy cases.
