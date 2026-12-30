# Local deployment and rebuild

[Engineering guides](../docs/README.md) · [简体中文](README.zh-CN.md)

Use this procedure to reproduce the isolated Windows lab. For a hosted site, use [server operations](../docs/server-operations.md) or [upgrade an existing site](../docs/ONLINE-UPGRADE.md). For a persistent Windows installation, follow [installation and handover](../docs/deployment-and-handover.md).

## Run the lab

Prepare Python 3.12, Node.js 24 and npm as described in [Run from source](../README.md#run-from-source). From the repository root, run the first check to completion before starting the second.

```powershell
.\deploy\preflight.cmd
.\start.cmd --smoke
```

Preflight prepares dependencies, verifies the retained outbound and return samples, checks the internal package signature and starts a temporary lab for a service check. The second command tests the workstation entry point. Both use synthetic data. Running `.\start.cmd` without the smoke flag opens the persistent workstation.

## Understand the startup boundary

1. The [cluster helper](../lab/cluster.py) creates a new loopback PostgreSQL cluster. The [schema initializer](../core/db.py) expects an empty database. Stop on a schema collision and check the target path.
2. The [runtime](../lab/runtime.py) creates temporary identities and a separate station store, then starts the APIs and workers. Keep links, session keys and `/lab` endpoints on the local computer.
3. Check `GET /livez` for process life and `GET /readyz` for readiness. If readiness fails, inspect migrations, directory permissions, readable stores and queue state. Preserve evidence when investigating capacity.
4. Save the permitted test results before the temporary service exits. Use a different empty cluster for [recovery drills](../ops/recover.md).

A successful lab run covers local database access, file handling and simulated device input. Verify real certificates, backup custody, calibrated equipment, offline capacity and platform authorization separately before a field trial.
