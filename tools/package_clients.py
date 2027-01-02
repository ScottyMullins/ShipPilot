"""Stage one verified Windows, Android and iOS set on the release workstation."""

import argparse
import hashlib
import os
import plistlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from core.origin import site_host
from tools.client_versions import ROOT, check, release

APP = "Payload/InspectionDemo.app/"
INFO = APP + "Info.plist"
MARKER = "https://service.example.invalid"


def require(test, message):
    if not test:
        raise ValueError(message)


def pin_ipa(source, dest, origin, *, customer=None):
    """Customize only the unsigned app's Info.plist, preserving executable mode bits."""
    site_host(origin)
    require(not origin.endswith((".invalid", ".example", ".localhost")), "Missing release origin")
    version, build = release()
    with ZipFile(source) as original:
        names = original.namelist()
        require(len(set(names)) == len(names) and INFO in names, "Ambiguous bundle")
        require(all(n == "Payload/" or (n.startswith(APP) and "\\" not in n and ".." not in n.split("/"))
                    for n in names), "Unexpected IPA entry")
        require(not any("_CodeSignature" in n or n.endswith(".mobileprovision") for n in names), "Signed IPA")
        require(sum(i.file_size for i in original.infolist()) <= 200_000_000, "IPA too large")
        info = plistlib.loads(original.read(INFO))
        expected = dict(CFBundleIdentifier="work.shippilot.mobile", CFBundleDisplayName="ShipPilot",
                        CFBundleShortVersionString=version, CFBundleVersion=build,
                        CFBundleSupportedPlatforms=["iPhoneOS"], ShipPilotOrigin=MARKER)
        require(all(info.get(k) == v for k, v in expected.items()), "Unexpected IPA metadata")
        executable = APP + info["CFBundleExecutable"]
        require(original.getinfo(executable).external_attr >> 16 & 0o111, "Missing executable mode")
        require(not info.get("NSAppTransportSecurity", {}).get("NSAllowsArbitraryLoads"), "Insecure transport")
        require("ShipPilotSite" not in info,"Unexpected private template")
        if customer is not None:
            require(re.fullmatch("[0-9a-f]{32}",customer), "Invalid customer ID")
            info["ShipPilotSite"] = customer
            info["CFBundleIdentifier"] += ".c"+customer
        info["ShipPilotOrigin"] = origin
        with ZipFile(dest, "x") as target:
            for item in original.infolist():
                data = original.read(item)
                if item.filename == INFO:
                    data = plistlib.dumps(info, fmt=plistlib.FMT_BINARY)
                target.writestr(item, data)
    with ZipFile(source) as original, ZipFile(dest) as output:
        require(output.testzip() is None and output.namelist() == names, "IPA integrity error")
        require(plistlib.loads(output.read(INFO)) == info, "IPA configuration mismatch")
        for name in names:
            if name != INFO:
                require(original.read(name) == output.read(name), "Unexpected change to app contents")


def run(*args):
    return subprocess.check_output(args, text=True, errors="replace", timeout=90)


def signer(apk):
    result = run(shutil.which("apksigner.bat") or "apksigner", "verify", "--print-certs", str(apk.resolve()))
    values = re.findall(r"Signer #\d+ certificate SHA-256 digest: ([0-9a-f]{64})", result)
    require(len(values) == 1, "Expected a single Android signing certificate")
    return values[0]


def stage(args):
    version = check()
    code = release()[1]
    origin = os.environ.get("SHIPPILOT_ORIGIN", "")
    site_host(origin)
    base = "ShipPilot-" + version
    require(args.tag == "v" + version, "Tag mismatch")
    require(not args.out.exists() and not args.out.resolve().is_relative_to(ROOT), "Use a fresh external directory")
    require(signer(args.apk) == signer(args.previous_apk), "Android signing key changed")
    manifest = run(shutil.which("aapt") or "aapt", "dump", "badging", str(args.apk))
    require(f"name='work.shippilot.mobile' versionCode='{code}' versionName='{version}'" in manifest
            and "application-debuggable" not in manifest, "Android version or build type mismatch")
    with ZipFile(args.apk) as apk:
        require(any(origin.encode() in apk.read(n) for n in apk.namelist() if n.endswith(".dex")), "Wrong APK origin")
        require(not any("qa_public" in n for n in apk.namelist()), "Unexpected QA certificate")
    binary = args.exe.read_bytes()
    require(binary.startswith(b"MZ") and origin.encode("utf-16-le") in binary, "Wrong Windows origin")
    data = run("powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
               "(Get-Item -LiteralPath '" + str(args.exe.resolve()).replace("'", "''") + "').VersionInfo.ProductVersion")
    require(data.strip() == version, "Wrong Windows version")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        out = Path(tmp) / "assets"
        out.mkdir()
        exe = out / (base + "-Windows-x64.exe")
        apk = out / (base + "-Android.apk")
        ipa = out / (base + "-iOS-unsigned.ipa")
        pin_ipa(args.ipa, ipa, origin)
        shutil.copyfile(args.exe, exe)
        shutil.copyfile(args.apk, apk)
        shutil.copyfile(ROOT / "LICENSE", out / "LICENSE.txt")
        shutil.copyfile(args.exe.parent / "WebView2.txt", out / "WebView2.txt")
        shutil.copyfile(ROOT / "android/app/src/main/assets/Cronet-NOTICES.txt", out / "Cronet-NOTICES.txt")
        for name in ("GUIDE.md", "GUIDE.zh-CN.md", "VERIFICATION.md"):
            shutil.copyfile(args.reports / name, out / name)

        def line(path):
            return hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name + "\n"

        for path in (exe, apk, ipa):
            (out / (path.name + ".sha256")).write_text(line(path), encoding="ascii", newline="\n")
        hashes = "".join(line(path) for path in sorted(out.iterdir()))
        (out / "SHA256SUMS.txt").write_text(hashes, encoding="ascii", newline="\n")
        out.rename(args.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    for option in ("exe", "apk", "previous-apk", "ipa", "out", "reports"):
        parser.add_argument("--" + option, required=True, type=Path)
    stage(parser.parse_args())
