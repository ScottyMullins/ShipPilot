# Install and hand over a Windows workstation

[Engineering guides](README.md) · [简体中文](deployment-and-handover.zh-CN.md)

This guide covers the standalone Windows trial with its own runtime and setup wizard. For a connected workplace, use [the online Windows client](ONLINE.md) or [the Android app](../android/README.md). The online client requires a managed site and an authorized account.

## Verify and deploy

1. Download the installer and matching digest from a trusted release. Run `Get-FileHash -Algorithm SHA256 -LiteralPath $setup` in PowerShell with `$setup` set to the full installer path. Compare every character against a separately trusted value.
2. Select the intended use, run the computer checks, deploy and launch. Resolve blocking checks for architecture, components, write access, storage, network or pairing. A loopback address suits a one-PC rehearsal only.
3. Confirm the active version under `%LOCALAPPDATA%\ShipPilotApp`, business data under `%LOCALAPPDATA%\ShipPilot` and deployment profile under `%LOCALAPPDATA%\ShipPilotDeploy`. Protect the hub, station, backups and escrow key separately.
4. Create individual [role accounts](authentication-and-roles.md) and run one synthetic parcel through the intended roles.

## Upgrade and inspect

Before upgrading, close recordings, record queue counts, preserve the latest receipt and verify a backup. Stop running components. For a registered hub service, review its executable path and [service procedure](hub-and-disaster-recovery.md) before changing versions.

Run diagnostics for the deployed role. Investigate failures before warnings and confirm that a component has started at least once before treating a missing log as a fault. Save an authorized diagnostic package before switching back. A program rollback does not restore business records.

Use separate acceptance folders for simulation and physical testing. Record DP01–DP06 and DR01–DR14 with the actual operator, outcome, evidence and any unresolved prerequisites. Retain these records under site control.
