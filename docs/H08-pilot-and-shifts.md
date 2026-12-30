# Pilot batches and shift control

[Engineering guides](README.md) · [简体中文](H08-pilot-and-shifts.zh-CN.md)

Prepare separate scheduling and reviewing supervisors, a primary operator, a backup and enough staff for manual review. Check the station's current work before approval. Approving the first plan places the station under schedule control immediately, including any interval before the scheduled start.

## Plan and approve a shift

1. Pick the station, permitted parcels, start and end. Check the displayed site time carefully. Plan a duration from 15 minutes to 12 hours. Keep the start within the allowed window from 15 minutes before submission to seven days ahead.
2. Check overlapping plans for every person and station. Confirm role validity, training, manual handling time and reserve. The reviewer should inspect the actual remaining window before approving.
3. Begin with one approved synthetic parcel. At ST-03, match `OUT-0081` to `O-2601` in the demo. Verify that the operator has a valid permit and that the batch allowance decreases correctly.

Estimate manual capacity by multiplying remaining seconds by available reviewers and the usable fraction of time, dividing by seconds per parcel and rounding down. Use the later of the shift start and the present. Recompute after a delay or staffing change.

## Handover and closure

Before a primary operator leaves, finish the current recording and resolve any queued scan. A supervisor initiates the handover. The backup accepts in person and obtains a fresh permit. The remaining allowance carries forward. Check the former operator cannot continue.

At closing time, stop new intake and account for every outstanding item. Keep the signed shift report and independently trusted fingerprint under access control. Compare the report with physical counts and the [shift sign-off sheet](shift-signoff.csv).
