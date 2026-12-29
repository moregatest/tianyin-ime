# 天音輸入法（`tianyin-ime`）開發指引

本專案採用「**Fork `fcitx5-android` 主程式（改 UI 與內嵌語音）＋掛載官方 RIME 外掛（靠設定檔與詞庫解決台灣雙讀音與四字成語聲母簡拼）**」架構，以 Kotlin 前端層與 RIME YAML／詞庫層為主體，零改動複雜 C++ 輸入法核心。

## 實機測試安全規範

1. **強制裝置白名單**：多台 Android 裝置同時連接 USB 時，所有 `adb` 操作一律經由 `scripts/adb-pixel6.sh` 執行。
2. **本機環境設定**：請複製 `.env.local.example` 為 `.env.local`（已被 `.gitignore` 忽略），填入 `TIANYIN_TARGET_SERIAL`（唯一允許的實測機序號）、可選的 `TIANYIN_TARGET_DEVICE` 與 `TIANYIN_FORBIDDEN_SERIALS`（黑名單裝置序號）；未設定白名單時腳本會主動拒絕執行。
3. **本機補充指引**：若本機存在 `AGENTS.local.md`（不入版控），動手前請一併讀取並遵守該檔之本機硬體與裝置紅線。

## 目錄規劃

- `rime_config/`：RIME 設定檔（`default.custom.yaml`、`bopomofo_tw.custom.yaml`、`bopomofo_tw_custom.dict.yaml`、`taiwan_idioms.dict.yaml`、`taiwan_moedict_chars.dict.yaml` 等 10 份 YAML）與萌典轉檔腳本（採 `uv run --script` ＋ PEP 723）。
- `fcitx5-android/`：Fork 版主程式 Git 子模組（指向 `https://github.com/moregatest/fcitx5-android`）。
- `scripts/`：ADB 裝置守門腳本、RIME 詞庫推送腳本與實戰短片重現腳本。
- `docs/`：架構文件、實機踩坑紀錄、實機驗證截圖與實戰短片。

## 開發與版控規範

- 嚴格使用繁體中文撰寫文件、註解與 commit 訊息。
- 嚴禁提交 `.apk`、金鑰、簽章密碼、keystore 密鑰、個人裝置序號或私人資料。
- 測試與驗收報告以實際指令、輸出與實機截圖／logcat 為準，不以推論代替實測。
