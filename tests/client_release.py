"""A partial, incorrectly signed or mislabeled mobile set must never be staged."""

import plistlib
import shutil
from zipfile import ZipFile, ZipInfo

import pytest

from core.origin import site_host
from tools.client_versions import ROOT, check, release
from tools.package_clients import APP, INFO, MARKER, pin_ipa


@pytest.mark.parametrize("origin", ["", "http://app.example.org", "https://x.example.org:88",
                                    "https://app.example.org/", "https://user@app.example.org",
                                    "https://app.example.org?x", "https://app.example.org#host",
                                    "https://example.org\\x", "https://foo..org", "https://app.exam-ple"])
def test_invalid_origins(origin):
    with pytest.raises(ValueError):
        site_host(origin)


@pytest.mark.parametrize("path", ["android/app/build.gradle.kts", "ios/InspectionDemo.xcodeproj/project.pbxproj",
                                  "deploy/online/Launch.cs", "deploy/online/Window.cs"])
def test_version_drift(tmp_path, path):
    version = check()
    for filename in ("CLIENT_VERSION", "android/app/build.gradle.kts", "ios/InspectionDemo.xcodeproj/project.pbxproj",
                     "deploy/online/Launch.cs", "deploy/online/Window.cs"):
        dest = tmp_path / filename
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / filename, dest)
    file = tmp_path / path
    file.write_text(file.read_text(encoding="utf8").replace(version, "0.0.0", 1), encoding="utf8")
    with pytest.raises(ValueError, match="Version mismatch"):
        check(tmp_path)


def make_template(path, extra="", **overrides):
    version, code = release()
    info = dict(CFBundleIdentifier="work.shippilot.mobile", CFBundleDisplayName="ShipPilot",
                CFBundleShortVersionString=version, CFBundleVersion=code, CFBundleExecutable="InspectionDemo",
                CFBundleSupportedPlatforms=["iPhoneOS"], ShipPilotOrigin=MARKER)
    info.update(overrides)
    with ZipFile(path, "w") as ipa:
        ipa.writestr(INFO, plistlib.dumps(info))
        exe = ZipInfo(APP + "InspectionDemo")
        exe.external_attr = 0o100755 << 16
        ipa.writestr(exe, b"test fixture")
        if extra:
            ipa.writestr(extra, b"fixture")


@pytest.mark.parametrize("overrides", [
    {"extra": APP + "_CodeSignature/CodeResources"}, {"extra": APP + "embedded.mobileprovision"},
    {"extra": APP + "../second.app/Info.plist"}, {"extra": "Payload/another.app/file"},
    {"CFBundleIdentifier": "other"}, {"CFBundleVersion": "1"}, {"CFBundleSupportedPlatforms": ["iPhoneSimulator"]},
    {"ShipPilotOrigin": "https://already.example.org"}, {"NSAppTransportSecurity": {"NSAllowsArbitraryLoads": True}},
])
def test_refuse_non_template(tmp_path, overrides):
    template, out = tmp_path / "template.ipa", tmp_path / "app.ipa"
    make_template(template, **overrides)
    with pytest.raises(ValueError):
        pin_ipa(template, out, "https://app.example.org")
    assert not out.exists()


def test_device_template_only_changes_origin(tmp_path):
    template, out = tmp_path / "template.ipa", tmp_path / "app.ipa"
    make_template(template)
    pin_ipa(template, out, "https://app.example.org")
    with ZipFile(out) as ipa:
        assert ipa.getinfo(APP + "InspectionDemo").external_attr >> 16 == 0o100755
        assert ipa.read(APP + "InspectionDemo") == b"test fixture"
        assert plistlib.loads(ipa.read(INFO))["ShipPilotOrigin"] == "https://app.example.org"
    with ZipFile(template) as original:
        assert plistlib.loads(original.read(INFO))["ShipPilotOrigin"] == MARKER
