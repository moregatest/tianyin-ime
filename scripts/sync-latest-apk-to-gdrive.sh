#!/usr/bin/env bash
# 將最新編譯之天音 arm64-v8a Debug APK 同步覆蓋至 Google Drive 固定「00-最新版」目錄：
# 自動清除目錄內舊版 01-天音輸入法-主程式-*.apk，永遠只保留唯一一支最新帶雜湊檔名之主程式 APK 與 00-版本說明.txt。
# 目標目錄由專案根目錄 .env.local 的 TIANYIN_GDRIVE_LATEST_DIR 指定（不硬寫個人雲端路徑）。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -f "${REPO_ROOT}/.env.local" ]]; then
  while IFS='=' read -r k v; do
    [[ -z "${k}" || "${k}" == \#* ]] && continue
    v="${v%\"}"
    v="${v#\"}"
    v="${v%\'}"
    v="${v#\'}"
    if [[ "${k}" == "TIANYIN_GDRIVE_LATEST_DIR" ]]; then
      : "${TIANYIN_GDRIVE_LATEST_DIR:=${v}}"
    fi
  done < "${REPO_ROOT}/.env.local"
fi

TARGET_DIR="${TIANYIN_GDRIVE_LATEST_DIR:-}"
if [[ -z "${TARGET_DIR}" ]]; then
  echo "錯誤：未設定 TIANYIN_GDRIVE_LATEST_DIR，請於 .env.local 中設定 Google Drive 最新版目錄路徑。" >&2
  exit 1
fi

APK_DIR="${REPO_ROOT}/fcitx5-android/app/build/outputs/apk/debug"
LATEST_APK="$(ls -t "${APK_DIR}"/org.fcitx.fcitx5.android-*-arm64-v8a-debug.apk 2>/dev/null | head -n 1 || true)"
if [[ -z "${LATEST_APK}" || ! -f "${LATEST_APK}" ]]; then
  echo "錯誤：在 ${APK_DIR} 找不到已編譯的 arm64-v8a Debug APK。" >&2
  exit 1
fi

GIT_HASH="$(git -C "${REPO_ROOT}/fcitx5-android" rev-parse --short=8 HEAD)"
GIT_SUBJECT="$(git -C "${REPO_ROOT}/fcitx5-android" log -1 --pretty=%s)"
APK_REMOTE_NAME="01-天音輸入法-主程式-arm64-v8a-${GIT_HASH}-debug.apk"
NOW_STR="$(date '+%Y-%m-%d %H:%M (%z)')"

rclone mkdir "${TARGET_DIR}" --timeout 20s

# 刪除 00-最新版 目錄中舊版主程式 APK（不動官方 RIME 外掛）
rclone delete "${TARGET_DIR}" --include "01-天音輸入法-主程式-*.apk" --timeout 20s -v

# 分塊上傳最新主程式 APK
rclone copyto "${LATEST_APK}" "${TARGET_DIR}/${APK_REMOTE_NAME}" \
  --drive-chunk-size 32M --timeout 25s --contimeout 10s --retries 3 -v

# 更新 00-版本說明.txt
TMP_NOTE="$(mktemp)"
trap 'rm -f "${TMP_NOTE}"' EXIT
cat <<EOF > "${TMP_NOTE}"
天音輸入法（Tianyin IME）最新版資訊
========================================
更新時間：${NOW_STR}
主程式提交：${GIT_HASH}
更新摘要：${GIT_SUBJECT}
主程式檔名：${APK_REMOTE_NAME}
搭配外掛：02-官方RIME外掛-arm64-v8a-0.1.3-release.apk（已裝過外掛者無需重裝，僅覆蓋安裝主程式即可）
EOF
rclone copyto "${TMP_NOTE}" "${TARGET_DIR}/00-版本說明.txt" --timeout 20s -v

echo "=== 最新版目錄清單 ==="
rclone lsjson "${TARGET_DIR}" --timeout 20s
