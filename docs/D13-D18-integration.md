# Sealing, upload and verified receipts

[Engineering guides](README.md) · [简体中文](D13-D18-integration.zh-CN.md)

Use this D13–D18 procedure after a station has closed a parcel. The close request can return `CLOSING` while the controller flushes files, decodes the recording and computes digests. Wait for `SEALED` before handing off the local record.

## Check four independent facts

| Check | Source | Expected result |
| --- | --- | --- |
| Assignment | `binding` and `mapping_version` | One reviewed parcel assignment or an explicit pending claim |
| Completeness | `completeness` and `missing_items` | Every missing angle, trace, still image or unpacking interval remains visible |
| Server receipt | Signed receipt and versioned objects | The exact manifest and object versions were read back |
| Station verification | `trusted_receipt` and the independently trusted public key | Signature and object set agree with the local copy |

Open the manifest and follow a captioned derivative back to its source frame. Keep any later capture under a separate evidence identifier. Link it to the earlier record and retain the original gap.

## Resume an interrupted transfer

Keep the station directory intact. Check the transfer lease and current server state before restarting the worker. For `LEASE_BUSY`, find the current owner. For `TRANSFER_BLOCKED`, check hold and backoff state. A `MANIFEST_CONFLICT` requires comparing the evidence ID and canonical manifest bytes. For a validation error, inspect the rejected field before resubmitting.

After a timeout, look up the result before sending more bytes. Stop local cleanup if a signing key is unknown, a signature is invalid or a single object version differs. Proceed to [retention and case review](D19-D24-integration.md) only after accounting for these differences.
