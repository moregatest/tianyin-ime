#!/usr/bin/env bash
# 天音輸入法實機測試 ADB 守門腳本
# 從專案根目錄 .env.local 或環境變數讀取目標裝置白名單與黑名單，防止多機接 USB 時誤操作其他裝置。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -f "${REPO_ROOT}/.env.local" ]]; then
  # 僅載入白名單／黑名單變數，不覆蓋已顯式傳入的環境變數
  while IFS='=' read -r k v; do
    [[ -z "${k}" || "${k}" == \#* ]] && continue
    v="${v%\"}"
    v="${v#\"}"
    v="${v%\'}"
    v="${v#\'}"
    case "${k}" in
      TIANYIN_TARGET_SERIAL)   : "${TIANYIN_TARGET_SERIAL:=${v}}" ;;
      TIANYIN_TARGET_DEVICE)   : "${TIANYIN_TARGET_DEVICE:=${v}}" ;;
      TIANYIN_FORBIDDEN_SERIALS) : "${TIANYIN_FORBIDDEN_SERIALS:=${v}}" ;;
    esac
  done < "${REPO_ROOT}/.env.local"
fi

readonly TARGET_SERIAL="${TIANYIN_TARGET_SERIAL:-}"
readonly TARGET_DEVICE="${TIANYIN_TARGET_DEVICE:-}"
readonly FORBIDDEN_SERIALS="${TIANYIN_FORBIDDEN_SERIALS:-}"

if [[ -z "${TARGET_SERIAL}" ]]; then
  echo "錯誤：未設定 TIANYIN_TARGET_SERIAL。請複製 .env.local.example 為 .env.local 並填入實測機序號。" >&2
  exit 100
fi

is_forbidden_serial() {
  local candidate="$1"
  [[ -z "${FORBIDDEN_SERIALS}" ]] && return 1
  local IFS=','
  local item
  for item in ${FORBIDDEN_SERIALS}; do
    item="${item//[[:space:]]/}"
    [[ -n "${item}" && "${candidate}" == *"${item}"* ]] && return 0
  done
  return 1
}

# 1. 檢查環境變數 ANDROID_SERIAL
if [[ -n "${ANDROID_SERIAL:-}" ]]; then
  if is_forbidden_serial "${ANDROID_SERIAL}"; then
    echo "錯誤：偵測到黑名單禁止存取之裝置序號，已拒絕執行。" >&2
    exit 101
  fi
  if [[ "${ANDROID_SERIAL}" != "${TARGET_SERIAL}" ]]; then
    echo "錯誤：ANDROID_SERIAL 非白名單裝置，已拒絕執行。" >&2
    exit 102
  fi
fi

# 2. 檢查傳入參數是否夾帶禁止序號，或於 adb 全域選項區間指定非白名單 -s
expect_serial=0
in_subcommand=0
for arg in "$@"; do
  if is_forbidden_serial "${arg}"; then
    echo "錯誤：參數包含黑名單禁止存取之裝置序號，已拒絕執行。" >&2
    exit 103
  fi
  if [[ "${in_subcommand}" -eq 0 ]]; then
    if [[ "${expect_serial}" -eq 1 ]]; then
      if [[ "${arg}" != "${TARGET_SERIAL}" ]]; then
        echo "錯誤：不允許透過 -s 指定非白名單裝置。" >&2
        exit 104
      fi
      expect_serial=0
      continue
    fi
    if [[ "${arg}" == "-s" ]]; then
      expect_serial=1
      continue
    elif [[ "${arg}" == -s* ]]; then
      val="${arg#-s}"
      if [[ "${val}" != "${TARGET_SERIAL}" ]]; then
        echo "錯誤：不允許指定非白名單裝置。" >&2
        exit 104
      fi
      continue
    elif [[ "${arg}" != -* ]]; then
      in_subcommand=1
    fi
  fi
done

if [[ "${expect_serial}" -eq 1 ]]; then
  echo "錯誤：-s 缺少裝置序號參數。" >&2
  exit 105
fi

if [[ "$#" -eq 0 ]]; then
  echo "用法：$0 <adb 子指令與參數...>" >&2
  exit 2
fi

# 3. 若設定了 TIANYIN_TARGET_DEVICE，額外驗證目標裝置代號
verify_target_device() {
  [[ -z "${TARGET_DEVICE}" ]] && return 0
  local dev
  dev="$(ANDROID_SERIAL="${TARGET_SERIAL}" adb -s "${TARGET_SERIAL}" shell getprop ro.product.device 2>/dev/null | tr -d '\r\n')"
  if [[ "${dev}" != "${TARGET_DEVICE}" ]]; then
    echo "錯誤：目標裝置回報代號 '${dev}' 與預期 '${TARGET_DEVICE}' 不符，已中止。" >&2
    exit 106
  fi
}

verify_target_device

# 4. 僅移除 adb 全域選項區間可能重複傳入的 -s TARGET_SERIAL，保留子指令內的 -s（如 ime list -s）
filtered_args=()
skip_next=0
in_subcommand=0
for arg in "$@"; do
  if [[ "${in_subcommand}" -eq 0 ]]; then
    if [[ "${skip_next}" -eq 1 ]]; then
      skip_next=0
      continue
    fi
    if [[ "${arg}" == "-s" ]]; then
      skip_next=1
      continue
    elif [[ "${arg}" == "-s${TARGET_SERIAL}" ]]; then
      continue
    elif [[ "${arg}" != -* ]]; then
      in_subcommand=1
    fi
  fi
  filtered_args+=("${arg}")
done

exec env ANDROID_SERIAL="${TARGET_SERIAL}" adb -s "${TARGET_SERIAL}" "${filtered_args[@]}"
