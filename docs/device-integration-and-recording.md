# Integrate scanner frames, scales and camera streams

[Engineering guides](README.md) · [简体中文](device-integration-and-recording.zh-CN.md)

Use the device lab in an isolated run. Finish active recordings before starting. Select ST-03 and four streams. Starting the exercise blocks new work at the selected station for the current test batch. Confirm the other station retains its previous availability.

## Fail first, then repeat

1. Select scale drift and a frame gap. Inspect each reference weight, error, missing interval and affected channel. Either failure should block submission for review.
2. Repeat both checks under normal conditions. Compare center and off-center loads. Inspect overhead, side, seal and scale views. Check the first frame, parcel identity and locked-weight interval through playback.
3. Have another supervisor verify the selected station, channel count, results and unexpired batch. Recheck the shift permit before taking a parcel. After withdrawal, begin a fresh batch and repeat both checks.

## Replay without physical hardware

Use new filenames in the prepared repository. The first pair of commands tests scanner recovery. The series checks concurrent encoding and readback.

```powershell
$p = '.\.venv\Scripts\python.exe'
& $p -m pilot.rig_io --station ST-03 --scenario RETRY --write-sample rig-retry.json
& $p -m pilot.rig_io --station ST-03 --replay rig-retry.json
& $p -m pilot.rig_series --rounds 2 --seconds 5 --output artifacts/rig-series-local
& $p -m pilot.rig_series --verify artifacts/rig-series-local/series.json
```

Check that a disconnected scanner cannot combine a partial label with the next frame. Inspect the per-attempt records and profiles before choosing a configuration. Repeat on physical devices under sustained capture and upload before approving channel capacity.
