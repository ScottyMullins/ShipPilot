# Publish the three clients together

Use one tag, one release page and one checksum list. The maintained client version lives in `CLIENT_VERSION`. The desktop launcher and host, Android manifest and iOS targets must agree with it. A change to a single client still requires a new build of each client. Keep server migrations and historical evidence at their original versions.

## Prepare a release candidate

1. Use a clean checkout. Choose a higher semantic version and update the manifests together. Android and iOS build numbers are `major × 10000 + minor × 100 + patch`. Minor and patch can each range from 0 to 99. Run `python -m tools.client_versions --tag v2.2.0` with the intended tag.
2. Run `python -m pytest tests/client_release.py`, the full Windows and Linux acceptance workflow, and the native iOS checks on the release candidate. Verify every job and the tested revisions. Rerun affected checks after any fix.
3. On a trusted release workstation, set `SHIPPILOT_ORIGIN` to the managed HTTPS origin, without a path, credentials, trailing slash or nonstandard port. Keep it out of source, public job logs and screenshots. All three public binaries contain the service address. They must contain no account secrets or AI provider keys.
4. Follow the [Windows build guide](ONLINE.md) with `--window-tests` and run the packaged EXE with `--check`. Follow the [Android guide](../android/README.md) with the same origin. Sign locally with the existing app key. Test an upgrade from the previous signed APK and the two-role workflow using a disposable service.
5. Download the device template from the passing macOS job for the same iOS sources. Keep its placeholder. The packaging command updates only the unsigned app's Info.plist. Confirm the iOS device build, simulator tests and unsigned status before publishing. Do not distribute a simulator build as an IPA.

## Stage the files

In PowerShell at the repository root, put Android SDK build tools and Java on PATH. Use a private directory outside the checkout. In this example it is the sibling directory `release-input`. Supply the EXE and its companion `WebView2.txt` in `win`, the two signed APKs, the device template and three reviewed documents (`GUIDE.md`, `GUIDE.zh-CN.md`, `VERIFICATION.md`). The report must distinguish simulation, anonymous endpoint checks, signed builds and real hardware.

```powershell
python -m tools.package_clients --tag v2.2.0 --exe ../release-input/win/ShipPilot-Online-x64.exe --apk ../release-input/new.apk --previous-apk ../release-input/previous.apk --ipa ../release-input/InspectionDemo-unsigned.ipa --reports ../release-input --out ../release-assets
```

A successful run creates a fresh directory containing all three binaries, their individual checksums, the verification report, guides, license, notices and `SHA256SUMS.txt`. Check the hashes again after transfer. If validation fails, correct the inputs. Keep the prior release available.

## Publish one release

Create one GitHub draft for the approved revision. Attach exactly the staged files. Compare the uploaded names, byte sizes and SHA-256 digests to the local files before publishing. Publish the entire draft as latest only after all required checks pass. Confirm anonymous downloads work, verify the assets again and retain prior tags and download links. If a defect is found after publication, mark the affected release and issue a higher patch version for all three clients. Never replace a previously published binary in place.
