#!/usr/bin/env bash
# Usage: bash scripts/check-apk.sh app/build/outputs/apk/debug/app-debug.apk
set -euo pipefail
apk=${1:?Pass the signed APK to inspect}
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
: "${sdk:?Set ANDROID_HOME to the Android SDK directory}"
java=java
if [[ -n "${JAVA_HOME:-}" ]]; then java="$JAVA_HOME/bin/java"; fi

# Select an installed stable Android SDK build-tools release.
tools=$(printf '%s\n' "$sdk"/build-tools/*/ | grep -E '/[0-9]+\.[0-9]+\.[0-9]+/$' | sort -V | tail -n 1)
fail() { echo "FAIL: $*" >&2; exit 1; }
"$java" -jar "$tools/lib/apksigner.jar" verify --verbose --print-certs "$apk"
badging=$("$tools/aapt2" dump badging "$apk" | tr -d '\r')
permissions=$("$tools/aapt2" dump permissions "$apk" | tr -d '\r')
manifest=$("$tools/aapt2" dump xmltree --file AndroidManifest.xml "$apk" | tr -d '\r')
entries=$(unzip -Z1 "$apk")

grep -E '^(package:|sdkVersion:|targetSdkVersion:|launchable-activity:)' <<<"$badging"
echo "$permissions"
grep -q "^package: name='work.shippilot.mobile' " <<<"$badging" || fail 'Unexpected application ID'
grep -q "^uses-permission: name='android.permission.INTERNET'" <<<"$permissions" || fail 'Missing INTERNET permission'
grep -q "^uses-permission: name='android.permission.ACCESS_NETWORK_STATE'" <<<"$permissions" || fail 'Missing network state permission'
if grep '^uses-permission.*android\.permission\.' <<<"$permissions" | grep -Ev "name='android.permission.(INTERNET|ACCESS_NETWORK_STATE)'"; then
  fail 'Unexpected Android permission'
fi
grep -Eq ':usesCleartextTraffic\([^)]*\)=false' <<<"$manifest" || fail 'Cleartext traffic is not explicitly disabled'
grep -Eq ':allowBackup\([^)]*\)=false' <<<"$manifest" || fail 'Backup is not explicitly disabled'
if grep -Ei '(^assets/fixtures\.json$|\.(keystore|jks|p12|pem|key)$)' <<<"$entries"; then
  fail 'Offline fixture or key file in the application package'
fi
echo 'APK checks passed'
