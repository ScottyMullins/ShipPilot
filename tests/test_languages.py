"""English defaults and live switching without writing the user's settings."""
import ast
import re
import tkinter as tk
from pathlib import Path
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


def spoken(node, found):
    """Collect Chinese texts. A joined text becomes one sentence with a mark for each value in it."""
    if isinstance(node, ast.JoinedStr) or (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)):
        parts = node.values if isinstance(node, ast.JoinedStr) else [node.left, node.right]
        inner, text = [], ""
        for part in parts:
            text += part.value if isinstance(part, ast.Constant) and isinstance(part.value, str) else "\0"
            if not isinstance(part, ast.Constant):
                inner.append(part)
        found.append(text)
        for part in inner:
            spoken(part, found)
        return
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        found.append(node.value)
    for child in ast.iter_child_nodes(node):
        spoken(child, found)


def test_pages_speak_english():
    """Whole sentences on the pages need their own English. Word by word translation reads badly."""
    han, folder = re.compile(r"[\u3400-\u9fff]"), Path(desktop_locale.__file__).parent
    missing = []
    for name in ("delivery_wizard", "delivery_wizard_field", "delivery_wizard_ui", "delivery_wizard_paint"):
        tree, found = ast.parse((folder / (name + ".py")).read_text(encoding="utf8")), []
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node):
                node.body = node.body[1:]
        spoken(tree, found)
        for text in found:
            if len(han.findall(text)) >= 4 and "\0" not in text:
                english = desktop_locale.translate(text, "en")
                if han.search(english) or text.strip() not in desktop_locale.ENGLISH:
                    missing.append(text)
    assert missing == []


@pytest.mark.parametrize("text, english", [
    ("体检完成。异常 1 项，提醒 2 项。", "Check-up finished. Faults: 1. Warnings: 2."),
    ("最近一次 5 分钟前", "Last one 5 min ago"),
    ("工作台正在启动", "The workbench is starting"),
])
def test_sentences_around_values(text, english):
    assert desktop_locale.translate(text, "en") == english
