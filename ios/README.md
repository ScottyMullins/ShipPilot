# ShipPilot for iOS

[简体中文](README.zh-CN.md) · [Get the three clients](https://github.com/ScottyMullins/ShipPilot/releases/tag/v2.4.0)

Use an iPhone running iOS 16 or later with an internet connection and an assigned ShipPilot account. The **unsigned IPA requires signing and provisioning for the device**. It cannot be installed directly from the download page. Ask your administrator to sign it or build it in Xcode with an authorized team and provisioning profile. Verify the original download against `SHA256SUMS.txt` before signing. Signing changes the file's hash.

In 2.4.0, choose **Business orders · Open in browser** to reach the [business desk](../docs/business.md). Confirm the browser account separately and sign out of both sessions on a shared phone.

## Review a return

1. Launch ShipPilot. English opens by default. Choose **中文** on the home screen to switch languages. Tap **Test connection** to check the login service without sending any text in the fields.
2. Sign in and replace a temporary password if prompted. Select **Practice** for simulated orders or **Workstation** for records created on a desk. Only authorized roles appear.
3. As an inspector, find a reference, open the case and mark a rectangle on the parcel diagram. Confirm the selection. A diagram is a location aid, not a product photograph.
4. As a reviewer, reopen that case, check the two weights and add a shared note. Notes accept up to 500 Unicode code points. A missing weight means no verified reading is available. Risk reviewers and supervisors can read completed AI suggestions when available. Check the original evidence before deciding.

If a save is unconfirmed, retry that change once with the same request. When another operator has updated the case, keep a copy of your draft, return to the list and reopen it. Verify the latest record before saving again. Sign out on the home screen before handing over the phone. Reopen the same case under the same account and role on this device to recover protected edits for up to seven days. If the app reports a storage error, preserve the edit before leaving. Returning online never uploads a draft automatically.

Use synthetic data only. The app sends sign-in data and work entries over HTTPS to the configured service. Accounts and shared notes remain subject to the operator's retention policy. The app does not initiate AI jobs, capture photos or authorize refunds.

## Build a private copy

Use Xcode 26 on macOS. Open `InspectionDemo.xcodeproj` and choose the InspectionDemo scheme. The checked-in configuration deliberately refuses connections. For a signed local build, set `ShipPilotOrigin` in a private copy of `Config/Info.plist` to the managed HTTPS origin without a trailing slash. Keep the address and signing material out of source control.

For the unified unsigned release, leave the source placeholder unchanged and follow the [client release procedure](../docs/client-release.md). Test fixtures are available only to debug builds with an explicit fixture launch argument.
