"""English defaults and live switching without writing the user's settings."""
import tkinter as tk
from types import SimpleNamespace

import pytest

from pilot import delivery_ops, desktop_locale
from pilot.delivery_wizard import Wizard


@pytest.fixture(scope="module")
def interpreter():
    app = tk.Tk()
    app.withdraw()
    yield app
    app.destroy()


@pytest.mark.parametrize("locale", ["en", "zh-CN"])
def test_wizard_switch(monkeypatch, locale, interpreter):
    saved = []
    monkeypatch.setattr(desktop_locale, "language", lambda: locale)
    monkeypatch.setattr(desktop_locale, "save", lambda value: saved.append(value) or True)
    root = tk.Toplevel(interpreter)
    root.withdraw()
    try:
        api = SimpleNamespace(version=lambda: {"current": "1.9.0"}, profile=lambda: None)
        wizard = Wizard(root, api, delivery_ops)
        assert wizard.title["text"] == ("Setup" if locale == "en" else "首次部署")
        wizard.actions["role_node"].invoke()
        wizard.vars["bundle"].set(r"D:\退货\发货留证.json")
        for lang, remote in (("en", "Open cloud workspace"), ("zh-CN", "打开云端工作台"), ("en", "Open cloud workspace")):
            wizard.languages[lang].invoke()
            root.update_idletasks()
            assert wizard.vars["bundle"].get() == r"D:\退货\发货留证.json"
            assert wizard.actions["remote"]["text"] == remote
            assert wizard.role == "node"
        assert saved == ["en", "zh-CN", "en"]
    finally:
        root.destroy()


def test_unknown_language_is_rejected():
    with pytest.raises(ValueError):
        desktop_locale.save("fr")


def test_language_fallback(monkeypatch):
    import sys
    class Blocked:
        HKEY_CURRENT_USER = None
        def OpenKey(self, *_):
            raise PermissionError()
        CreateKey = OpenKey
    monkeypatch.setitem(sys.modules, "winreg", Blocked())
    assert desktop_locale.language() == "en"
    assert not desktop_locale.save("zh-CN")
