"""Build an unsigned, customer-specific client set on the private Windows build host."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from tools.build_online import CLIENT, build
from tools.client_versions import ROOT, check, release
from tools.enterprise import load
from tools.package_clients import pin_ipa, require


def verify_android(path, origin, site_id, aapt):
    version, code = release()
    result = subprocess.check_output([str(aapt), "dump", "badging", str(path)], text=True, errors="replace")
    expected = f"name='work.shippilot.mobile.c{site_id}' versionCode='{code}' versionName='{version}'"
    require(expected in result and "application-debuggable" not in result, "Incorrect Android package")
    with ZipFile(path) as apk:
        require(
            not apk.testzip() and not any("qa_public" in name for name in apk.namelist()), "Invalid APK"
        )
        require(
            any(origin.encode() + b"\0" in apk.read(n) for n in apk.namelist() if n.endswith(".dex")),
            "Incorrect Android site",
        )


def stage(config, template, digest, target, aapt):
    version = check()
    require(
        not target.exists() and not target.resolve().is_relative_to(ROOT), "Choose a fresh private folder"
    )
    require(not config.resolve().is_relative_to(ROOT), "Keep the profile outside this checkout")
    require(hashlib.sha256(template.read_bytes()).hexdigest() == digest, "Unexpected iOS template digest")
    site = load(config)
    customer = site.enterprise["site_id"]
    origin = "https://" + site.host
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        tmp = Path(folder)
        out = tmp / "clients"
        out.mkdir()
        prefix = "ShipPilot-" + version + "-"
        ipa = out / (prefix + "iOS-unsigned.ipa")
        pin_ipa(template, ipa, origin, customer=customer)
        build(tmp / "desktop", ROOT / ".local/wv2", origin=origin)
        win = tmp / "desktop" / CLIENT
        require(origin.encode("utf-16-le") in win.read_bytes(), "Incorrect Windows site")
        shutil.copyfile(win, out / (prefix + "Windows-x64.exe"))
        for file in ("LICENSE.txt", "WebView2.txt"):
            shutil.copyfile(tmp / "desktop" / file, out / file)
        shutil.copyfile(ROOT / "android/app/src/main/assets/Cronet-NOTICES.txt", out / "Cronet-NOTICES.txt")
        # The wrapper consumes no credentials. Only the separate signing workstation holds signing keys.
        cmd = [
            str(ROOT / "android/gradlew.bat"),
            "--offline",
            "--no-daemon",
            "--max-workers=2",
            "testDebugUnitTest",
            "assembleRelease",
            "-PapiOrigin=" + origin,
            "-PcustomerSite=" + customer,
        ]
        subprocess.run(cmd, cwd=ROOT / "android", check=True, timeout=1800)
        apk = out / (prefix + "Android-unsigned.apk")
        shutil.copyfile(ROOT / "android/app/build/outputs/apk/release/app-release-unsigned.apk", apk)
        verify_android(apk, origin, customer, aapt)
        (out / "build.json").write_text(
            json.dumps(
                dict(
                    version=version,
                    site_id=customer,
                    private=True,
                    signing_required=True,
                    template_sha256=digest,
                ),
                indent=2,
            )
            + "\n",
            encoding="ascii",
        )
        hashes = "".join(
            hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n" for p in sorted(out.iterdir())
        )
        (out / "SHA256SUMS.txt").write_text(hashes, encoding="ascii", newline="\n")
        require(not target.exists(), "Target already exists")
        out.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("config", "template", "out", "aapt"):
        parser.add_argument("--" + field, required=True, type=Path)
    parser.add_argument("--template-sha256", required=True)
    opts = parser.parse_args()
    os.umask(0o077)
    stage(opts.config, opts.template, opts.template_sha256, opts.out, opts.aapt)
    print("Private build complete. Sign and verify each package before distribution.")
