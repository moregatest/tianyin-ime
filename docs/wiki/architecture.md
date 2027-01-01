# 天音輸入法架構與交付現況

最後查證：2026-12-29（`fcitx5-android` `29f5c27c`）

## 1. 總體架構原則
- **零改動 C++ 核心**：所有客製化集中於 `fcitx5-android` Kotlin 前端／資源層與 `rime_config/` YAML 詞庫層，降低日後跟進上游 `fcitx5-android` 的合併成本。
- **兩支 APK 協作**：
  1. 天音主程式（`org.fcitx.fcitx5.android.debug`，顯示名 `天音輸入法 (Debug)`，約 69 MB `arm64-v8a`，已內建 10 份台灣詞庫 YAML）。
  2. 官方 RIME 外掛（`org.fcitx.fcitx5.android.plugin.rime`，`0.1.3-0-g048f581c`，5.5 MB `arm64-v8a`）。

## 2. 核心模組對照

| 模組 | 關鍵檔案（相對 `fcitx5-android/app/src/main/`） | 設計重點 |
|---|---|---|
| 官方 RIME 外掛白名單載入 | `AndroidManifest.xml`、`core/data/DataManager.kt`、`ui/main/PluginFragment.kt` | 官方 RIME 外掛無跨程序服務、無簽章程式碼比對；除錯版因 `applicationIdSuffix = ".debug"` 改變了 `PLUGIN_INTENT`。白名單補查官方 `org.fcitx.fcitx5.android.plugin.rime` 並依插件短名 `rime` 去重即可跨套件載入 `librime.so`。 |
| 台灣雙讀音＋萌典成語詞庫 | `rime_config/*.yaml`、`app/build.gradle.kts`（`syncTianyinRimeAssets`）、`core/data/TianyinRimeBootstrapper.kt` | 整合 `terra_pinyin`（保留既有讀音）＋ `taiwan_moedict_chars`（4,698 筆台灣教育部正音與口語雙讀音）＋ `taiwan_idioms`（35,303 筆萌典台灣四字成語）。建置時自動打包至 `assets/tianyin_rime/`，首次啟動由 `TianyinRimeBootstrapper` 安全落地至 App 專屬外部目錄且永不覆蓋 `userdb`。 |
| 41 鍵標準大千注音與英文佈局 | `input/keyboard/BopomofoDaqianLayout.kt`、`BopomofoDaqianKeyboard.kt`、`TextKeyboard.kt`、`KeyboardWindow.kt`、`CommonKeyActionListener.kt`、`data/prefs/AppPrefs.kt` | 中文採方案 C2（4×12 嚴格直向對齊：欄 1–11 各 `8.2%`、欄 12 為 `9.8%`；第 1 排 11 注音＋右上 `⌫`，第 2–4 排 10 注音嚴格對齊欄 1–10＋右側 6 顆預設半形標點 `/` `?` `:` `!` `(` `)` 且長按提供對應全形）＋ V1（直屏預設高度 `26%`、注音 `21sp`、聲調 `22sp` 粗體）＋ D3（底列純淨 `，` 保留長按選單）；英文 `TextKeyboard` 亦比照中文將 `⌫` 移至右上角（右側統一 `11.0%` 直向對齊 `⌫` / `?` / `!`，標準 QWERTY 字母中心零右漂、底列純淨 `,`、修正 `updateAlphabetKeys` 換行更新）；底列 `，`／`。` 送 RIME 原生 `<`／`>` 不丟組字；`KeyboardLayoutSwitchCoordinator` 防排隊舊切換覆蓋；瀏覽器網址列放行中英切換。 |
| 內嵌一鍵語音與即時膠囊 | `input/voice/VoiceEngine.kt`、`VoiceInputController.kt`、`AndroidSpeechVoiceEngine.kt`、`VoiceInputManager.kt`、`VoiceInputGuard.kt`、`VoiceLiveUpdateSpec.kt`、`VoiceLiveUpdateService.kt`、`VoiceWaveformView.kt`、`input/bar/KawaiiBarComponent.kt` | 採介面隔離 `VoiceEngine`（現接 `AndroidSpeechVoiceEngine` `zh-TW`，預留抽換離線 `SherpaOnnxVoiceEngine`）。工具列右側常駐 🎤 鈕不跳離鍵盤，錄音中於 `KawaiiBarComponent` 最外層置頂顯示 60fps 動態音波柱 `VoiceWaveformView` 覆蓋列與停止／取消鈕；預設啟用「按停止才結束」連續聽寫自動續錄模式（單句上屏後 150ms 自動無縫續錄、600ms 自家上屏游標保護窗、換氣停頓靜默續接與連續無聲自動省電收起）；同步透過 `microphone` 前景服務 `VoiceLiveUpdateService` 搭配 Android 16（API 36）`POST_PROMOTED_NOTIFICATIONS`、`setOngoing(true)`、`setRequestPromotedOngoing(true)`、`setShortCriticalText`（`啟動中`／`聆聽中`／`辨識中`）與 6 幀單色向量音波圖示（`ic_voice_wave_0..5`，依 `rmsDb` 採 260ms 節流與雙相位流動變換），由系統層原生繪製狀態列動態音波黑色膠囊／原子島；每輪獨立 `sessionId` 防跨輪串音、8 秒逾時防卡死、結果後即時釋放連線、啟動期暫態 250ms 自動重試與部分文字救援上屏。 |
| 四步開箱導引與首頁入口 | `ui/setup/SetupActivity.kt`、`SetupFragment.kt`、`SetupPage.kt`、`SetupStatusEvaluator.kt`、`ui/main/MainFragment.kt` | 四步引導（啟用→預設→一鍵初始化台灣注音與詞庫→語音授權與頁內即時試打框）；主頁最頂部「天音快速設定」即時顯示狀態並可隨時重開精靈。 |

## 3. 實機測試裝置隔離
- 實機測試環境為 Android 16（`arm64-v8a`），所有 ADB 指令一律經由 `scripts/adb-pixel6.sh` 讀取 `.env.local` 白名單與黑名單執行，避免多機並接時誤觸其他日常裝置。
