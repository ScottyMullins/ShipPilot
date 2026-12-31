"""Check the three client manifests against one public version before packaging."""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def release(root=ROOT):
    value = (root / "CLIENT_VERSION").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,3}\.(?:0|[1-9][0-9]?)\.(?:0|[1-9][0-9]?)", value):
        raise ValueError("Expected major.minor.patch, with two digits available for minor and patch")
    major, minor, patch = map(int, value.split("."))
    code = major * 10000 + minor * 100 + patch
    return value, str(code)


def check(root=ROOT):
    value, code = release(root)

    def expect(path, pattern, wanted, count=1):
        actual = re.findall(pattern, (root / path).read_text(encoding="utf8"), re.M)
        if actual != [wanted] * count:
            raise ValueError(f"Version mismatch in {path}: expected {wanted}, found {actual}")

    android = "android/app/build.gradle.kts"
    expect(android, r'^\s*versionName = "([^"]+)"', value)
    expect(android, r"^\s*versionCode = (\d+)", code)
    ios = "ios/InspectionDemo.xcodeproj/project.pbxproj"
    expect(ios, r"MARKETING_VERSION = ([^;]+);", value, 6)
    expect(ios, r"CURRENT_PROJECT_VERSION = ([^;]+);", code, 6)
    for name in ("Launch", "Window"):
        path = f"deploy/online/{name}.cs"
        expect(path, r'AssemblyVersion\("([^"]+)"\)', value + ".0")
        expect(path, r'AssemblyInformationalVersion\("([^"]+)"\)', value)
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag")
    args = parser.parse_args()
    version = check()
    if args.tag and args.tag != "v" + version:
        parser.error("The release tag must match CLIENT_VERSION")
    print(version)
