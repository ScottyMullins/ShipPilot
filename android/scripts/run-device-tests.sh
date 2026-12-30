#!/usr/bin/env bash
# Usage: bash scripts/run-device-tests.sh [-PapiOrigin=https://localhost]
# Run on a connected test device with test data. Gradle manages the test installation.
set -euo pipefail
cd "$(dirname "$0")/.."
exec sh ./gradlew :app:connectedDebugAndroidTest "$@"
