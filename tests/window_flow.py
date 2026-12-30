"""The main window on a PC: starting, stopping, one way into each page, and figures from real folders. The installer too."""

import os
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox
from unittest.mock import Mock

import pytest

from pilot import delivery_run
from pilot.delivery_ops_view import changes
from pilot.desktop_locale import translate
from tests import delivery_wizard as desk
from tests.delivery_wizard import click, hear, profile, settle

# The same window and the same stand-ins as the older checks of the pages.
interpreter, ui = desk.interpreter, desk.ui


def deployed(ui, role="desk"):
    ui.api.profile.return_value = profile(role)
    click(ui, "start")


def shown(widget):
    """Every text on the page, however it is drawn."""
    texts = [getattr(widget, "shown", "")]
    if isinstance(widget, tk.Label):
        texts.append(widget["text"])
    if isinstance(widget, tk.Canvas):
        texts += [widget.itemcget(i, "text") for i in widget.find_all() if widget.type(i) == "text"]
    return "\n".join(t for t in [*texts, *map(shown, widget.winfo_children())] if t)


def test_workbench_opens_its_window_and_shows_the_setup_code_once(ui):
    deployed(ui)
    click(ui, "launch")
    assert ui.actions["stop_desk"]["state"] == "disabled" and not ui.api.show.called
    hear(ui, "desk", dict(ready=True, url="http://127.0.0.1:5000/", setup="CODE-1234"))
    ui.api.show.assert_called_once_with("http://127.0.0.1:5000/")
    assert "初始化码" in shown(ui.body)
    click(ui, "copy_code")
    assert ui.tk.clipboard_get() == "CODE-1234"
    ui.api.hide = Mock()
    click(ui, "stop_desk")
    ui.watch()
    settle(ui)
    assert not ui.programs and not ui.setup_code and "launch" in ui.actions
    ui.api.hide.assert_called_once_with()
    assert "初始化码" not in shown(ui.body)


def test_failed_start_says_why(ui):
    deployed(ui)
    click(ui, "launch")
    hear(ui, "desk", dict(error="本机工作台已打开，请勿同时操作同一个数据目录。"), dict(ended=1))
    assert "已打开" in ui.status["text"] and "launch" in ui.actions
    assert ui.nav["start"].mark == "FAIL"


def test_closing_stops_what_is_running(ui, monkeypatch):
    deployed(ui)
    click(ui, "launch")
    program = ui.programs["desk"]["program"]
    leave = Mock()
    monkeypatch.setattr(ui.tk, "destroy", leave)
    ui.close()
    assert not program.stopped and not leave.called
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    ui.close()
    assert program.stopped and leave.called
    ui._running(False)
    monkeypatch.undo()


def test_version_stays_while_the_workbench_runs(ui):
    deployed(ui)
    click(ui, "launch", "version", "rollback")
    ui.api.rollback.assert_not_called()
    assert "先停止" in ui.status["text"]


@pytest.mark.parametrize("role", ("desk", "hub", "node"))
def test_each_page_has_one_way_in(ui, role):
    deployed(ui, role)
    pages = list(ui.nav)
    assert ("backup" in pages) == (role != "node") and ("invite" in pages) == (role == "hub")
    for page in pages:
        click(ui, page)
        assert ui.section == page
        assert not set(ui.actions) & (set(pages) - {page}), page


def test_first_deployment_asks_for_names_and_keeps_what_was_typed(ui):
    click(ui, "check", "confirm")
    assert ui.vars["name_WH1"].get() == "" and "可以不填" in shown(ui.body)
    ui.vars["name_WH1"].set("  华东仓 ")
    ui.vars["name_ST-03"].set("台/1")
    click(ui, "deploy")
    ui.api.deploy.assert_not_called()
    assert "发货工位" in ui.status["text"] and ui.vars["name_ST-03"].get() == "台/1"
    click(ui, "back", "check", "confirm")
    assert ui.vars["name_WH1"].get() == "  华东仓 "
    ui.vars["name_ST-03"].set("1 号打包台")
    click(ui, "deploy")
    names = ui.api.deploy.call_args.kwargs["names"]
    assert names == {"WH1": "华东仓", "ST-03": "1 号打包台"}


def test_a_station_pc_leaves_the_names_to_the_central_pc(ui):
    click(ui, "role_node")
    ui.vars["bundle"].set("配对.json")
    click(ui, "check", "confirm")
    assert not [key for key in ui.vars if key.startswith("name_")] and "跟着中央机走" in shown(ui.body)
    click(ui, "deploy")
    assert "names" not in ui.api.deploy.call_args.kwargs


def test_names_from_an_earlier_workbench_are_not_asked_again(ui):
    ui.api.kept_names = Mock(return_value={"WH1": "旧仓"})
    click(ui, "check", "confirm")
    assert "name_WH1" not in ui.vars and "沿用以前填的" in shown(ui.body)
    click(ui, "deploy")
    assert "names" not in ui.api.deploy.call_args.kwargs


def test_the_program_shows_names_and_never_translates_them(ui, monkeypatch):
    # These words have an English version of their own. As names they stay the way they were typed.
    names = {"WH1": "工作台", "ST-04": "启动"}
    assert all(translate(name, "en") != name for name in names.values())
    monkeypatch.setattr("pilot.desktop_locale.save", lambda _: True)
    ui.api.naming = Mock(return_value=dict(names=names, station="ST-04"))
    deployed(ui, "node")
    assert ui.place["text"] == "本机 · 工作台" and "启动\n等你启动" in shown(ui.body)
    ui.choose("en")
    assert ui.place["text"] == "This PC · 工作台" and "启动\nWaiting for you" in shown(ui.body)
    ui.api.naming.return_value = dict(names=names, station="")
    ui.api.invite = Mock(return_value=1_800_000_000)
    deployed(ui, "hub")
    click(ui, "invite")
    assert "启动 ST-04" in shown(ui.body) and "RC-02" in shown(ui.body)
    ui.vars["station"].set("ST-04")
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **_: "pair.json")
    click(ui, "save_invite")
    ui.api.invite.assert_called_once_with("ST-04", "pair.json")
    assert ui.status["text"].startswith("The pairing file for 启动 ST-04 is ready")
    click(ui, "field")
    assert ui.vars["site"].get() == "工作台"


def test_space_adds_up_and_backups_show_their_age(ui, tmp_path):
    home = tmp_path / "ShipPilot"
    for name, size in (
        ("generations/a/pg/data", 300),
        ("generations/a/business/film", 5000),
        ("backups/b/1", 70),
    ):
        (home / name).parent.mkdir(parents=True)
        (home / name).write_bytes(b"0" * size)
    ui.api.profile.return_value = dict(profile("desk"), business=str(home))
    ui.api.version.return_value["root"] = str(tmp_path / "none")
    click(ui, "start", "space", "measure")
    sizes = ui.disk["sizes"]
    assert (sizes["database"], sizes["footage"], sizes["backup"]) == (300, 5000, 70)
    now = time.time()
    ui.api.glance = lambda _: (
        dict(
            failed=False,
            items=[
                dict(id=str(i), manual=i == 1, at=now - 300 - i * 600, bytes=2048, verified=True)
                for i in range(3)
            ],
        ),
        dict(free=5 * 1024**3),
    )
    click(ui, "backup", "refresh")
    assert "5 分钟前" in shown(ui.body) and "自动 2 份，手动 1 份" in shown(ui.body)
    assert ui.nav["backup"].mark == "PASS"


def until(program, name):
    """Wait for the next report that carries the name."""
    while True:
        report = program.events.get(timeout=20)
        if name in report:
            return report


@pytest.mark.parametrize("way", ("stop", "window lost"))
def test_program_reports_and_ends_with_the_window(way):
    code = (
        "import json,sys\nprint('not a report')\nprint(json.dumps(dict(ready=True)),flush=True)\n"
        "words=[line.strip() for line in sys.stdin]\nprint(json.dumps(dict(heard=words)),flush=True)"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=dict(os.environ)
    )
    program = delivery_run.Running("desk", process)
    assert until(program, "ready") == {"ready": True} and program.alive()
    if way == "stop":
        program.stop()
        assert until(program, "heard") == {"heard": ["stop"]}
    else:
        process.stdin.close()
        assert until(program, "heard") == {"heard": []}
    assert until(program, "ended") == {"ended": 0} and not program.alive()


@pytest.mark.parametrize(
    "url", ("https://example.com/", "http://127.0.0.1.example.com/", "file:///etc/passwd")
)
def test_only_the_local_workbench_gets_a_window(monkeypatch, tmp_path, url):
    monkeypatch.setattr(delivery_run.webbrowser, "open", Mock())
    with pytest.raises(ValueError):
        delivery_run.Page().show(url, tmp_path)
    delivery_run.webbrowser.open.assert_not_called()


def test_window_keeps_its_own_sign_in(monkeypatch, tmp_path):
    started, page = Mock(), delivery_run.Page()
    monkeypatch.setattr(delivery_run, "browser", lambda: tmp_path / "msedge.exe")
    monkeypatch.setattr(delivery_run.subprocess, "Popen", started)
    assert page.show("http://127.0.0.1:5000/", tmp_path / "Window") == "window"
    line = started.call_args.args[0]
    assert "--app=http://127.0.0.1:5000/" in line and "--user-data-dir=" + str(tmp_path / "Window") in line
    monkeypatch.setattr(delivery_run, "browser", lambda: None)
    monkeypatch.setattr(delivery_run.webbrowser, "open", Mock(return_value=True))
    assert delivery_run.Page().show("http://127.0.0.1:5000/", tmp_path) == "browser"


def test_one_window_is_reused_and_closed(monkeypatch, tmp_path):
    user32, opened, found = Mock(IsIconic=Mock(return_value=True)), [], [7]

    def start(*_, **__):
        opened.append(Mock(poll=Mock(return_value=None), pid=len(opened) + 1))
        return opened[-1]

    monkeypatch.setattr(delivery_run, "browser", lambda: tmp_path / "msedge.exe")
    monkeypatch.setattr(delivery_run.subprocess, "Popen", start)
    page = delivery_run.Page()
    monkeypatch.setattr(page, "_windows", lambda: (user32, list(found)))
    for _ in range(2):
        assert page.show("http://127.0.0.1:5000/", tmp_path) == "window"
    assert len(opened) == 1
    user32.ShowWindow.assert_called_once_with(7, 9)
    user32.SetForegroundWindow.assert_called_once_with(7)
    page.close()
    assert user32.PostMessageW.call_args.args[0] == 7

    # The browser stays in the background without a window. It takes the next one over from a second start.
    found.clear()
    page.show("http://127.0.0.1:5000/", tmp_path)
    opened[1].poll.return_value, found[:] = 0, [8]
    page.show("http://127.0.0.1:5000/", tmp_path)
    assert len(opened) == 2 and page.started == opened[:1]
    page.close()
    assert user32.PostMessageW.call_args.args[0] == 8

    # After a restart the workbench has a new address. An old window that is still open does not hide it.
    page.show("http://127.0.0.1:6000/", tmp_path)
    assert len(opened) == 3


@pytest.mark.skipif(sys.platform != "win32", reason="needs the compiler that comes with Windows")
def test_installer_compiles_opens_and_closes(tmp_path):
    """Nothing else builds the installer before a release. Its parts are stand-ins, so it cannot install anything."""
    import ctypes

    from tools.delivery_build import compiler

    parts = ["trust", "runner", "runnerSig", "listing", "signature", "payload"]
    for name in parts:
        (tmp_path / name).write_bytes(b"stand-in")
    compiler(tmp_path / "Runner.exe", "Package.cs", parts[:1])
    compiler(tmp_path / "Setup.exe", "Package.cs", parts, True)
    for name in ("Runner.exe", "Setup.exe"):
        refused = subprocess.run([str(tmp_path / name), "--unknown"], stderr=subprocess.DEVNULL, timeout=60)
        assert refused.returncode == 2

    expected, titles = {"ShipPilot setup", "发货留证 安装程序"}, set()
    page, limit = delivery_run.Page(), time.monotonic() + 60
    setup = subprocess.Popen([str(tmp_path / "Setup.exe")])
    try:
        page.started = [setup]
        while not titles & expected and time.monotonic() < limit:
            time.sleep(0.2)
            user32, windows = page._open()
            for window in windows:
                text = ctypes.create_unicode_buffer(80)
                user32.GetWindowTextW(window, text, 80)
                titles.add(text.value)
        assert titles & expected
        page.close()
        setup.wait(30)
    finally:
        setup.kill()
        setup.wait(30)


@pytest.mark.parametrize("language", ("en", "zh-CN"))
def test_release_notes_are_readable_in_the_window(language):
    notes = changes(language)
    assert 1 <= len(notes) <= 5
    assert not any(mark in text for pair in notes for text in pair for mark in ("**", "](", "`"))
