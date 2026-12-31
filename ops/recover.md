# Restore a pre-withdrawal backup in isolation

[Engineering guides](../docs/README.md) · [简体中文](recover.zh-CN.md)

This DEMO drill tests whether a newer restriction ledger prevents a restored copy from reopening withdrawn material. Use a fresh cluster. Before starting, record the incident time, backup point, independent ledger cutoff and possible data-loss interval. Stop if the ledger is absent, older than the backup or unverifiable.

## Reproduce the drill

Run each command from the prepared repository root and stop at the first failure. Use a fresh report directory for each run.

```powershell
$env:P1_REPORT_30 = 'artifacts/recovery-local'
& .\.venv\Scripts\python.exe -m pytest -q tests/test_operations30.py -k D28
& .\.venv\Scripts\python.exe -m pytest -q tests/recovery_matrix.py
Get-Content -Encoding utf8 artifacts/recovery-local/business-recovery.json
Get-Content -Encoding utf8 artifacts/recovery-local/recovery.json
Get-Content -Encoding utf8 artifacts/recovery-local/object-differences.json
```

## Inspect the result

1. Verify the signed backup, object versions and independent ledger. The local drill uses separate directories on one computer. Disaster recovery needs independent custody and a consistent snapshot across stores.
2. Import tables in dependency order. Check evaluation references, audit heads and anchors. Replay holds, withdrawals and tighter role restrictions. Invalidate prior shifts, approvals, downloads and cleanup permits.
3. Keep reads, writes, worker claims, cleanup and export disabled. A pending task with a new lease generation requires reconciliation before repeating any external effect.
4. Compare version, path, byte length and digest by evidence and material ID. Verify signatures, local manifests and receipts. Flag previously reclaimed objects separately. Keep missing material, unexplained differences or wrong assignments isolated.
5. Record when the copy became available for review, what remains missing and which actions may be replayed. Record actual service resumption only after a separately approved restart.

Compare the [recovery timeline](../docs/evidence30/phase30/recovery.json) with the [equal-length reference swap](../docs/evidence30/phase30/object-differences.json). Matching audit heads cannot establish that every post-backup order survived.
