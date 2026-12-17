#!/usr/bin/env bash
set -euo pipefail
: "${KS:?укажи путь к keystore: KS=путь/qf.keystore ./scripts/sign-android.sh <apk>}"
: "${KS_ALIAS:=questforge}"
: "${KS_PASS:?укажи пароль: KS_PASS=пароль ./scripts/sign-android.sh <apk>}"
APK="${1:?передай путь к APK}"

BT="$(ls -d "${ANDROID_HOME:-$HOME/Android/Sdk}"/build-tools/* 2>/dev/null | sort -V | tail -1)"
[[ -n "$BT" ]] || { echo "build-tools не найдены"; exit 1; }

ALIGNED="${APK%.apk}-aligned.apk"
SIGNED="${APK%.apk}-signed.apk"

"$BT/zipalign" -f 4 "$APK" "$ALIGNED"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias "$KS_ALIAS" \
  --ks-pass "pass:$KS_PASS" --out "$SIGNED" "$ALIGNED"
rm "$ALIGNED"
echo "Подписано: $SIGNED"