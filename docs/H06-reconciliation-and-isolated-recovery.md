# Reconcile individual objects in recovery

[Engineering guides](README.md) · [简体中文](H06-reconciliation-and-isolated-recovery.zh-CN.md)

A shipping receipt and a return receipt can both survive recovery while their video references are exchanged. H06 checks each relationship against a signed record. A successful count is only one part of the drill.

## Create a checkable restore point

Schedule an idle period after recordings, transfers and previous recovery requests have finished. Have two account administrators sign in independently. Start the workstation with approved independent backup and witness locations. Each backup has an installation ID and a backup ID. Match the encrypted signed witness ending in `.seal` to those identifiers.

Rebuild the selected backup in isolation. Compare the reconstructed records with the witness, then compare the backup point with the current store. A valid older copy can still omit later orders, holds or revocations. Identify each affected receipt before deciding whether the point is suitable.

## Handle discrepancies

When a live integrity check fails, preserve the directory and affected material. Pause new work on that station and let ongoing recording reach a safe sealed state. Record the affected evidence and receipt identifiers. Keep disputed material isolated until the original references, digest and version are verified.

Have the second administrator review the finding and record the response. To check the signed report from the prepared source environment, obtain the trusted fingerprint independently.

```powershell
$report = Read-Host "Signed recovery report path"
$pin = Read-Host "Trusted public-key fingerprint"
.\.venv\Scripts\python.exe -m pilot.verify_report $report --key $pin
```

Reviewing a report does not select a new active database. Follow the separate [restore procedure](data-storage-and-recovery.md) for approval, restart and post-restore checks.
