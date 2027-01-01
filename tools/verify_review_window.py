"""Exercise confirmed composition and persistence on the built UI inside a disposable WebView2 profile."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import psycopg

from lab.server import serve
from pilot.persist_service import Repository, locked
from pilot.trade_write import generate
from tools.build_online import CORE, FORMS, LOADER, ROOT, sdk
from tools.trade_walk import team
from tools.baseline_report import require


def main():
    with TemporaryDirectory(prefix="review-window-") as temporary:
        folder = Path(temporary)
        with ZipFile(sdk(ROOT / ".local/wv2")) as bundle:
            for name in ("lib/net462/" + CORE, "lib/net462/" + FORMS, "runtimes/win-x64/native/" + LOADER):
                (folder / Path(name).name).write_bytes(bundle.read(name))
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        app = folder / "ReviewWindow.exe"
        subprocess.run([str(compiler), "/nologo", "/warnaserror+", "/platform:x64", "/codepage:65001",
                        "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", "/r:System.Web.Extensions.dll",
                        "/r:" + CORE, "/r:" + FORMS, "/out:" + app.name, str(ROOT / "tests/s1_webview.cs")],
                       cwd=folder, timeout=90, check=True)
        data = folder / "fixture"
        data.mkdir()
        with locked(data), Repository(data).live() as env, serve(env.app) as url:
            login = team(env)["service"]
            with env.freeze, psycopg.connect(env.owner) as c:
                generate(c, 773, "2026-06-01", 1000)
                env.repo.change()
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
            subprocess.run([app], startupinfo=startup, cwd=folder, check=True, timeout=140,
                           env=dict(os.environ, FIXTURE_PASS=login["password"], TRADE_URL=url))
            with psycopg.connect(env.owner) as c:
                actual = c.execute("select body->>'note' from ship_dossier.dossier_event where action='submit'").fetchall()
                require(actual == [("Review 你好日本한글 café",)], "Expected one event with exact confirmed text")
            print("PASS WebView2 composition, duplicate click, reopen and ledger verification")


if __name__ == "__main__":
    main()
