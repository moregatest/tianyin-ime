#!/usr/bin/env bash
# 將 rime_config/ 內之 RIME YAML 與詞典檔案推送至實測機的 Fcitx5 RIME 資料目錄。
# 預設推送至天音除錯版（org.fcitx.fcitx5.android.debug）；
# 可加參數 --official（僅推官方版）或 --all（同時推送除錯版與官方版）。
# 一律透過 scripts/adb-pixel6.sh 執行，確保僅操作 .env.local 指定的白名單裝置。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ADB_GUARD="${SCRIPT_DIR}/adb-pixel6.sh"
LOCAL_RIME_DIR="${REPO_ROOT}/rime_config"

DEBUG_RIME_DIR="/sdcard/Android/data/org.fcitx.fcitx5.android.debug/files/data/rime"
OFFICIAL_RIME_DIR="/sdcard/Android/data/org.fcitx.fcitx5.android/files/data/rime"

MODE="debug"
if [[ "${1:-}" == "--official" ]]; then
  MODE="official"
elif [[ "${1:-}" == "--all" ]]; then
  MODE="all"
elif [[ "${1:-}" == "--debug" || -z "${1:-}" ]]; then
  MODE="debug"
else
  echo "用法：$0 [--debug | --official | --all]" >&2
  exit 2
fi

if [[ ! -x "${ADB_GUARD}" ]]; then
  echo "錯誤：找不到可執行守門腳本 ${ADB_GUARD}" >&2
  exit 1
fi

if [[ ! -d "${LOCAL_RIME_DIR}" ]]; then
  echo "錯誤：找不到本機 RIME 設定目錄 ${LOCAL_RIME_DIR}" >&2
  exit 1
fi

shopt -s nullglob
yaml_files=("${LOCAL_RIME_DIR}"/*.yaml)
if [[ "${#yaml_files[@]}" -eq 0 ]]; then
  echo "錯誤：${LOCAL_RIME_DIR} 中沒有任何 .yaml 檔案可推送。" >&2
  exit 1
fi

push_to_target() {
  local label="$1"
  local remote_dir="$2"
  local files_parent
  files_parent="$(dirname "$(dirname "${remote_dir}")")"

  if ! "${ADB_GUARD}" shell test -d "${files_parent}"; then
    echo "警告：${label} 的外部資料目錄 ${files_parent} 尚未由應用程式建立，請先開啟該 App 一次，略過推送以免造成權限錯誤。" >&2
    return 1
  fi

  "${ADB_GUARD}" shell mkdir -p "${remote_dir}"
  echo "準備推送 ${#yaml_files[@]} 個 RIME 檔案至 Pixel 6 Pro（${label}）：${remote_dir}"
  for f in "${yaml_files[@]}"; do
    local base
    base="$(basename "${f}")"
    echo "  推送：${base}"
    "${ADB_GUARD}" push "${f}" "${remote_dir}/${base}" >/dev/null
  done
  echo "驗證遠端檔案落地（${label}）："
  "${ADB_GUARD}" shell ls -la "${remote_dir}"
}

case "${MODE}" in
  debug)
    push_to_target "天音除錯版" "${DEBUG_RIME_DIR}"
    ;;
  official)
    push_to_target "官方正式版" "${OFFICIAL_RIME_DIR}"
    ;;
  all)
    push_to_target "天音除錯版" "${DEBUG_RIME_DIR}"
    push_to_target "官方正式版" "${OFFICIAL_RIME_DIR}"
    ;;
esac

echo "推送完成。"
