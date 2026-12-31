# Pilot release criteria and rollback drill

[Engineering guides](../docs/README.md) · [简体中文](release.zh-CN.md)

The D30 lab has no approval for a live warehouse. Keep automatic settlement, unapproved stores, unverified devices and external platform submission disabled. Use a separately approved scope for any physical trial.

## Review the release evidence

1. Compare the [development checklist](../docs/D01-D30-development-checklist.csv) and [traceability matrix](../docs/D30-traceability.csv). Record blocked and untested cases separately. T18-02 depends on additional components and needs an explicit disposition.
2. Ask the warehouse lead for first frames, seal legibility, neighboring-label privacy, cross-parcel checks, scale accuracy and an offline shift. Ask service staff to verify readability and response capacity. Check cross-store isolation, redaction and correction records.
3. Verify [isolated recovery](recover.md), historical public keys, external anchors, exact original versions and revocations. Stop the affected scope for any unauthorized access, incorrect binding or unexplained data loss.
4. Complete the [release checklist](../docs/D30-release-checklist.csv) with actual approvers, permitted batch and times. Start with one verified station and account for every parcel on its first shift.

## Test the previous reader

Pause new work and claims. Record pending uploads, leases, holds and revocations. Preserve database and object versions. Unpack the trusted D24 snapshot separately and point the variable below at its root containing `core`. Run the test from the current repository root.

```powershell
$env:P1_PREVIOUS_READER = (Resolve-Path '..\previous\ship-p1').Path
$env:P1_REPORT_30 = 'artifacts/rollback-local'
& .\.venv\Scripts\python.exe -m pytest -q tests/test_operations30.py -k D30
Get-Content -Encoding utf8 artifacts/rollback-local/rollback.json
```

The [comparison process](rollback.py) checks manifest versions, receipts, cases, holds, grants and in-flight work. Require both `previous_reader` and `same` to be true. Without a previous reader path, the current code performs a cross-process self-test only. This read-only check cannot authorize a database downgrade or writes by the older service.

Keep the affected scope isolated on any mismatch. Assign each open dependency in the [field checklist](../docs/field-checklist.csv) and verify the gateway, device identities and active jobs before a supervised restart.
