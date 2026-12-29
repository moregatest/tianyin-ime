# 天音輸入法實機踩坑與對策紀錄

最後查證：2026-12-27

## 1. 官方 RIME 外掛預設不含台灣注音，且 `terra_pinyin` 缺台灣教育部正音
- **現象**：官方 `fcitx5-android-rime` 預設僅含 `luna_pinyin` 與 `stroke`；補上 `rime-bopomofo`＋`terra_pinyin` 後，輸入 `ㄗㄨㄥˋ`（四聲）找不到「綜」，亦缺「危（`ㄨㄟˊ`）」、「究（`ㄐㄧㄡˋ`）」、「偽（`ㄨㄟˋ`）」等台灣日常讀音。
- **對策**：在 `rime_config/` 內補齊上游 `bopomofo*`/`zhuyin`/`terra_pinyin`，並以 `build_taiwan_moedict_chars.py` 由萌典全庫萃取出 4,698 筆缺失台灣正音單字與異讀常用詞，透過 `import_tables` 疊加保留原有讀音，兼顧台灣教育部正音與口語雙讀音。

## 2. Android 16 外部資料目錄擁有者權限（`Permission denied`）
- **現象**：首次啟動 App 前若先以 `adb shell mkdir` 建立 `/sdcard/Android/data/org.fcitx.fcitx5.android.debug/files/data/rime`，目錄擁有者為 `shell`，會導致 RIME 引擎啟動報 `Permission denied`。
- **對策**：APK 改由 `TianyinRimeBootstrapper` 於 App 程序內部透過 `context.getExternalFilesDir(null)` 建立並複製內建詞庫，擁有者天生正確；手動推送腳本 `scripts/push-rime-config.sh` 亦先驗證父目錄已由 App 建立。

## 3. RIME `fluency_editor` 下 `CommitAction` 會清掉尚未上屏的注音
- **現象**：獨立審查查核 `librime 1.16.1` 證實台灣注音採用 `fluency_editor`（`_auto_commit = false`），點底列中文標點若走 `CommonKeyActionListener` 的 `CommitAction`，會執行 `select(0)` 後直接 `reset()`，把尚未上屏的整段注音清空丟字。
- **對策**：底列全形 `，`／`。` 改送 RIME 原生標點鍵碼 `<`／`>`（由 RIME `punctuator` 自動提交前文並輸出全形標點，保留第 4 排 `,` `ㄝ` 與 `.` `ㄡ`）；其他需先提交組字的場景改送 `FcitxKey_Return` 而非無條件 `reset()`。

## 4. `SpeechRecognizer` 跨輪回呼串音、密碼欄漏判與 `setComposingText` 破壞選取
- **現象**：獨立審查本機重現取消第一輪後遲到結果仍可寫入第二輪或新欄位；可見密碼（`0x91`）與數字密碼（`0x12`）未帶 `CapabilityFlag.Password`；語音預覽直接 `setComposingText` 會覆蓋選取原文並打亂 `CursorTracker`。
- **對策**：每輪配發不可變 `sessionId`，取消／錯誤即失效並重建 `SpeechRecognizer`；新增 `VoiceInputGuard` 涵蓋四類密碼並於 `onStartInput` 重啟強制取消舊輪；語音暫時文字改僅顯示於最外層覆蓋列，最終結果單次呼叫 `commitText`。

## 5. Chrome 網址列（`TYPE_TEXT_VARIATION_URI`）兼作搜尋框
- **現象**：初期將 `TYPE_TEXT_VARIATION_URI` 列入受限欄位排除大千注音，導致在 Chrome Omnibox 切到中文仍只能顯示英文鍵盤。
- **對策**：實機 `dumpsys input_method` 確認 Chrome 網址列為 `inputType=0x80011`、無 `IME_FLAG_FORCE_ASCII`，解除 `TYPE_TEXT_VARIATION_URI` 封鎖（保留四類密碼、Email、純數字、電話、日期時間保護），讓網址列自由切換中英文。

## 6. 原生 `SetupActivity` 兩步精靈與 `shown` 旗標造成安裝後無導引
- **現象**：僅檢查系統啟用與切換兩步，且同行程 `shown == true` 不再重跳、主頁無入口，使用者開 App 不知如何設定 RIME 與語音。
- **對策**：改為四步開箱導引精靈（含一鍵詞庫初始化與頁內即時試打框），以 `SetupStatusEvaluator` 判斷核心是否未完成，並於 `MainFragment` 頂部常駐「天音快速設定」即時狀態入口。

## 7. 26 個小寫英文字母硬體掃描碼查表為 0
- **現象**：`ScancodeMapping` 僅收錄大寫鍵名，傳小寫字元會退回 `KEY_RESERVED`。
- **對策**：`BopomofoDaqianLayout.scancodeLookupChar()` 查詢掃描碼時轉大寫，`FcitxKeyAction.act` 仍保持小寫給 RIME。
