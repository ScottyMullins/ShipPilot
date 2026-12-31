#!/usr/bin/env bash
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
unzip -qq "$1" -d "$work"
app="$work/Payload/InspectionDemo.app"
version=$(python3 "$(dirname "$0")/../../tools/client_versions.py")
field() { /usr/libexec/PlistBuddy -c "Print :$1" "$app/Info.plist"; }
test "$(field CFBundleShortVersionString)" = "$version"
test "$(field CFBundleIdentifier)" = work.shippilot.mobile
test "$(field CFBundleDisplayName)" = ShipPilot
test "$(field CFBundleSupportedPlatforms:0)" = iPhoneOS
test "$(field ShipPilotOrigin)" = "https://service.example.invalid"
test ! -e "$app/_CodeSignature"
test ! -e "$app/embedded.mobileprovision"
if codesign -dv "$app" 2>/dev/null; then echo 'Unexpected signature'; exit 1; fi
lipo -verify_arch arm64 "$app/InspectionDemo"
plutil -lint "$app/PrivacyInfo.xcprivacy"
for lang in en zh-Hans; do test -f "$app/$lang.lproj/Localizable.strings"; done
echo "Verified unsigned iOS device template $version"
