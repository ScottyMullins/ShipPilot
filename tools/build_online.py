"""Build the online-only Windows client from a verified SDK and pinned sources."""

import argparse
import hashlib
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from core.origin import site_host

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "deploy" / "online"
PRODUCT = ROOT / "deploy" / "product"
VERSION = "1.0.4402.50"
PACKAGE = f"Microsoft.Web.WebView2.{VERSION}.nupkg"
SHA = "ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b"
URL = f"https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/{VERSION}/{PACKAGE.lower()}"
CORE = "Microsoft.Web.WebView2.Core.dll"
FORMS = "Microsoft.Web.WebView2.WinForms.dll"
LOADER = "WebView2Loader.dll"
CLIENT = "ShipPilot-Online-x64.exe"
HOST = "ShipPilot.Workstation.exe"


def digest(block):
    return hashlib.sha256(block).hexdigest()


def sdk(cache):
    path = cache / PACKAGE
    if not path.exists():
        cache.mkdir(exist_ok=True, parents=True)
        with urllib.request.urlopen(URL, timeout=75) as response:
            data = response.read(32 * 1024 * 1024)
        if digest(data) != SHA:
            raise ValueError("Invalid WebView2 download")
        path.write_bytes(data)
    if digest(path.read_bytes()) != SHA:
        raise ValueError("WebView2 SDK checksum mismatch")
    return path


def build(out, cache, window_tests=False, origin="https://service.example.invalid"):
    host = site_host(origin)
    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="ship-online-") as work:
        folder = Path(work)
        with zipfile.ZipFile(sdk(cache)) as package:
            for key in ("lib/net462/" + CORE, "lib/net462/" + FORMS, "runtimes/win-x64/native/" + LOADER):
                (folder / Path(key).name).write_bytes(package.read(key))
            notices = b"\r\n\r\n".join(package.read(k) for k in ("LICENSE.txt", "NOTICE.txt"))
            (folder / "WebView2.txt").write_bytes(notices)
        compiler = [str(csc), "/nologo", "/optimize+", "/warnaserror+", "/platform:x64", "/codepage:65001",
                    "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", "/r:System.Web.Extensions.dll"]
        window = ["/target:winexe", "/win32icon:" + str(PRODUCT / "app.ico"),
                  "/win32manifest:" + str(PRODUCT / "app.manifest")]
        # Pin both the binary and its test fixture to the same origin outside the checkout.
        def configured(source):
            text = source.read_text(encoding="utf-8")
            marker = "service.example.invalid"
            if marker not in text:
                raise ValueError(f"Missing origin marker in {source.name}")
            dest = folder / source.name
            dest.write_text(text.replace(marker, host).replace(marker.upper(), host.upper()), encoding="utf-8")
            return str(dest)

        policy = configured(SOURCE / "Policy.cs")
        view = configured(SOURCE / "Window.cs")

        def compile_app(*args):
            subprocess.run([*compiler, *args], cwd=folder, check=True, timeout=100)

        compile_app("/out:PolicyTests.exe", policy, configured(ROOT / "tests" / "online_policy.cs"))
        subprocess.run([str(folder / "PolicyTests.exe")], cwd=folder, timeout=30, check=True)
        compile_app(*window, "/out:" + HOST, "/r:" + CORE, "/r:" + FORMS, policy, view)
        if window_tests:
            compile_app(*window, "/out:Fixture.exe", "/r:" + CORE, "/r:" + FORMS, policy,
                        view, str(ROOT / "tests/online_window.cs"))
            shutil.copytree(ROOT / "public", folder / "public")
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
            for scenario, expected in (("online", 0), ("legacy", 0), ("setup", 73), ("local", 73),
                                       ("no-policy", 73), ("invalid", 73), ("unavailable", 71), ("reload", 71)):
                proc = subprocess.run(
                    [str(folder / "Fixture.exe"), "--check"], cwd=folder, timeout=60, startupinfo=startup,
                    env={**os.environ, "SP_TEST_CASE": scenario},
                )
                if proc.returncode != expected:
                    raise RuntimeError(f"Window check failed for {scenario} ({proc.returncode})")
                print("PASS WebView2", scenario, flush=True)
        files = (HOST, LOADER, CORE, FORMS, "WebView2.txt")
        compile_app(*window, "/out:" + CLIENT, str(SOURCE / "Launch.cs"),
                    *[f"/resource:{name},{name}" for name in files])
        target = out / CLIENT
        data = (folder / CLIENT).read_bytes()
        target.write_bytes(data)
        (out / "WebView2.txt").write_bytes(notices)
        (out / "LICENSE.txt").write_bytes((ROOT / "LICENSE").read_bytes())
        (out / "SHA256SUMS.txt").write_text(f"{digest(data)}  {CLIENT}\n", encoding="ascii")
        print(f"Built {CLIENT} ({len(data):,} bytes) SHA256 {digest(data)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=ROOT / "artifacts/online", type=Path)
    parser.add_argument("--cache", default=ROOT / ".local/wv2", type=Path)
    parser.add_argument("--window-tests", action="store_true", help="Exercise WebView2 with isolated fixtures")
    parser.add_argument("--origin", default="https://service.example.invalid", help="Pin a managed HTTPS origin")
    options = parser.parse_args()
    build(options.out.resolve(), options.cache.resolve(), options.window_tests, options.origin)
