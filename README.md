# ShipPilot

**Film it. Weigh it. Seal it.** ShipPilot records a parcel on the way out and again on the way back, so a disputed return is settled by **footage and weight**, not by argument.

[![Checks](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml/badge.svg)](https://github.com/ScottyMullins/ShipPilot/actions/workflows/acceptance.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-0f7a6c)](LICENSE)

[简体中文](README.zh-CN.md) · [Download for Windows](https://github.com/ScottyMullins/ShipPilot/releases/latest) · [Roadmap](docs/ROADMAP.md) · [Contribute](CONTRIBUTING.md) · [Report a security problem](SECURITY.md)

> [!IMPORTANT]
> **ShipPilot is a software trial.** Orders, devices and images are **simulated**. No real camera, scale, shop or refund is connected yet. **Keep personal information out of it.**

![The line map: parcels go out on the green line and come back on the blue one](docs/images/line-map.png)

**The whole system is one line map.** Every page is a stop, and the squares are the parcels waiting there. **Pick a stop to work on that step.** Orange means due soon.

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

## Try it on Windows

1. **Download** the installer and its checksum from [Releases](https://github.com/ScottyMullins/ShipPilot/releases/latest). Python, PostgreSQL and the browser app are included.
2. **Open `ShipPilot.exe`** and choose **Single PC**. The program checks the PC before it writes anything.
3. **Start the workbench.** It opens in its own window. Create the first administrator with the **setup code** shown in the program.
4. **Generate test orders** at the **Orders** stop, then look up `MO-00000001`. It left at **2,500 g** and came back at **1,500 g**.

![The Windows program: start, check-up, space, backups, acceptance, packages and version](docs/images/program.png)

The interface is in **English and Chinese**. Switch at any time without losing what you typed.

> **The pictures show the current source.** The 1.9.0 installer still has the earlier look, and its first choice is called *Standalone workstation*.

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
| You want it on a Linux server | Follow the [hosting guide](docs/服务器部署与运维.md) (Chinese) |

## Check your changes

| When | Command |
| --- | --- |
| **Every change** | `.\verify-baseline.cmd --mode fast` |
| **Before a release** | `.\verify-baseline.cmd --mode full` |
| **One area** | `.\verify-orders.cmd`, `.\verify-dossier.cmd`, `.\verify-advice.cmd` or `.\verify-hosting.cmd` |
| **Recognition, samples, languages, sign-in** | `.\.venv\Scripts\python.exe -B -u -m tools.verify_languages --reports artifacts/languages` (or `verify_recognition`, `verify_samples`, `verify_access`) |

Every pull request runs these on **Windows** and tests a clean install on **Linux**. The [1.9.0 results](docs/acceptance/1.9.0/README.md) list each check.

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
