# Assisted return review

[Engineering guides](README.md) · [简体中文](phase-2-integration.zh-CN.md)

Use the [Phase 2 implementation](../phase2) with the isolated workbench. Create a simulated physical return, then compare the expected waybill `IN-9016` and seal `F-28` against a clear label and an obscured one. A cancelled, closed or refund-only case cannot receive a new return photo. A reviewer should be able to continue manually when the image cannot be read.

## Trace a submission

| Record | What to verify |
| --- | --- |
| `return_case` | Store, expected labels, current round and case version |
| `p2_task` | One task per return, type and input version, with a source digest and deadline |
| `p2_delivery` | Pending delivery created in the same transaction, carrying only the task UUID to the queue |
| `p2_attempt` | The final analysis, with late or superseded results retained in history |
| `p2_change` and `p2_op` | Per-case sequence and replay protection for confirmation, correction and withdrawal |

Submit a JPEG within the lab limits of 4 MiB and 10 million pixels. Verify that a retake supersedes the previous input and a late response cannot replace a human decision. For HTTP 409, check both the case and photo versions. For 410, read a fresh snapshot.

## Interpret the comparison

Inspect the crop, reference coverage, authorization and available same-batch samples before using a product comparison. When checking related returns, account for shared delivery points, transport routes and batch loss. Keep unavailable features unknown. The reviewer still examines the originals, weights and deadline before writing a conclusion. This workflow cannot issue a refund.
