#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="artifacts"; mkdir -p "$OUT"

echo "── Linux (deb, rpm, appimage если доступно) ──"
cargo tauri build --bundles deb,rpm,appimage 2>/dev/null \
  || cargo tauri build --bundles deb,rpm
cp -v src-tauri/target/release/bundle/deb/*.deb    "$OUT/" 2>/dev/null || true
cp -v src-tauri/target/release/bundle/rpm/*.rpm    "$OUT/" 2>/dev/null || true
cp -v src-tauri/target/release/bundle/appimage/*.AppImage "$OUT/" 2>/dev/null || true

echo "── Windows x64 (NSIS) ──"
if command -v cargo-xwin >/dev/null && command -v nsis >/dev/null; then
  cargo tauri build --runner cargo-xwin --target x86_64-pc-windows-msvc --bundles nsis
  cp -v src-tauri/target/x86_64-pc-windows-msvc/release/bundle/nsis/*.exe "$OUT/"
else
  echo "пропуск: нужны cargo-xwin и nsis (или собирай на Windows)"
fi

echo "── Android Universal APK ──"
QF_TARGET=android cargo tauri android build --apk
cp -v src-tauri/gen/android/app/build/outputs/apk/universal/release/*.apk "$OUT/"

echo "Готово: $OUT/"
ls -lh "$OUT"
echo ""
echo "APK не подписаны. Подпиши: ./scripts/sign-android.sh <apk>"