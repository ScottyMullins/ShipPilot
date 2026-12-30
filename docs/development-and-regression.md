# Development and regression testing

[Engineering guides](README.md) · [简体中文](development-and-regression.zh-CN.md)

Start with the [Windows source setup](../README.md#run-from-source) in a short, local path. Use a fresh checkout without warehouse files. The integration suites run real PostgreSQL clusters, browsers, local services and loopback TLS. They supply synthetic parcels, images and device events.

## Choose a check

From PowerShell in the repository root, run one command at a time. Some runners rebuild the web assets. A second build during a browser test can remove the files that the first browser still needs.

| Goal | Command |
| --- | --- |
| Check a local edit quickly | `.\verify-baseline.cmd --mode fast` |
| Check the frozen baseline including browser cases | `.\verify-baseline.cmd --mode full` |
| Isolate a baseline suite | `.\verify-baseline.cmd --suite delivery` |
| Check case separation and offline evidence | `.\verify-dossier.cmd` |
| Check the Windows online client and its service endpoints | `.\.venv\Scripts\python.exe -B -u -m tools.verify_online --reports artifacts/online` |

The baseline covers the original 1.2.0 inventory. For release testing, run the [acceptance workflow](../.github/workflows/acceptance.yml) with scope `full` against the exact candidate commit. Check both the Windows regression job and the Linux installation and restart job. The workflow also exercises orders, evidence, AI permissions, hosting, synthetic recognition, sample consent, access control and language selection. Follow the [Android instructions](../android/README.md) for native app checks.

## Read a failure

1. Record the commit, run ID, scope, first failing step and case identifier. Separate a fixture startup failure from an assertion in an individual case.
2. For a database failure, verify the PostgreSQL binary directory and write access to a new private temporary directory. Run `.\.venv\Scripts\python.exe -B -m tools.runner_postgres` to exercise a fresh loopback cluster. Keep production data directories out of this test.
3. Rerun the individual failing suite in a fresh directory. Check its inventory for missing or duplicate cases, then repeat the full scope on the corrected commit.

Keep synthetic check inventories and totals with the release decision. Raw traces may include session state, file paths or images. Keep those out of public issues and artifacts.
