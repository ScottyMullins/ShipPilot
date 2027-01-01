# Use the online workstation

[简体中文](ONLINE.zh-CN.md)

Open **[ShipPilot-2.4.0-Windows-x64.exe](https://github.com/ScottyMullins/ShipPilot/releases/download/v2.4.0/ShipPilot-2.4.0-Windows-x64.exe)** on a connected Windows x64 PC with .NET Framework 4.8 and Microsoft Edge WebView2 Runtime. The client opens the managed ShipPilot site over HTTPS. Sign in with the account your administrator assigned. Use **中文** on the sign-in page or in the top bar to switch languages. Select **Practice → Business** to check [business access](business.md).

The desktop window and the web console use the same server accounts, orders, original media, case history and recognition records. A new PC can open existing server records after sign-in. Opening the EXE does not migrate data from a standalone installation. Keep that installation and its backups if you still need its records.

**Use simulated orders, devices and pictures only.** The site can make billable model calls when enabled. Keep real labels, faces, addresses, phone numbers and customer information out of the trial.

## Check a return together

1. In the order center, find `MO-00000001` if the supervisor has already generated the practice orders. Verify that the shipment was 2,500 g and the return was 1,500 g. Open the evidence for the same claim on both desks.
2. Have the after-sales operator attach a synthetic image. The supervisor opens the AI review panel, chooses the relevant image, crops it and inspects the preview. The updated site shows **Cloud recognition · 6.3 Astra**. On a 1.9 site select cloud recognition explicitly. A local practice result does not verify cloud access.
3. Only a user with management and approval rights can send previews. Check each image, confirm this specific transfer and submit once. The server requests `gpt-6.3-astra` with `xhigh` reasoning. The app has no provider address, key or model settings. A request can incur charges even if the answer arrives late.
4. From the risk desk, refresh the case, check the same recognition record against the original and save the review. Refresh the supervisor's view to see it. The model never decides responsibility or issues a refund. Sign out before handing over a shared PC.

## When work is interrupted

| Symptom | What to do |
| --- | --- |
| Cannot connect or verify a certificate | Check the network and PC clock. Ask the operator to check the service and certificate. Never bypass the warning. |
| WebView2 is unavailable | Ask IT to install or repair Microsoft Edge WebView2 Runtime and check local write access. |
| Connection lost during a save | Keep the window open. Check the connection, then refresh the relevant record and look for the previous submission. If a request is still marked unconfirmed, use the original request ID to retry. |
| Cloud recognition unavailable | Check image access, role, service status and quota. Continue manual review. The updated server will not substitute a demo job. |
| Sign-out failed | Keep the station attended. Reconnect and sign out, or lock Windows and contact the administrator. Closing the app can discard drafts. |

The app uses a private WebView2 session. Runtime files live under `%LOCALAPPDATA%\ShipPilotOnline`. Explicitly exported files remain where the operator saved them. There is no offline write queue.

## Build and verify

In PowerShell at the repository root, use Python 3.12 and the Windows .NET Framework compiler. The build fetches a checksum-pinned WebView2 SDK from NuGet on first use. It runs the navigation and sign-in contract checks before writing the EXE, notices and SHA-256 file to `artifacts\online`.

Set `SHIPPILOT_ORIGIN` in this terminal to the managed HTTPS origin without a trailing slash. Local builds use the name below. Published builds include the version in the filename.

```powershell
py -3.12 -B -m tools.build_online --origin $env:SHIPPILOT_ORIGIN
Get-FileHash .\artifacts\online\ShipPilot-Online-x64.exe -Algorithm SHA256
```

Compare the hash with the matching build's `SHA256SUMS.txt`. This build does not apply a Windows publisher signature. Redistribute the license and WebView2 notices with it.

After the [developer setup](../README.md#run-from-source), build the web app and run the isolated checks with a fresh reports directory.

```powershell
npm.cmd run build
.\.venv\Scripts\python.exe -B -u -m tools.verify_online --reports artifacts/online-acceptance
```

On a Windows desktop with WebView2, add `--window-tests` to the verification command to exercise the actual window against eight local responses, including a failed reload. For a managed server, use the [online upgrade procedure](ONLINE-UPGRADE.md).

These checks use disposable PostgreSQL data, a local HTTPS site, two browser profiles and a simulated provider transport. They do not log into a production account. For a separate read-only connection check, run the following from the repository root.

```powershell
$client = Start-Process .\artifacts\online\ShipPilot-Online-x64.exe -ArgumentList '--check' -Wait -PassThru -WindowStyle Hidden
$client.ExitCode
```

Zero confirms the secure login page and language switch in WebView2. It does not prove an account can sign in or a live model can process an image. The server delivers the web interface. Deploy the matching web build and backend together to turn on the updated online behavior.

## Recover a connection

Expand the connection status to check recent probe counts and the last round trip. A slow check takes at least two seconds. A failed read can retry twice. Leave the window open while the service is unavailable. A certificate warning requires operator attention. Never disable verification.

On a matching hosted server, orders and handoffs stage a protected request ID and payload before sending a change. When the reply is missing, reopen the same desk under the same account and use the original retry button. Compare the record before starting a different operation. Pending requests expire after seven days or an account revision change. If the initial staging request never reached the service, keep the page open. Unsubmitted forms and file selections can be lost on close. For other actions, check the latest record or job before retrying.

The management panel shows the last 120 checks per platform within one hour. A silent platform becomes unknown after 150 seconds. Server processing time excludes public routing and device delays. Backgrounding the app pauses checks. These statistics describe received probes only and reset on restart.
