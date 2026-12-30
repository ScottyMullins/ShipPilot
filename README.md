# ShipPilot

**Film it. Weigh it. Seal it.** ShipPilot records a parcel on the way out and again on the way back, so a disputed return is settled by **footage and weight**, not by argument.

[![Checks](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml/badge.svg)](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-0f7a6c)](LICENSE)

[简体中文](README.zh-CN.md) · [Windows online client](docs/ONLINE.md) · [Roadmap](docs/ROADMAP.md) · [Contribute](CONTRIBUTING.md) · [Report a security problem](SECURITY.md)

> [!IMPORTANT]
> **ShipPilot is a software trial.** Orders, devices and images are **simulated**. No real camera, scale, shop or refund is connected yet. **Keep personal information out of it.**

![The line map: parcels go out on the green line and come back on the blue one](docs/images/line-map.png)

**The whole system is one line map.** Every page is a stop, and the squares are the parcels waiting there. **Pick a stop to work on that step.** Orange means due soon.

## Choose a region

ShipPilot starts in English with Los Angeles time and USD. Supervisors can choose from 12 regional presets under **Stations & devices → Regional settings**. Each preset supplies a local date and number format, warehouse and factory examples, carriers, sales platforms and a sample product catalog. The language selector includes Simplified Chinese.

[Regional settings](docs/regional-settings.md) · [Engineering guides](docs/README.md)

## One parcel, start to finish

```mermaid
flowchart LR
  A[Order] --> B[Pack and film] --> C[Weigh] --> D[Seal] --> E((Customer))
  E --> F[Receive] --> G[Unpack and reweigh] --> H[Risk review] --> I[Second approval] --> J[Signed evidence]
```

| Who | Does what | What it leaves behind |
| --- | --- | --- |
| **Shipping** | Matches the order, films, weighs and seals | **Two camera angles and a locked weight** |
| **Returns** | Films the unpacking and weighs each part | **Itemised weights and an inspection result** |
| **After-sales** | Links the case and asks for what is missing | **One case for each dispute** |
| **Risk review** | Compares both sides and decides | **An opinion with its reason** |
| **Management** | Approves, audits and hands over shifts | **A second person behind every approval** |

![A balance that leans: 2,500 g went out and 1,500 g came back](docs/images/balance.png)

**You see a problem before you read a number.** The balance leans as far as the two weights differ.

## Why the record can be trusted

- **Originals are never overwritten.** A correction is added next to the first record.
- **Two people decide.** Nobody approves their own request.
- **Evidence travels.** An exported package is signed and can be **checked offline**.
- **AI only assists.** It can point at a damaged item. It **cannot refund or judge**.

## Android online client

[Download Android 2.1.0](https://github.com/ScottyMullins/ShipPilot/releases/tag/android-v2.1.0) · [Install, use or build the app](android/README.md)

Inspectors mark a parcel diagram. Reviewers open the same case to compare weights and save notes. Each operator needs an authorized account and a network connection. The trial uses simulated orders and does not capture photos.

## Use the online workstation

1. **Get the program.** Download `ShipPilot-Online-x64.exe` from the [Windows 2.0 release](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.0.0) or build it as shown below.
2. **Open it** on a connected Windows x64 PC with WebView2. Sign in with your assigned account. English is the default. Choose **中文** at the top to switch.
3. **Look up the same order** from another authorized station. Both work with the same server records. Old standalone data stays on the original PC until separately migrated.
4. **Ask for a cloud check.** A supervisor with approval rights can check a cropped preview and authorize a cloud request. Risk reviewers can verify the result against the original. If the cloud is unavailable, continue manual review.

**To build it yourself**, you need Windows x64, Python 3.12 and a network connection. Clone this repository, or download it as a ZIP and unpack it. Open PowerShell in its folder and run:

```powershell
py -3.12 -B -m tools.build_online
```

The finished program is in `artifacts\online`. The **[online workstation guide](docs/ONLINE.md)** explains how to check the file, how server versions differ and what to do after a lost connection.

> **No account?** The program opens one managed site only. To try ShipPilot on your own PC, use the [1.9.0 installer](https://github.com/ScottyMullins/ShipPilot/releases) with the earlier standalone workflow, or [run it from source](#run-from-source).

## Run from source

You need **Windows x64, Python 3.12, Node.js 24, Git and Chrome**. Use a short local path. Stop if a step fails.

```powershell
git clone https://github.com/ScottyMullins/ShipPilot.git
Set-Location ShipPilot
.\prepare.cmd
npm.cmd install --prefix .local --ignore-scripts --no-audit --no-fund --no-save playwright@1.62.1
npm.cmd run build
.\start.cmd
```

**Keep the launch window open.** It shows the local address and the setup code.

| If this happens | Do this |
| --- | --- |
| Python 3.12 is not found | Set `P1_PYTHON` to its `python.exe` |
| `P1_PG_BIN` is already set | Run `npm.cmd ci --ignore-scripts --no-audit --no-fund` before the build |
| You want it on a Linux server | Follow the [hosting guide](docs/server-operations.md) |

## Check your changes

| When | Command |
| --- | --- |
| **Every change** | `.\verify-baseline.cmd --mode fast` |
| **Before a release** | `.\verify-baseline.cmd --mode full` |
| **One area** | `.\verify-orders.cmd`, `.\verify-dossier.cmd`, `.\verify-advice.cmd` or `.\verify-hosting.cmd` |
| **Recognition, samples, languages, sign-in** | `.\.venv\Scripts\python.exe -B -u -m tools.verify_languages --reports artifacts/languages` (or `verify_recognition`, `verify_samples`, `verify_access`) |

Pull requests run the Windows application suites, the fast baseline and a clean Linux install. Select **full** in the manual acceptance workflow for the complete baseline. The [1.9.0 results](docs/acceptance/1.9.0/README.md) list each check.

## Find your way around

| Folder | What is inside |
| --- | --- |
| [console](console) | The web app, written in Vue and TypeScript |
| [public](public) | The **built** web app. Rebuild it whenever `console` changes |
| [pilot](pilot) | Accounts, evidence, approvals and the Windows program |
| [edge](edge) and [adapters](adapters) | Capture, weighing and the order source |
| [db](db) and [contracts](contracts) | Database migrations and interface contracts |
| [deploy](deploy) | Windows installer and Linux hosting |
| [tests](tests) and [tools](tools) | Simulated days, browser checks and release gates |

## License

ShipPilot is released under the [MIT License](LICENSE). The Windows installer also carries Python, PostgreSQL, ffprobe and other components **under their own licenses**, which are listed in the `licenses` folder of an installation.
