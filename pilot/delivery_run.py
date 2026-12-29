"""Programs that the main window starts. They answer to that window and stop together with it."""

import json
import subprocess
import webbrowser
from contextlib import suppress
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

APP_PATHS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"


class Running:
    """Reads what the program reports. Closing its input asks it to finish work and exit."""

    def __init__(self, role, process):
        self.role, self.process = role, process
        self.events: Queue = Queue()
        Thread(target=self._read, daemon=True).start()

    def _read(self):
        with self.process.stdout as output:
            for raw in output:
                with suppress(ValueError):
                    report = json.loads(raw.decode("utf8", "replace"))
                    if isinstance(report, dict):
                        self.events.put(report)
        self.events.put(dict(ended=self.process.wait()))

    def news(self):
        found = []
        with suppress(Empty):
            while True:
                found.append(self.events.get_nowait())
        return found

    def alive(self):
        return self.process.poll() is None

    def stop(self):
        with suppress(OSError, ValueError):
            self.process.stdin.write(b"stop\n")
            self.process.stdin.flush()
        with suppress(OSError, ValueError):
            self.process.stdin.close()


def browser():
    """Edge comes with Windows and Chrome opens the same kind of window. Neither has to be there."""
    try:
        import winreg
    except ImportError:
        return None
    for name in ("msedge.exe", "chrome.exe"):
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            with suppress(OSError):
                found = Path(winreg.QueryValue(hive, APP_PATHS + "\\" + name).strip('"'))
                if found.is_file():
                    return found
    return None


class Page:
    """The workbench in a window of its own, or in the default browser when that is not possible."""

    def __init__(self):
        self.url, self.started = "", []

    def _windows(self):
        """The visible windows of the browsers that this page started."""
        import ctypes
        from ctypes import wintypes

        user32, found = ctypes.windll.user32, []
        owners = {process.pid for process in self.started}

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def each(window, _):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(window, ctypes.byref(owner))
            if owner.value in owners and user32.IsWindowVisible(window):
                found.append(window)
            return True

        user32.EnumWindows(each, 0)
        return user32, found

    def _open(self):
        """What is still open. A browser that stays in the background takes over the next window too."""
        self.started = [process for process in self.started if process.poll() is None]
        if self.started:
            with suppress(AttributeError, OSError):
                return self._windows()
        return None, []

    def show(self, url, home):
        if not url.startswith("http://127.0.0.1:"):
            raise ValueError("只打开本机工作台。")
        user32, found = self._open()
        if found and url == self.url:
            # Bring the open window forward instead of opening a second one.
            for window in found:
                if user32.IsIconic(window):
                    user32.ShowWindow(window, 9)
                user32.SetForegroundWindow(window)
            return "window"
        program = browser()
        if program:
            with suppress(OSError):
                # A separate folder keeps sign-ins apart from the person's own browsing.
                process = subprocess.Popen(
                    [
                        str(program),
                        "--app=" + url,
                        "--user-data-dir=" + str(home),
                        "--window-size=1440,920",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "--disable-sync",
                    ],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.url = url
                self.started.append(process)
                return "window"
        if not webbrowser.open(url):
            raise OSError("no browser")
        return "browser"

    def close(self):
        """Close the window like a person would, so that the browser has nothing to restore next time."""
        user32, found = self._open()
        for window in found:
            user32.PostMessageW(window, 0x0010, 0, 0)
