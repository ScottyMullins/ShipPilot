# ShipPilot for Android

In 2.4.0, choose **Business orders · Open in browser** to reach the [business desk](../docs/business.md). Confirm the browser account separately and sign out of both sessions on a shared phone.

[中文使用说明](README.zh-CN.md) · [Release and verification report](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.4.0)

This app connects to the hosted ShipPilot service. It supports two tasks on return cases. An inspector can mark a location on a parcel diagram. A reviewer can compare weights, check available guidance and save a shared note. You need a network connection and a ShipPilot account with the appropriate permissions.

[Download the signed APK and checksum](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.4.0)

## Install and sign in

1. Check the SHA-256 of `ShipPilot-2.4.0-Android.apk` against its `.sha256` file. On Windows, run `Get-FileHash .\ShipPilot-2.4.0-Android.apk -Algorithm SHA256`. Stop if the values differ.
2. Open the APK on Android 8.0 or later. If necessary, grant installation permission to the app opening this file and revoke it afterwards. The package ID is `work.shippilot.mobile`. It can coexist with the offline demo.
3. Open **ShipPilot**. Choose **中文** on the start screen to switch languages. Choose **Test connection** to check the HTTPS sign-in service without sending any typed credentials. This check does not verify your permissions.
4. Sign in with your existing ShipPilot username and password. If prompted, enter your current password and choose a new one. An account used solely for account administration cannot inspect or review cases.

## Follow one case across two roles

| Task | Permission | Steps |
| --- | --- | --- |
| Locate a case | Returns, customer service, risk or management | Choose **SIM · Orders** for server-side simulations or **DESK · Workbench** for station records. Enter the complete order or return number and choose **Search**. |
| Mark a location | Returns or management | Choose **Inspector**, open the case, tap one cell or drag across several and choose **Save selection**. Reopen the case to confirm the mark. **Clear saved selection** removes the current mark. |
| Review | Customer service, risk or management | Choose **Reviewer**, reopen the same source and case, compare the readings, add a note of up to 500 characters and choose **Save note**. Wait for **Saved on the server**. Saving an empty note clears the current text. |

Only reviewers can read the shared note. A risk or management reviewer can also retrieve an existing AI result. Refreshing this view does not request a new recognition job. The diagram is a 4 × 3 illustration. No photo is taken or uploaded, and no refund or final decision is submitted.

## When something goes wrong

Use the 2.4.0 app and matching server to check save receipts and verify access when returning to the app.

- If a list is empty, check the source and clear your search. The app does not create orders. This deployment covers the existing DEMO / SHOP-A / WH1 workspace. A failed load has a separate refresh prompt.
- A weight is unavailable when there is no single, complete, verified whole-gram reading or when the evidence is on hold. Do not treat it as zero.
- If a save is unconfirmed, reconnect and choose **Check save status**. This checks the original request without submitting it again. Reopen the case on the same device with the same account and role to continue checking. If the result stays pending, contact a supervisor.
- If the app cannot check receipt support, it will not submit your edit. Check your connection and ask your administrator to confirm the server is up to date. Older operations may lack a historical receipt. Matching text alone cannot confirm the original save.
- To restore an edit, reopen the same source and case with the same account and role. Drafts are encrypted on this device for up to seven days. If the record has changed, preserve your edits before reloading and comparing the latest version. If storage fails, stay on the screen and preserve your work before leaving.
- When returning to the app, your account and permissions are checked again. Your draft stays hidden while offline. Reconnect and choose **Try again**. If your permissions changed, sign in again.
- If the connection check fails, verify network access and automatic date and time. Do not disable certificate verification. Return to the start screen and **Sign out** before handing the device to another person.

The public APK includes the trial service address. Sign-in is required. AI credentials stay on the server.

This build uses Internet access and network status. [Bundled network component notices](app/src/main/assets/Cronet-NOTICES.txt).

## Build from source

Use JDK 21, Android SDK 36 and the included Gradle 8.14 wrapper. From `android`, run the following command. Use `gradlew.bat` on Windows. Replace the example with an HTTPS origin under your control, without a path. The default is localhost. Sign the release separately and keep signing material outside the checkout.

```sh
./gradlew -PapiOrigin=https://service.example.org :app:testReleaseUnitTest :app:lintRelease :app:assembleRelease
```

## Verify in isolation

1. Set up Python, PostgreSQL and ffprobe at the [repository root](../README.md). Run `python -B -m pytest -q tests/mobile_online.py tests/test_online_service.py`. The mobile API inventory lives in `tests/baseline/mobile-v1.json`.
2. From the root, run `python -B -m tools.mobile_lab`. After READY, copy `.local/mobile-lab/mobile-lab.crt` to `android/qa/res/raw/qa_public.crt`. Create the raw folder if needed. Refresh this temporary certificate for each lab session. Only the loopback debug variant accepts it.
3. Connect only a dedicated emulator, run `adb reverse tcp:16443 tcp:16443`, then run `./gradlew -PapiOrigin=https://localhost:16443 :app:connectedDebugAndroidTest` from the android folder. The two-operator test only runs against the disposable local database.
4. Create an empty `.local/mobile-lab/mobile-lab.stop` in the repository or wait for the 30-minute timeout. After the lab has cleaned up its temporary state, remove the stop marker before restarting.

Mobile records use the separate `ship_mobile` PostgreSQL schema. Each write carries a version and idempotency key. Reload and reconcile a changed record before retrying. Back up the database before upgrading or rolling back and preserve all mobile annotations.
