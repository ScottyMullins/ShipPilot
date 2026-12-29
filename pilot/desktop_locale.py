"""Per-user display preference shared with the Windows installer."""

import json
import re
from pathlib import Path

PREFERENCE = r"Software\ShipPilot"
ENGLISH = json.loads(Path(__file__).with_name("desktop_en.json").read_text(encoding="utf-8"))
HAN = re.compile(r"[\u3400-\u9fff]+")


def language():
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PREFERENCE) as key:
            value, kind = winreg.QueryValueEx(key, "Language")
            if kind == winreg.REG_SZ and value == "zh-CN":
                return "zh-CN"
    except (ImportError, OSError):
        pass
    return "en"


def save(value):
    if value not in ("en", "zh-CN"):
        raise ValueError("Unsupported language")
    try:
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PREFERENCE) as key:
            winreg.SetValueEx(key, "Language", 0, winreg.REG_SZ, value)
    except (ImportError, OSError):
        return False
    return True


def translate(value, locale):
    if locale != "en" or not isinstance(value, str) or not HAN.search(value):
        return value
    if value.strip() in ENGLISH:
        return value.replace(value.strip(), ENGLISH[value.strip()])
    # Interpolated values (paths, hashes, notes and identifiers) are never
    # written back to widgets that collect input or to the deployment API.
    def segment(part):
        return ENGLISH.get(part, part)

    return "".join(segment(part) if HAN.fullmatch(part) else part
                   for part in re.split(r"([\u3400-\u9fff]+)", value))
