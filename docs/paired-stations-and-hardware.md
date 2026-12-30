# Paired stations and device capacity

[Engineering guides](README.md) · [简体中文](paired-stations-and-hardware.zh-CN.md)

Run ST-03 shipping and RC-02 receiving concurrently in an isolated test environment. Both generate synthetic H.264 material while local SQLite queues and the receiving service track work independently. A result on one Windows computer cannot establish the capacity of a physical two-station line.

## Compare the workload

- Remove one unpacking interval and confirm the resulting package remains limited to internal review.
- Disconnect both queues in the lab, seal a parcel at each station and verify that upload waits. Renew the shift permissions when required and account for each resumed transfer and duplicate submission.
- During recording, exercise after-sales intake, receipt verification and a PDF read. Retain latency by operation and record the sample count.
- Compare cold and warm first-frame times, long keyframe intervals and sustained encoding. Check the [paired-run results](evidence30/phase30/pair.json) and [media measurements](evidence30/media/latencies.csv) as historical examples.

## Measure a real interruption

Use a separate test network, calibrated reference weights, two approved equipment sets and an available backup station. Capture the actual database volume at each station. In a prepared PowerShell environment, set `$db` to that station's SQLite path and `$out` to a new CSV path.

```powershell
& .\.venv\Scripts\python.exe -m ops.watch $db $out --single
```

For sustained sampling, omit `--single` and choose a new output file. Collect an independent link record. The sampler observes the station and does not interrupt the network. Check recovery while new parcels still arrive using [continuity testing](continuity-and-offline-recovery.md).
