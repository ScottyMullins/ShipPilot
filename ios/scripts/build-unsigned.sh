#!/usr/bin/env bash
set -euo pipefail
out=$(mkdir -p "$1" && cd "$1" && pwd)
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
test ! -e "$out/InspectionDemo-unsigned.ipa"
xcodebuild build -quiet -project InspectionDemo.xcodeproj -scheme InspectionDemo -configuration Release \
  -destination 'generic/platform=iOS' -derivedDataPath "$work/device" CODE_SIGNING_ALLOWED=NO
mkdir "$work/Payload"
cp -R "$work/device/Build/Products/Release-iphoneos/InspectionDemo.app" "$work/Payload/"
(cd "$work" && zip -qry "$out/InspectionDemo-unsigned.ipa" Payload)
