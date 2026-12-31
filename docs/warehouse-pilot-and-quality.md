# Warehouse trial and quality review

[Engineering guides](README.md) · [简体中文](warehouse-pilot-and-quality.zh-CN.md)

Plan an isolated rehearsal with synthetic parcels and no personal information. Agree on the time window, permitted volume, rollback owner, maximum acceptable data loss and recovery time. Record the installer digest, account roles, free space and starting queue before the first scan.

## Observe a round trip

Use `O-2601`, `OUT-0081` and `IN-9016` in the demo. Ask each operator to find the next action independently. Record any hesitation, missing feedback, wrong selection or need for help in the [trial log](warehouse-pilot-log.csv). Repeat under separate accounts so the observer can check role restrictions.

For an interrupted submission, keep the parcel and ID together. Record the last confirmed receipt, station, role and action. Look up the operation before retrying. Stop the affected scope for a lost primary camera, mixed parcel, failed scale check, invalid original or unexpected access.

## Check equal-count mismatches

Open the [offline handover checker](handover-checklist.html) and try the two swapped originals. Both lists contain two parcels, yet two original IDs disagree. Verify that both parcels are held for review. Clear the example, then compare independently obtained station and hub lists with the same scope.

Use one row per parcel with three tab-separated identifiers in order — parcel, original and receipt. Use `PENDING` for an unconfirmed receipt. Preserve leading zeros and case. Check missing items, repeated references and mismatches against receipts and playable originals. Transfer unresolved records by ID, clear the page and protect any printout.

A matched pair of lists establishes only that the supplied text agrees. Require [separate field evidence](../ops/release.md) before authorizing a larger batch.
