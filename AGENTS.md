# Instructions for AI coding tools

[简体中文](AGENTS.zh-CN.md)

**ShipPilot** keeps proof of what was packed and what came back, so a disputed return can be settled. Orders, devices and pictures are **all simulated**.

This page lists commands and traps that are hard to see from the code. **[CONTRIBUTING.md](CONTRIBUTING.md) applies to you too.** Its house rules cover evidence, approvals, languages and page design.

## Start here

- **Update first** with `git pull --ff-only`. Another person or tool may have pushed.
- **Set up** as the [README](README.md#run-from-source) describes. Its [folder table](README.md#find-your-way-around) shows where things are.
- **Stay in the repository root.** The checks refuse to start anywhere else.

## Commands

| When | What to run |
| --- | --- |
| **`console` changed** | `npm run build` (`npm.cmd` on Windows). It checks the types and rebuilds `public`. Commit both folders |
| **Any code changed, on Windows** | `.\verify-baseline.cmd --mode fast` |
| **One area, on Windows** | The commands in the [README](README.md#check-your-changes). Give `--reports` a **new folder** each time |
| **One test file, on Linux** | `python -m pytest -q tests/trade_center.py`, with Python 3.12 and `requirements.lock` installed. Set `P1_PG_BIN` to the `bin` folder of PostgreSQL and `P1_FFPROBE` to `ffprobe`. PostgreSQL refuses to run as root |
| **A large change or a release** | `gh workflow run acceptance.yml --ref <branch> -f scope=full`. It takes 40 to 60 minutes |
| **Only documents changed** | No tests. Open every link you touched |

## Tests

- **Plain `pytest` misses most tests.** It only finds files named `test_*.py`, and most have other names. Name the file you want.
- **Older tests are frozen.** The full run compares them with archived reports. If `tests/baseline/v1.2.0.json` lists a file, such as `tests.identity_accounts`, do not add, rename or remove tests in it. The browser checks in that list are frozen too.
- **New tests go into a newer file** that a `tools/verify_*.py` runs, and into the list that tool reads. For sign-in, names, the line map and the Windows program, use `tools/verify_access.py` and `tests/baseline/v2.0.0.json`. A new test file that no such tool runs never runs on GitHub.
- **A green pull request does not cover everything.** It skips most of the older tests. Start the full run before you call a large change finished.
- **Some tests imitate live cameras** and fail on a busy computer. Run at most four files at once. Repeat a failed file alone before you look for a bug.

## Files

- **Keep the line endings of each file.** Git converts nothing here. Most source files use CRLF, the others LF. `git ls-files --eol <file>` shows which one. If `git diff --stat` counts the whole file, you changed them.
- **Never edit `public` by hand.** It is built from `console`.
- **Scripts in `db` that create tables are locked.** The code knows their fingerprints and compares the tables on start. An edited script or an extra column stops the program.
- **C# has to compile as C# 5.** The build uses the compiler that comes with Windows, so `$"text"`, `?.` and `nameof` fail.
- **Every new text needs English.** Add it to `console/english.json`, or to `pilot/desktop_en.json` for the Windows program.
- **Simulated names need English too.** Pages leave fields such as `name`, `product` and `shop` untranslated, because people type them. Show a simulated name with `ui(name, false)`.
- **Documents come in pairs**, such as `ROADMAP.md` and `ROADMAP.zh-CN.md`. Change both.

## Ask the maintainer first

- **Database structure:** any new or changed table or column.
- **New packages.** Versions are locked in `requirements.lock` and `package-lock.json`.
- **Permissions:** who may see, approve or export something.
- **Publishing:** pushing to `main`, merging, tagging and releasing.

## Never

- **Edit archives.** That is everything in `docs/evidence*` and `docs/acceptance`.
- **Use the live site or the paid model in a test.** Tests use a local server and a stand-in model.
- **Run scripts from `deploy/hosting` on your own computer.** They change system services and belong on a server.
- **Commit private things:** real labels, faces, addresses or footage, passwords, keys or server details.
- **Rewrite history** that is already pushed.

## Before you say it is done

1. **Both languages** are there, in the interface and in the documents.
2. **`public` is rebuilt** if `console` changed.
3. **The checks for the area pass.** Say which ones you did not run.
4. **Both changelogs** have a line under *Unreleased* if users will notice the change. Write it as `- **Point.** Detail`, because the Windows program reads that list.
5. **You said what was only simulated.** No real camera, scale or shop has been connected yet.
6. **The person stays the author** of the commit. Credit only the tool that helped, as in [CONTRIBUTING.md](CONTRIBUTING.md#credit-contributors).
