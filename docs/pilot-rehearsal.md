# Rehearse a limited pilot batch

[Engineering guides](README.md) · [简体中文](pilot-rehearsal.zh-CN.md)

Use an isolated engineering run with synthetic roles and parcels. Select one station, a short period, an approved operator and a small allowance. Have a second supervisor check the scope and expiry. Keep both the station and duty views open to observe a pause while work is in progress.

## Check the nine prerequisites

| Gate | Evidence to examine |
| --- | --- |
| H01 | Device identities, label privacy, frame continuity and seal readability in six packaging and lighting combinations |
| H02 | Scanner reconnect, scale zero, stable loads and off-center measurements |
| H03 | Free space, shifts, upload recovery and receipt mappings |
| H04 | Redaction and independent reading of the material summary |
| H05 | Signed package, recipient, receipt, withdrawal and correction |
| H06 | Isolated restore, receipt and object reconciliation, revoked grants |
| H07 | Compatible reader, in-flight work and rollback behavior |
| H08 | Manual review capacity, operator, station, permit and batch allowance |
| H09 | Safe manual operation, single application of writes and recovery of failed components |

Some dashboard checks validate archived recovery, upgrade or fault records. Run the corresponding isolated drills separately when current execution evidence is required.

## Test the stop condition

Pause new work at SHOP-A while a parcel is active. Confirm the next scan is blocked in a second window, including an already issued permit. Finish weighing and sealing the parcel in progress. Check that a SHOP-B pause leaves SHOP-A unchanged. Resuming store writes does not reactivate a stopped limited batch. Create a new batch and repeat approval.

Export the station records and retain their trusted fingerprints independently. Compare planned volume with [offline capacity](continuity-and-offline-recovery.md) and manual staffing before recording the decision on the [field checklist](field-checklist.csv).
