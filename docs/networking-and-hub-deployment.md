# Network stations and the Windows hub

[Engineering guides](README.md) · [简体中文](networking-and-hub-deployment.zh-CN.md)

The hub owns an independent SQLite store and exposes a station HTTPS listener. The supervisor uses the local workstation on the hub computer. Keep the database, lab and local browser ports private. For unattended operation and backups, see [hub disaster recovery](hub-and-disaster-recovery.md).

## Rehearse on one PC

Use a prepared Windows checkout with a supervisor account and no existing test hub. In a first PowerShell window, create a fresh folder and start the listener.

```powershell
$base = Join-Path $env:LOCALAPPDATA ('ShipNetwork-' + [guid]::NewGuid().ToString('N'))
$hub = Join-Path $base 'Hub'
$base
.\central-service.cmd init --home $hub
.\central-service.cmd check --home $hub
.\central-service.cmd serve --home $hub --console
```

Wait for the listener and record its certificate fingerprint. In a second window, use the same directory and issue an invitation for one station.

```powershell
$base = Read-Host "Hub rehearsal directory"
$env:SHIP_HUB_HOME = Join-Path $base 'Hub'
$invite = Join-Path $base 'ST-03.invite'
.\central-service.cmd issue --home $env:SHIP_HUB_HOME --station ST-03 --out $invite
.\start.cmd
```

In a third window, confirm the fingerprint independently and enroll the station. Treat the invitation as private.

```powershell
$base = Read-Host "Hub rehearsal directory"
$node = Join-Path $base 'Node-ST03'
$invite = Join-Path $base 'ST-03.invite'
.\station-node.cmd enroll --home $node --bundle $invite
.\station-node.cmd run --home $node
```

## Reconcile a disconnect

Dispatch one simulated job. Confirm the station owns the lease before starting. Finish it, check the pending count, then compare the local acknowledgement with the hub receipt. During a disconnect, the supervisor sees the last reported queue. Inspect `status` on the node before reallocating a parcel.

For separate computers, use the approved private hub address, restrict inbound traffic to the station network and issue a distinct invitation per node. Repeat disconnect, receipt and restart checks across the actual network.
