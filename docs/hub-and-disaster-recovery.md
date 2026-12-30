# Windows hub service and disaster recovery

[Engineering guides](README.md) · [简体中文](hub-and-disaster-recovery.zh-CN.md)

Use the [network rehearsal](networking-and-hub-deployment.md) to check pairing first. The Windows hub is separate from the [hosted Linux service](server-operations.md). Validate automatic startup, restart, backup, certificate rotation and failover on dedicated equipment before relying on continuous operation.

## Test backup and readiness

From a prepared Windows source tree, use a new directory and an unused port. Stop at the first failed command.

```powershell
$base = Join-Path $env:LOCALAPPDATA ('WH1-Drill-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $base | Out-Null
$hub = Join-Path $base 'Hub'
$vault = Join-Path $base 'Copies'
$key = Join-Path $base 'Escrow.key'
$ledger = Join-Path $base 'Ledger'
.\central-service.cmd init --home $hub --host 127.0.0.1 --port 8743
.\hub-backup.cmd configure --home $hub --vault $vault --key $key --ledger $ledger --interval 60 --keep 3
.\hub-windows.cmd plan --home $hub
.\hub-runtime.cmd --home $hub --console
```

Check readiness, last successful snapshot, failure count and next due time. Keep the encrypted backup, escrow key and independent ledger in separate custody for an actual deployment. A single computer provides only a drill.

## Run unattended and rehearse recovery

Use a stable, machine-accessible runtime and review the plan before registering `ShipPilotWH1`. Check automatic startup, the service SID, recovery actions and readiness following reboot. Test the emergency stop and disable procedure before leaving the service unattended.

For a replacement host, stop dispatch and fence the original service against reconnection. Preserve each node's unfinished work, latest receipt and local queue. Rebuild in isolation from a verified copy. Compare the trusted ledger digest, station bindings, work assignments, receipts and each media object. Resolve discrepancies before promoting the replacement.

For planned certificate rotation, verify a backup, stop nodes and verify new trust on every device before resuming. A suspected compromise requires incident isolation and fresh trusted enrollment. Keep the old host offline while the replacement receives its first supervised test parcel.
