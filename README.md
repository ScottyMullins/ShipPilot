![ShipPilot](docs/images/shippilot.svg)

**English** · [简体中文](README.zh-CN.md) · [Get started](#try-shippilot) · [Docs](docs/README.md) · [Technical report (PDF)](docs/reports/ShipPilot-2.4.0-Technical-Report.pdf)

# Evidence for shipping and returns

**ShipPilot** gives warehouse and customer service teams a shared record of each disputed return. Compare packing footage with the return inspection, trace a weight difference and export the evidence behind a decision.

> **Business desk · 2.4.0** is closed by default. Only a supervisor can enable it for selected staff. [Record orders, weights and originals](docs/business.md) on an authorized site. Use synthetic data for practice. There is no connection to live stores, physical warehouse equipment or refunds.

Get all three clients from [ShipPilot 2.4.0 Online](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.4.0). Check [SHA-256 digests](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/SHA256SUMS.txt) before installing or signing. On mobile, business orders open in the system browser with a separate sign-in.

## Try ShipPilot

Use an assigned account and an internet connection for the hosted service. **[Run from source](#run-from-source)** to try it on your own PC without a hosted account.

- **[Web console](docs/role-workstations.md)** — Open the HTTPS address from your administrator. Choose a station to see the parcels waiting for your team.
- **[Windows 2.4.0 EXE](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-Windows-x64.exe)** — Work with the same records on a Windows x64 PC with .NET Framework 4.8 and Edge WebView2. [Windows guide](docs/ONLINE.md)
- **[Android 2.4.0 APK](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-Android.apk)** — Mark a parcel diagram, compare weights and share a review note on Android 8 or later. The app does not take photos. [Android guide](android/README.md)
- **[iOS 2.4.0 unsigned IPA](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-iOS-unsigned.ipa)** — Use the same inspection records and notes on iOS 16 or later. Sign the app for your device before installation. [iOS guide](ios/README.md)

<details>
<summary>Verify a download or move from version 1.9</summary>

Compare the file's SHA-256 hash with the checksum on its release page. The Android APK is signed. The Windows EXE has no publisher signature.

The online workstation does not migrate data from [standalone 1.9](https://github.com/ScottyMullins/ShipPilot/releases/tag/v1.9.0). Keep the original installation and backups until you have verified the migration.

</details>

## Investigate a 1 kg discrepancy

After a supervisor generates the [practice orders](docs/order-center-and-simulation.md), search for `MO-00000001` in the order center. The shipment weighed **2,500 g**. The return weighed **1,500 g**.

![Order MO-00000001 shows a 1,000 g difference and awaits manual review](docs/images/balance.png)

1. **Match the claim.** Open the return under that order. Two claims can share the same packing footage. Each has its own return records, attachments and review history.
2. **Account for the weight.** Compare the packing and unpacking records. Check the goods, packaging and any ice packs separately before drawing a conclusion.
3. **Record the review.** Ask for missing evidence or explain the finding. If after-sales requests a signed export, a different supervisor checks the originals and approves the package. The recipient can [verify it offline](docs/order-evidence.md).

**Business inspection · 2.7.0 preview.** Compare shipments with returns using [approved images and video frames](docs/business-inspection.md). Sharing starts off and requires a supervisor for each request. A different reviewer records the assessment.

**Optional practice AI review.** An authorized supervisor can crop a synthetic image, check the preview and approve a [cloud analysis](docs/cloud-recognition-and-review.md). Each request may incur a charge. Reviewers compare the result with the original and can continue manually if the service is unavailable. AI cannot issue a refund or assign fault.

<details>
<summary>See how the five teams share the work queue</summary>

Shipping follows the green line. Returns, after-sales and risk review follow the blue line. Supervisors use the management row. Each square represents a parcel. Orange marks work that is blocked or due soon.

![Station map showing outbound work, returns, management and the next action for each parcel](docs/images/line-map.png)

</details>

## Choose a region

New workspaces start in **English**, with **Los Angeles time** and **USD**. Choose **中文** on the sign-in page or in the top bar. Changing the interface language leaves the warehouse settings intact.

A supervisor can open **Stations & devices → Regional settings** to select a preset, adjust the time zone and currency, and choose a warehouse, factory, sales platforms and carriers.

- **North America** — United States, Canada
- **Europe** — United Kingdom, France, Germany, Russia
- **Asia Pacific** — Australia, Japan, Singapore, South Korea, China, Hong Kong

The [12 presets](docs/regional-settings.md) include local date and number formats and sample products. The simulation directory covers **106 example facilities**, **54 sales platforms** and **47 carriers**. Selecting a name does not connect a store or book a shipment.

For a Vancouver warehouse, choose Canada and change the time zone to `America/Vancouver`. The order center then shows Vancouver time. Existing orders retain their original currency.

## Run from source

Use a short local path on **Windows x64** with Git, Python 3.12, Node.js 24 and a browser. The first launch downloads dependencies. In PowerShell, run each command in order and stop if one fails.

```powershell
git clone https://github.com/ScottyMullins/ShipPilot.git
Set-Location ShipPilot
.\start.cmd
```

Keep the launch window open. On first use, enter the setup code at the local address shown there. Create an [account administrator and a separate supervisor](docs/authentication-and-roles.md), then sign in as the supervisor to generate practice orders.

<details>
<summary>Setup, builds and hosting</summary>

- If Windows cannot find Python 3.12, set `P1_PYTHON` to the full path of its `python.exe`.
- If you already set `P1_PG_BIN`, run `npm.cmd ci --ignore-scripts --no-audit --no-fund` before building or testing.
- Run `npm.cmd run build` after editing the web console. The repository includes the built interface for a first launch.
- To build the online EXE, run `py -3.12 -B -m tools.build_online --origin $env:SHIPPILOT_ORIGIN` at the repository root. See the [Windows build guide](docs/ONLINE.md#build-and-verify) for prerequisites and output files.
- For a shared installation, follow the [Linux server guide](docs/server-operations.md).

</details>

## Check your changes

After setup, close the local workbench. With Chrome installed, run these commands from the repository root in PowerShell.

```powershell
npm.cmd install --prefix .local `
  --ignore-scripts --no-audit `
  --no-fund --no-save playwright@1.62.1
.\verify-baseline.cmd --mode fast
```

Use `.\verify-baseline.cmd --mode full` for the complete historical baseline. For a release, select **full** in [GitHub Actions](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml) to include the application suites on Windows and the Linux install and restart checks. See [testing by feature](docs/development-and-regression.md) and [Android checks](android/README.md).

## Find your way around

| Area | Source |
| --- | --- |
| Clients | [Web console](console) · [Built assets](public) · [Android](android) · [iOS](ios) |
| Warehouse operations | [Workstations and approvals](pilot) · [Capture](edge) · [Adapters](adapters) |
| Data and deployment | [Database](db) · [API contracts](contracts) · [Deployment](deploy) |
| Verification | [Tests](tests) · [Tools](tools) · [Acceptance archive](docs/README.md#acceptance-archive) |

[Technical report (EN)](docs/reports/ShipPilot-2.4.0-Technical-Report.pdf) · [技术报告 (中文)](docs/reports/ShipPilot-2.4.0-Technical-Report.zh-CN.pdf) · [Roadmap](docs/ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Report a security issue](SECURITY.md) · [Release notes](CHANGELOG.md)

ShipPilot is available under the [MIT License](LICENSE). Third-party components retain their own licenses. Keep the WebView2 and Cronet notices with the respective client distributions.
