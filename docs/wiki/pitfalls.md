# 天音輸入法實機踩坑與對策紀錄

最後查證：2027-01-01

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

## 8. 英文鍵盤 `updateAlphabetKeys()` 的非區域 `return` 提前跳出
- **現象**：上游 `TextKeyboard.updateAlphabetKeys()` 內寫有 `if (it.def !is KeyDef.Appearance.AltText) return`；原本所有 `AlphabetKey` 全排在前面所以未觸發，但在第 2 排最右加入純 `Text` 標點鍵 `?` 後，遇到 `?` 會直接跳出整支函式，導致第 3 排 `Z..M` 按下 `Caps` 無法切大寫。
- **對策**：改為 `return@forEach`，並替 `updatePunctuationKeys()` 補上空字串保護；實機截圖確認三排大寫完整切換。

## 9. `SpeechRecognizer` 單句端點截斷、閒置斷線與自家上屏觸發 `onUpdateSelection`
- **現象**：Android 系統語音服務於換氣停頓（~1.5–5 秒）即會主動切斷單次辨識；`onResults` 後若未立即釋放舊實例，下次同毫秒銷毀重建易撞到 `ERROR_RECOGNIZER_BUSY (8)`／`ERROR_SERVER_DISCONNECTED (11)`；導入連續聽寫後，自家 `commitText` 上屏又會觸發目標 App 非同步回呼 `onUpdateSelection` 誤殺續錄。
- **對策**：`onResults` 後立即釋放舊實例、補齊 `EXTRA_CALLING_PACKAGE` 與完整錯誤碼、啟動期暫態錯誤自動 250ms 重試一次、收尾遇異常時以最後非空 `partialText` 救援上屏；預設啟用連續聽寫自動續錄（單句上屏後 150ms 續接、換氣靜默續接最多 2 輪後自動收起省電），並於 `FcitxInputMethodService` 設 600ms 自家上屏游標保護窗，只對非自家上屏且游標實質移動才中止語音。

## 10. Android 16 Promoted Ongoing Notification 提升條件、前景收折與音波通知限流
- **現象**：Android 16 狀態列膠囊／OriginOS 原子島須同時滿足 `POST_PROMOTED_NOTIFICATIONS`、`IMPORTANCE != MIN`、`setOngoing(true)`、`setRequestPromotedOngoing(true)`、`setShortCriticalText`、無自訂版面／無著色／非群組摘要才會讓 `hasPromotableCharacteristics() == true`；在自家 App 前景時系統會收折為小圖示（切外部 App 才展開完整膠囊）；另 `onRmsChanged` 每秒觸發數十次，直接 `notify()` 會觸發系統通知頻率限流。
- **對策**：以 `microphone` 前景服務 `VoiceLiveUpdateService` 搭配靜音 `IMPORTANCE_DEFAULT` 頻道與 6 幀單色向量音波（`ic_voice_wave_0..5`），並由 `VoiceLiveUpdateDispatcher` 對音波切換實施 260ms 節流（文字／狀態變更仍 0ms 立即刷新），兼顧音量跳動感與零限流。
