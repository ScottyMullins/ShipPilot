# Hand over a parcel from shipping to returns

[Engineering guides](README.md) · [简体中文](end-to-end-handover.zh-CN.md)

This station exercise uses the WH1 original-media workflow. Prepare a shipping operator, a receiving operator and a supervisor. Confirm whether the receipt destination is local or a paired hub before capture. Local history stays on its original workstation.

## Follow one synthetic parcel

1. Assign an unused trial ID such as `QA-RETURN-001`. Use 6–40 uppercase letters, digits or hyphens, starting with a letter or digit. Keep the card with the physical test item. Use it once at each station.
2. At ST-03, select simulation and verify the station, two views, label and locked weight. Review the package before confirming submission. Retain the capture ID, receipt and pending status if transfer is interrupted.
3. At RC-02, use the same trial ID. Inspect the exterior before opening. Record condition, packaging and any ice pack or foreign material. Proceed in prompt order through unpacking and separate weights. Explain any abnormal result before confirming.
4. The supervisor searches the central ledger with the complete ID. Open the two separate station records, verify both receipts and compare the original files. A shared identifier alone cannot prove the same physical contents returned.

## Close the shift

On a lost response, reopen the original record. Retry only the original request if necessary. Keep any disputed attempt isolated and preserve files when recording was interrupted. Reconcile the local queue under `%LOCALAPPDATA%\ShipPilot\chain` with the receiving ledger. Verify an approved backup includes pending work as well as acknowledged originals.

For a networked rehearsal, follow [pairing and listener setup](networking-and-hub-deployment.md). Test a new round trip after pairing. Do not copy old trial directories into a live queue.
