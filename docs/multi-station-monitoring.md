# Monitor multiple stations and transfer work

[Engineering guides](README.md) · [简体中文](multi-station-monitoring.zh-CN.md)

Use a supervisor account with management rights. Check each station's last report, pending work, camera and serial source, connection generation and outstanding alerts. The duty view samples and refreshes at different times. A simulation self-test cannot establish physical device health. The local screen does not deliver off-site alerts.

## Exercise one interrupted shipment

1. Start with idle ST-03 and ST-04. Assign `SIM-CASE-001` to ST-03 and begin simulated recording.
2. Inject a camera failure on ST-03. Check the interruption blocks completion and transfer until reviewed. Verify receiving remains available.
3. Claim the alert. Check the physical item, existing attempts and receipts, then record the reason and confirm the interrupted task. Transfer that same task to the available shipping backup ST-04.
4. Restore the ST-03 signal. The current alert owner checks the new sample and closes the alert once the fault has cleared. The transferred parcel stays with ST-04.
5. Finish the task at ST-04. Confirm a single completion and trace the original assignment, interruption, review, transfer and closure. Repeat with new IDs for RC-02 and RC-03.

## Integrate the attended station

Start the [station service](original-media-and-station-service.md) with a dedicated `--feed` directory. In the workstation process, set `SHIP_ST03_FEED` to the same local directory before launching. Check the feed age, generation and source separately from simulated checks.

Use `GET /fleet/state` to inspect the current revision before `POST /fleet/actions`. On a conflict, refresh and confirm the active owner. A repeated signal increments observations and can reopen an alert. Record the field outcome on the [multi-station checklist](multi-station-field-checklist.csv).
