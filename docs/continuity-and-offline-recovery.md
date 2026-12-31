# Sustained operation and offline recovery

[Engineering guides](README.md) · [简体中文](continuity-and-offline-recovery.zh-CN.md)

A station may continue sealing while disconnected. On reconnection, queued material competes with new recordings. Track spare capacity, net backlog reduction and individual receipt correctness independently.

## Replay repeated interruptions

Run the simulator in a fresh output directory, then replay its stored parameters to verify the results.

```powershell
$p = '.\.venv\Scripts\python.exe'
& $p -m pilot.endurance_model --station ST-03 --scenario FLAPPING --orders-per-hour 50 --uplink-mbps 24 --free-gb 160 --output artifacts/h03-flap
& $p -m pilot.endurance_model --verify artifacts/h03-flap
```

Check three disconnects, reconnects and actual resumptions. A break at a file boundary can leave resume behavior untested. Repeat with constrained space, insufficient upload speed, a misbound receipt and a missing shift renewal. Record rejected parcels, free space above reserve, verified bytes, backlog and oldest wait.

## Establish that recovery occurred

Compare station samples from the actual queue volume with an independent network trace. Preserve UTC sample times, elapsed time, station, sealed count, pending bytes and verified bytes. Without independent link evidence, even a complete queue curve cannot establish a real outage.

Calculate net clearance from verified upload rate minus incoming recording rate. If that value is not positive, there is no finite clearance estimate under the observed workload. Reconcile every receipt by material ID and digest. Keep unverified material and the affected parcel isolated. Escalate to [shift duty](first-shift-and-handoffs.md) when intake must stop.

See the [endurance contract](../contracts/endurance.json) for allowed scenarios, station identifiers and report inputs.
