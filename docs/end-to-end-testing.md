# Test original media from capture to receipt

[Engineering guides](README.md) · [简体中文](end-to-end-testing.zh-CN.md)

Use two named station accounts and a supervisor in the WH1 test environment. The [operator procedure](end-to-end-handover.md) describes the parcel handoff. Trace the same attempt through the local queue, transfer and central receipt.

## Check the interfaces

| Request | Expected boundary |
| --- | --- |
| `GET /chain/state` | Read ST-03, RC-02 or the central ledger within the current role. Use a full parcel ID for an exact lookup. |
| `POST /chain/actions` | Include station, action and a UUID v4 command ID. Reuse the same ID and idempotency key only for the identical operation. |
| `GET /chain/file` | Restrict reads to authorized manifest members and permitted preview copies. Verify the file digest. |
| `POST /v1/original` | A paired station sends `begin`, `part`, `rewind` and `finish` over pinned TLS. The upload interface cannot browse the ledger. |

For workbench writes, retain the authenticated session and `X-Workbench: 1`. Confirm the current prompt ID at each physical step. Shipping can enter `REVIEW` after capture. Returns must progress through `CAPTURED` and `INSPECTING` before review. Check the supplemental measurements in `intake/result.json` and the final opinion in `chain.json` against the retained original record.

## Inject an interruption

Restart an isolated station while it awaits confirmation. Expect unfinished capture or inspection to become `INTERRUPTED`. A lost upload acknowledgement leaves the same attempt pending. Verify that retry resumes the transfer without repeating unpacking and only changes `PENDING` to `SYNCED` after a confirmed central receipt.

Compare the [queue](../pilot/chain_queue.py), [hub](../pilot/unified_hub.py) and recovery copy. The central ledger must exclude unfinished records, while recovery must still account for partial transfers. Check that a confirmed quarantine survives completion of a concurrent worker.
