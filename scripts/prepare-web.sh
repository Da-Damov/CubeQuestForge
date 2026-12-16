#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
src="reference/questforge-desktop.html"
[ "${QF_TARGET:-}" = "android" ] && src="reference/questforge-mobile.html"
sed 's#</body>#<script src="./bridge.js"></script></body>#' "$src" > dist/index.html
cp web/bridge.js dist/bridge.js