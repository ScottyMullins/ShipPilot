# ShipPilot

[简体中文](README.zh-CN.md) · [Windows installer](https://github.com/ScottyMullins/ShipPilot/releases/tag/v1.9.0) · [Web console](https://api.hazelsight.work/) · [Acceptance checks](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml)

ShipPilot connects shipping and return workstations to a shared order history. Teams can look up a parcel, review its original footage and weights, resolve after-sales cases, and verify an exported evidence package.

**1.9.0 is a software trial.** Use simulated devices, test orders and synthetic images. Physical equipment and real warehouse accuracy remain unverified. Commerce, inventory and live refunds are disconnected. Keep personal information and real shipping labels out of the trial.

## Start here

| Goal | First step |
| --- | --- |
| Work remotely | Open the [HTTPS console](https://api.hazelsight.work/) and sign in with an assigned account. Only authorized roles appear. |
| Work on Windows | Download the x64 installer and its checksum from the private release. Close running ShipPilot stations and services before upgrading. Start the wizard from `ShipPilot.exe`. |
| Use Chinese | Select **中文** in the installer, the desktop sidebar, or the top of the sign-in or workspace screen. Choose **English** to switch back. |
| Review an order | Open **Orders**. Use an isolated trial database to generate the dataset. Look up `MO-00000001` to compare shipment and return quantities. |
| Test recognition | In **Management → Sample library**, load the 12 synthetic images. Have two people label independently. A supervisor resolves disagreements and confirms each cloud request. |

English is the default on a fresh profile. Setup and the desktop wizard share a Windows user preference. Each browser stores its own choice. Changing languages preserves the current form. Names, evidence, identifiers, exported records and historical documents can retain their original language.

Local and hosted workspaces have separate accounts and data. Opening the web console does not upload a local database. Back up data and original files before an upgrade. A program rollback cannot recover deleted business records.

## How review works

1. **Shipping** matches an order, records items, weight and footage, and checks the receipt.
2. **Returns** records unpacking, weighs individual items and keeps the inspection evidence with the parcel.
3. **After-sales** links a case to the order and requests missing evidence. **Risk review** checks the originals, flags discrepancies and records a human decision.
4. **Management** reviews approvals, station health, service costs and the audit log. Account administration is a separate permission.

Cloud recognition uses **6.3 Astra** with **extra-high reasoning**. Credentials stay on the server. Local installations start with cloud requests disabled. Sending approved images can consume provider credit. Model results support human review and cannot initiate refunds or determine liability.

## Run from source on Windows

Use a short local path, Python 3.12 x64, Node.js 24, Git with private repository access, and Chrome. Run these commands in PowerShell and stop if a step fails.

```powershell
git clone https://github.com/ScottyMullins/ShipPilot.git
Set-Location ShipPilot
.\prepare.cmd
npm.cmd install --prefix .local --ignore-scripts --no-audit --no-fund --no-save playwright@1.62.1
npm.cmd run build
.\start.cmd
```

Keep the launch window open. Use its local URL and setup code to create the first administrator. Assign separate accounts to warehouse staff. If Python is missing, set `P1_PYTHON` to the Python 3.12 executable. If `P1_PG_BIN` is already set, run `npm.cmd ci --ignore-scripts --no-audit --no-fund` before the build.

## Verify changes

Run `.\verify-baseline.cmd --mode fast` for a quick check. For a full run, use fresh output folders, close other trial sessions and run each command in turn. The cloud checks use an isolated provider fixture.

```powershell
.\verify-baseline.cmd --mode full
.\verify-orders.cmd
.\verify-dossier.cmd
.\verify-advice.cmd
.\verify-hosting.cmd
.\.venv\Scripts\python.exe -B -u -m tools.verify_recognition
.\.venv\Scripts\python.exe -B -u -m tools.verify_samples
.\.venv\Scripts\python.exe -B -u -m tools.verify_languages --reports artifacts/languages
```

The [previous acceptance inventory](docs/验收归档/第七阶段/checks.csv) lists 4,933 checks. The language suite adds four desktop cases and [42 browser checks](tests/baseline/languages.json). The Windows workflow verifies the selected baseline and all specialist suites. The Linux job tests deployment, HTTPS and restart on an isolated runner. See the [1.9.0 results](docs/acceptance/1.9.0/README.md) and [release notes](CHANGELOG.md) for verification scope and history.

## Repository guide

| Path | Contents |
| --- | --- |
| [console](console) and [public](public) | Vue source and built web assets |
| [pilot](pilot) | Application services, authorization, hosted runtime and Windows wizard |
| [db](db) and [contracts](contracts) | Data migrations and interface contracts |
| [deploy](deploy) | Windows installer source and Linux deployment tools |
| [tests](tests) and [tools](tools) | Simulated workflows, browser scenarios, build tools and acceptance gates |
| [Chinese documentation](README.zh-CN.md) | Detailed deployment, order, evidence and recognition guides |

Use short English commit titles. Include the affected role and verification steps in a pull request. Never commit credentials, production databases, identifiable labels, raw site footage or unfiltered logs.
