# Station service and original media

[Engineering guides](README.md) · [简体中文](original-media-and-station-service.zh-CN.md)

In the Windows source tree, run `.\station-service.cmd demo --home artifacts\st03-demo01` with a fresh restricted directory. Check the station, scan, locked weight, top and side recordings and receipt. Preserve the returned digest separately. Verify the directory using `.\station-service.cmd verify --home artifacts\st03-demo01 --sha256 $pin` with that trusted value.

## Run an attended shift

Use `.\station-service.cmd serve --home artifacts\st03-shift01` to start a foreground process. Keep the window open. This process does not register a Windows startup service. Reserve at least 1 GiB free before startup and before each attempt, plus the expected recording and recovery space.

Check `status` first. Begin one synthetic attempt, then exercise a disconnect and normal reconnection. Confirm the new connection generation cannot append a partial frame to the earlier scan. On a blocked attempt, inspect the actual cause and preserve both the journal and files before acknowledging the incident.

## Verify original custody

The [controller](../pilot/live_service.py) writes the request digest, attempt, boot sequence and connection generation to the [event journal](../pilot/live_log.py) before capture. Inspect `journal.sqlite3`, the attempt metadata, `scan.json`, the two clips and the evidence manifest. Match each recorded digest and receipt against the same attempt.

For `CLOCK_REVERSED`, `DEVICE_CHANGED` or `WEIGHT_OUTSIDE_VIDEO`, stop new work. Recheck the clock, device identity and video interval respectively. Retain the old failed attempt when repeating the test. Follow [hardware rehearsal](single-station-hardware.md) before connecting physical devices.
