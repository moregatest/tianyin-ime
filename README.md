# 天音輸入法（Tianyin IME）

> **大客製時代已經來臨。**  
> 過去我們只能被動忍受大廠輸入法的「最大公約數」——台灣注音缺字、沒有四字成語簡拼、按語音就強制跳離鍵盤、大千鍵位歪斜、刪除鍵不在順手的位置、講長話換口氣就被系統切斷。  
> **天音輸入法**用一週 10 輪實機微調證明：透過開源原生骨幹加上 AI 代理協作與實機驗證迴圈，個人專屬的原生 Android 輸入法已能做到「**說出手感痛點 → 分鐘級改碼、跑測試、上機驗收、推上雲端**」。

---

## 為什麼打造天音？大客製時代的軟體範式轉移

在傳統軟體時代，輸入法這種高頻日常工具幾乎不可能為個人習慣客製：從零開發引擎成本太高，向大廠提需求往往石沉大海。

天音採用 **「Fork `fcitx5-android` 原生 Kotlin 前端（零改動 C++ 核心）＋ 白名單載入官方 `fcitx5-android-rime` 外掛 ＋ 台灣專屬 RIME 詞庫與開箱精靈」** 架構：

- **零改動 C++ 底層**：避免維護龐大原生編譯泥沼，增量編譯只需 7–20 秒，同時保留日後跟進上游更新的彈性。
- **把每一次真實試打抱怨，在十幾分鐘內變成穩定程式碼**：每輪改動皆配套純 Kotlin 單元測試（累計 **34/34 JUnit 4 全過**）、獨立程式碼審查（提前攔截 7 項高風險缺陷）與實機真觸控驗證。
- **開箱即用、免接電腦**：10 份台灣詞庫與設定檔於建置時自動打包進 APK，裝上新手機照著四步精靈點 4 下，立刻擁有專屬的台灣大千注音與內嵌語音體驗。

---

## 實戰展示短片

**[觀看 48 秒直式短片｜換口氣，接著說](docs/demo/tianyin-showcase-vertical.mp4)**

前 27 秒聚焦第 7 到第 10 輪更新。在支援即時通知的 Android 16 裝置上，點一下麥克風，狀態列與鍵盤上方都能看到音波。講到一半停下來換氣，下一句不用再按一次。切到英文鍵盤，刪除鍵也留在右上角。

[<img src="docs/demo/tianyin-showcase-cover.png" width="270" alt="天音輸入法短片封面，點擊觀看新版影片" />](docs/demo/tianyin-showcase-vertical.mp4)

| 時間 | 片中實戰 |
| :---: | :--- |
| 00:00–00:04 | **換口氣，接著說**　連續聽寫、雙層音波與中英鍵盤 |
| 00:04–00:11 | **聆聽提示**　從工具列啟動語音，比對 Android 16 狀態列麥克風膠囊與新版音波膠囊 |
| 00:11–00:19 | **連續聽寫**　說完「明天晚上」，停一下再說「一起吃飯」。第一段辨識完成後 150 毫秒自動續錄。按停止可結束，長時間無聲也會自動收起 |
| 00:19–00:27 | **中英鍵盤**　對照大千注音和英文大寫鍵位。輸入 `Hix`，按右上角刪除鍵，再用右側問號、驚嘆號打出 `Hi?!` |
| 00:27–00:36 | **成語簡拼與記憶**　`ㄅㄓㄅㄐ` 打出「不知不覺」。`ㄕㄅㄍㄅ` 選過一次「事倍功半」，下次就排第一 |
| 00:36–00:41 | **台灣雙讀音**　`ㄗㄨㄥˋ` 第一個就是「綜」，`ㄗㄨㄥˉ` 也能在第一頁找到 |
| 00:41–00:48 | **四步開始打字**　啟用、設為預設、載入詞庫、試打。主程式內建台灣詞庫，另裝官方 RIME 外掛 |

短片以 14 張實機截圖剪輯。連續聽寫段落使用台灣華語合成語音，兩處音波隨人聲起伏。逐字上屏和按鍵動畫為後製示意，未實錄手機收音或辨識過程。可對照[麥克風膠囊](docs/m4-evidence/m4_22_voice_live_update_capsule.png)、[音波膠囊](docs/m4-evidence/m4_23_voice_waveform_capsule.png)和 [`Hi?!` 試打結果](docs/m4-evidence/m4_21_english_top_right_bksp_tap_test.png)三張實機原圖。

影片為 1080 × 1920、每秒 30 幀、H.264 搭配 48 kHz 雙聲道 AAC。腳本讀取已剪好的[聽寫例句](docs/demo/assets/dictation-zh-TW.wav)，合成配樂與提示音，重建時不需存取私人聲線。

[封面原圖](docs/demo/tianyin-showcase-cover.png) · [24 格成片抽幀檢驗表](docs/demo/storyboard-check.png) · [剪輯腳本](scripts/render_showcase_video.py)

在 macOS 安裝蘋方繁體、`DIN Alternate Bold`、`uv`、含 `libx264` 的 `ffmpeg` 和 `ffprobe` 後，於專案根目錄重建短片。腳本會先核對素材的 SHA-256 與尺寸，避免裁切範圍失準。

```bash
UV_PYTHON_PREFERENCE=only-managed uv run --script scripts/render_showcase_video.py
```

---

## 五大核心特色與實機驗證

### 1. 四字成語四聲母簡拼 × `userdb` 動態慣用字記憶

由台灣教育部萌典（`g0v/moedict-data`）自動轉檔匯入 **35,303 筆標準四字成語／熟語**，補齊零聲母介音簡拼規則（`ㄧ/ㄨ/ㄩ` 首碼亦可簡拼），並預設開啟 RIME `userdb` 動態學習（詞庫升級永不覆蓋個人記憶）。

| 選前：輸入 `ㄕㄅㄍㄅ`（`g1e1`） | 選後：點用一次 `事倍功半` 重打即躍升首位 |
| :---: | :---: |
| <img src="docs/m1-evidence/idiom_04_shibangongbei.png" width="300" alt="選字前事半功倍排第1位、事倍功半排第2位" /> | <img src="docs/m1-evidence/userdb_after_commit.png" width="300" alt="選用事倍功半上屏後再打即躍升第1位" /> |

### 2. 兼顧台灣教育部正音 × 日常口語雙讀音

底層 `terra_pinyin` 採大陸普通話審音，常漏收台灣慣用讀音（如 `綜 zong4`、`危 wei2`、`究 jiu4`、`偽 wei4`）。天音透過 [build_taiwan_moedict_chars.py](rime_config/build_taiwan_moedict_chars.py) 在**完全不刪除原有讀音**的前提下疊加 **4,698 筆**萌典台灣單字正音與異讀常用詞，40/40 台灣高頻雙讀音交叉核對零缺漏。

| `ㄗㄨㄥˋ` 首位即出「綜」 | 同頁實證 `ㄗㄨㄥˋ` 與 `ㄗㄨㄥˉ` 雙讀音並存 | 台灣異讀詞零選字連打上屏 |
| :---: | :---: | :---: |
| <img src="docs/m4-evidence/m4_07_zong4_fixed.png" width="240" alt="輸入ㄗㄨㄥˋ第一候選即為綜" /> | <img src="docs/m4-evidence/m4_09_zong_dual_readings.png" width="240" alt="上屏綜字同時輸入一聲ㄗㄨㄥˉ候選列也找得到綜" /> | <img src="docs/m4-evidence/m4_08_taiwan_readings_fixed.png" width="240" alt="連續打出綜合研究危險並維持不知不覺簡拼首位" /> |

### 3. 不跳鍵盤的一鍵連續語音 × Android 16 動態音波膠囊／原子島

工具列右側常駐 🎤 麥克風鈕，點擊後**全程留在天音鍵盤不切換系統輸入法**，並同時具備三層原生升級：

- **Android 16 狀態列膠囊／OriginOS 原子島**：透過 `microphone` 前景服務 `VoiceLiveUpdateService` 與 Android 16（API 36）`POST_PROMOTED_NOTIFICATIONS`、`setRequestPromotedOngoing(true)`、`setShortCriticalText`（`啟動中`／`聆聽中`／`辨識中`），由系統層原生繪製頂部黑色膠囊與原子島；左側配置 6 幀單色向量音波（`ic_voice_wave_0..5`），依說話音量 `rmsDb` 採 260ms 智慧節流即時波動。
- **鍵盤原位 60fps 動態音波覆蓋列**：於 `KawaiiBarComponent` 最外層置頂顯示原生自繪 `VoiceWaveformView` 音波柱、即時辨識預覽與「停止」「取消」按鈕。
- **按停止才結束的連續聽寫與高韌性防護**：單句上屏後 150ms 無縫自動續錄（含 600ms 自家上屏游標保護窗、換氣停頓靜默續接與連續無聲自動省電收起）；內建 `VoiceEngine` 介面隔離、輪次隔離、啟動期暫態 250ms 自動重試、收尾部分文字救援與四類密碼欄守門。

| 工具列常駐麥克風鍵 | 頂部動態音波膠囊／原子島 × 鍵盤 60fps 音波列 |
| :---: | :---: |
| <img src="docs/m4-evidence/m4_01_daqian_portrait.png" width="280" alt="工具列右側常駐麥克風鍵與收起鍵盤鍵並存" /> | <img src="docs/m4-evidence/m4_23_voice_waveform_capsule.png" width="280" alt="Android 16 狀態列動態音波黑色膠囊與鍵盤上方60fps紅色音波柱上下呼應" /> |

### 4. 中英統一右上角刪除鍵 × 41 鍵大千 4×12 嚴格直向對齊

- **中文 41 鍵標準大千注音**：原生 Kotlin 實作 37 個注音符號＋4 個聲調鍵，4 排 12 欄 0 誤差直向對齊（第 1 排最右為 `⌫`，第 2–4 排右側 6 顆預設半形標點 `/` `?` `:` `!` `(` `)` 且長按提供對應全形），底列純淨中文逗號／句號走 RIME 原生 `<`／`>` 鍵碼確保在 `fluency_editor` 下絕不丟字。
- **英文 QWERTY 同步比照右上角刪除鍵**：第 1 排 `Q–P` 右側配置 `11.0%` `⌫`，第 2–3 排右側同位配置垂直對齊的半形 `?` 與 `!`（長按提供延伸標點），底列同樣採用純淨逗號鍵帽，中英切換零肌肉記憶落差；依輸入法與受限欄位自動切換（放行 Chrome 網址列中英切換，四類密碼與強制英文欄附加 `CapabilityFlag.Disable` 防攔截）。

### 5. APK 內建台灣詞庫 × 四步開箱導引精靈

建置期透過 Gradle `syncTianyinRimeAssets` 自動打包 10 份台灣詞庫 YAML 至 `assets/tianyin_rime/`，啟動後由 `TianyinRimeBootstrapper` 落地至 App 專屬外部目錄（徹底避開 Android 16 擁有者權限問題且永不動 `userdb`）；搭配四步開箱精靈與首頁頂部「天音快速設定」，裝上任何新手機都能零指令完成設定。

| 步驟 1：系統啟用導引 | 步驟 3：台灣注音與詞庫一鍵就緒 | 主頁頂部「天音快速設定」 |
| :---: | :---: | :---: |
| <img src="docs/m4-evidence/m4_10_setup_step1_enable.png" width="240" alt="開箱精靈步驟一啟用天音輸入法" /> | <img src="docs/m4-evidence/m4_12_setup_step3_rime.png" width="240" alt="開箱精靈步驟三三項台灣注音狀態全亮綠勾" /> | <img src="docs/m4-evidence/m4_14_main_quick_setup.png" width="240" alt="設定主頁頂端常駐天音快速設定狀態與重開導引入口" /> |

---

## 大客製時代實錄：10 輪實機微調演進（2026-12-26 ～ 2027-01-01）

最能體現「大客製時代」威力的，不是第一版做出來，而是**親自拿著手機試打、隨時講出一句直覺回饋，十幾分鐘內就完成根因排查、程式修補、單元測試、真機驗證與雲端更新**：

| 輪次與時間 | 使用者實機原話回饋 | 查明根因與結構修補 | 交付與驗證 |
| :--- | :--- | :--- | :--- |
| **微調 #1**<br>12-26 21:46（12 分鐘） | 「我輸入注音但沒有『綜』可以選」「我希望兼顧讀音與台灣教育部版本注音」 | `terra_pinyin` 採大陸審音漏收 `綜 zong4` 等整批台灣正音；撰寫萌典全庫轉檔腳本，疊加 4,698 筆雙讀音不覆蓋舊音 | `53b8eb2`／`1cb8e52`：40/40 雙讀音全命中，實測 `ㄗㄨㄥˋ` 首位出「綜」且 `ㄗㄨㄥˉ` 同頁可選 |
| **微調 #2**<br>12-26 23:08（13 分鐘） | 「安裝沒有導引輸入法」 | 原生 `SetupActivity` 僅 2 步且 `shown` 擋重跳、主頁缺入口、APK 未內建詞庫；升級四步精靈＋Gradle 自動打包詞庫＋主頁快速設定 | `adbb1c6a`／`6b98563`：模擬停用全新開箱 5 張截圖驗收全過，單元測試升至 24/24 |
| **微調 #3**<br>12-26 23:59（15 分鐘） | 「移除第一排注音的下標數字鍵；刪除按鍵移到右上」 | 清除首排 `AltText` 與滑動數字，將 `BackspaceKey` 移至第 1 排最右，第 2–4 排還原純淨排面 | `6ee2d03d`／`6948aed`：真觸控驗證已上屏刪字（`不知不覺`→`不知不`）與組字退格雙情境，25/25 通過 |
| **微調 #4**<br>12-27 00:40（10 分鐘） | 「在 Chrome 網址列切換中英文鍵盤只會顯示英文」 | 實機 `dumpsys` 證實 Chrome Omnibox 為 `TYPE_TEXT_VARIATION_URI`；解除網址列硬封鎖，保留四類密碼與 Email 保護 | `752cc870`／`083cb4f`：真實 Chrome 網址列實測 `ㄅㄓㄅㄐ` 上屏搜尋並一鍵切換中英 |
| **微調 #5**<br>12-28 14:09（視覺選型拍板） | 「沒有對齊，請給我 UI 修正方案供我選擇；我覺得上下間距還很有調整的餘裕」 | 排 1（12 欄 `8.2%`）對排 2–4（10 欄 `10%`）錯位；產出互動選型報告頁，拍板 **方案 C2（4×12 嚴格直向對齊）＋ V1（26% 緊湊行距＋21sp／聲調 22sp）＋ D3（底列純淨逗號）** | `a0bf60a1`／`d053528`：4 排 12 欄 0 誤差對齊，上下留白收緊 13%，底列笑臉重疊徹底消除 |
| **微調 #6**<br>12-28 16:06（7 秒增量重編） | 「右側標點符號預設用半形」 | 將第 2–4 排右側 6 鍵預設改為半形 `/` `?` `:` `!` `(` `)`（視覺重心居中、直接輸出半形不丟組字），並於長按選單保留對應全形 `、` `？` `：` `！` `「` `」` | `29f5c27c`／`f948aeb`：25/25 單元測試全過，即時上傳新版 APK 至雲端 |
| **微調 #7**<br>12-31 14:03（10 分鐘） | 「英文排版也要比照中文，刪除鍵也在右上；語音輸入的按鈕有時候會回報失敗」 | 英文 `TextKeyboard` 改為右上角 `⌫`＋右側垂直半形標點欄（`⌫`／`?`／`!` 同位對齊）＋底列純淨逗號並修正大小寫更新；語音強化 4 項根因（結果後即時釋放連線、補齊 `EXTRA_CALLING_PACKAGE` 與錯誤碼、啟動期暫態 250ms 自動重試、部分文字救援與 `onUpdateSelection` 保護） | `11de9cf1`／`b77e256`：29/29 單元測試全過，Pixel 6 Pro 真觸控實測英文大寫、`Hi?!` 刪字與連續語音就緒 |
| **微調 #8**<br>01-01 12:03（5 分鐘） | 「我要在語音輸入的時候出現一樣的效果：Android 16 Live Updates（狀態列黑色膠囊／原子島）」 | 建置三層原生即時通知：`microphone` 前景服務 `VoiceLiveUpdateService` ＋ 宣告 `POST_PROMOTED_NOTIFICATIONS` ＋ `setOngoing(true)`、`setRequestPromotedOngoing(true)`、`setShortCriticalText`（`啟動中`／`聆聽中`／`辨識中`），附高頻音量去重與展開卡片停止／取消按鈕 | `1a2db301`／`70ecc7e`：30/30 單元測試全過，Pixel 6 Pro（Android 16）實測 `promotable=true`、`PROMOTED_ONGOING` 且狀態列原生呈現 `🎤 聆聽中` 黑色膠囊 |
| **微調 #9**<br>01-01 12:18（4 分鐘） | 「他的收音時間是否有限制，我常常講到一半他就停掉」 | 查明為 Android `SpeechRecognizer` 單句端點截斷；導入連續聽寫自動續錄模式（按停止才結束，單句上屏後 150ms 無縫續錄、600ms 自家上屏游標保護窗、換氣停頓靜默續接與連續無聲自動省電收起） | `49c544f8`／`4d4e09d`：34/34 單元測試全過，Pixel 6 Pro 實測跨過系統 5 秒截斷後 156ms 自動無縫續錄且頂部黑色膠囊不閃動 |
| **微調 #10**<br>01-01 13:16（3 分鐘） | 「把麥克風換成音波震動效果，能隨音量波起來變換」 | 狀態列膠囊／原子島左側改為 6 幀單色向量圓角音波圖示（`ic_voice_wave_0..5`）並以 260ms 智慧節流隨 `rmsDb` 音壓與雙相位流動切換；鍵盤覆蓋列同步升級 60fps 原生自繪 `VoiceWaveformView` 音波柱 | `fad0d5bc`／`4afdeca`：34/34 單元測試全過，Pixel 6 Pro 與 OriginOS 實機驗收狀態列膠囊與鍵盤覆蓋列上下同步隨音量波動 |

### 視覺進化前後對照（微調 #3 ～ #10）

#### A. 從「12 欄對 10 欄錯位」進化到「4×12 嚴格直向對齊 ＋ V1 緊湊 21sp ＋ 底列純淨逗號」

| 修正前（排 1 與排 2–4 錯位、行距鬆散、底列逗號重疊） | 修正後（4×12 嚴格垂直對齊、26% 緊湊行距、21sp 字級、底列純淨） |
| :---: | :---: |
| <img src="docs/readme-assets/keyboard_before_misaligned.png" width="360" alt="修正前第1排12鍵與第2至4排10鍵直向錯位" /> | <img src="docs/readme-assets/keyboard_after_c2_aligned.png" width="360" alt="修正後4x12嚴格直向對齊與緊湊飽滿字級" /> |

> 微調 #6（`29f5c27c`）進一步將右側 6 顆標點由全形改為預設半形 `/` `?` `:` `!` `(` `)`（長按保留對應全形），讓右側兩欄的視覺重心也完全居中。

#### B. 右上角刪除鍵真觸控驗收 × Chrome 網址列中英自由切換

| 右上 `⌫` 同步驗證已上屏刪字與組字退格 | Chrome 網址列直接切出 41 鍵大千輸入中文 | Chrome 網址列一鍵切回英文 QWERTY |
| :---: | :---: | :---: |
| <img src="docs/m4-evidence/m4_16_daqian_top_right_bksp_tap_test.png" width="240" alt="右上角刪除鍵同時驗證已上屏刪字與組字退格" /> | <img src="docs/m4-evidence/m4_18_chrome_url_daqian.png" width="240" alt="Chrome網址列直接顯示41鍵大千注音輸入不知不覺" /> | <img src="docs/m4-evidence/m4_19_chrome_url_switch_en.png" width="240" alt="Chrome網址列上屏中文後一鍵切回英文QWERTY" /> |

#### C. 英文鍵盤同步右上角刪除鍵與右側垂直標點欄（微調 #7）

| 英文鍵盤大寫切換三排全更新（右上 `⌫` ＋ 右側 `?`／`!`） | 實打 `H`→`i`→`x`→右上 `⌫`→`?`→`!` 上屏 `Hi?!` |
| :---: | :---: |
| <img src="docs/m4-evidence/m4_20_english_top_right_bksp_caps.png" width="280" alt="英文鍵盤右上角刪除鍵與大寫三排字母完整更新" /> | <img src="docs/m4-evidence/m4_21_english_top_right_bksp_tap_test.png" width="280" alt="英文鍵盤真觸控實測右上刪除鍵刪字與右側半形標點輸出" /> |

---

## 與同文（Trime）／官方 `fcitx5-android` 定位對照

| 比較維度 | 同文輸入法（Trime） | 官方 `fcitx5-android` | 天音輸入法（`tianyin-ime`） |
| :--- | :--- | :--- | :--- |
| 安裝套件數 | 單一 APK 內含 `librime` | 2 支 APK（主程式＋RIME 外掛） | 2 支 APK（天音主程式＋官方 RIME 外掛） |
| 台灣注音開箱 | 需自行下載方案與調校鍵盤 YAML | 預設無台灣注音，易缺 `綜 zong4` 等字 | **APK 內建 10 份詞庫＋四步導引開箱即用** |
| 台灣雙讀音與成語簡拼 | 依使用者自選詞庫 | 無內建台灣四字成語與雙讀音補遺 | **35,303 筆萌典成語＋4,698 筆雙讀音並存** |
| 41 鍵大千與中英鍵盤 | 依社群 YAML 主題適配 | 僅 26 鍵 QWERTY 英文鍵帽 | **原生 Kotlin 4×12 對齊大千＋中英統一右上刪除鍵** |
| 語音輸入體驗 | `VOICE_ASSIST` 新系統易失靈 | 點麥克風會跳離鍵盤切換外部輸入法 | **不跳鍵盤連續聽寫＋Android 16 動態音波膠囊／原子島** |

---

## 專案結構與常用開發指令

```text
tianyin-ime/
├── README.md                  # 本文件（特色總覽與 10 輪大客製演進實錄）
├── AGENTS.md                  # 專案開發指引與實機測試安全規範
├── .env.local.example         # 本機 ADB 裝置白名單與雲端同步目錄設定範例
├── rime_config/               # 台灣注音方案、萌典成語／雙讀音轉檔腳本（PEP 723）與 10 份 YAML
├── scripts/                   # ADB 守門腳本、RIME 推送腳本、雲端最新 APK 同步腳本與短片剪輯腳本
├── fcitx5-android/            # Fork 主程式 Git 子模組（https://github.com/moregatest/fcitx5-android，零改動 C++ 核心）
└── docs/
    ├── CHRONICLE.md           # 專案實戰結案文稿：從想法到日常主力輸入法的七天十輪紀實
    ├── wiki/                  # 專案架構文件與 10 大實機踩坑紀錄
    ├── m1-evidence/           # M1 成語簡拼與 userdb 動態記憶實機證據
    ├── m2-evidence/           # M2 外掛載入與內嵌語音實機證據
    ├── m4-evidence/           # M4 大千鍵盤、雙讀音、四步導引、英文右上刪除鍵與動態音波膠囊實機證據
    ├── readme-assets/         # 裁切去隱私之純鍵盤前後進化對照圖
    └── demo/                  # 實戰展示短片、封面與分鏡抽驗圖
```

### 取得完整程式碼（含 `fcitx5-android` 子模組，不含預編譯 APK）

```bash
git clone --recursive https://github.com/moregatest/tianyin-ime.git
```

### 執行全部自寫單元測試（34/34）

```bash
cd fcitx5-android && \
JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
ANDROID_HOME="$HOME/Library/Android/sdk" \
PATH="/opt/homebrew/opt/gettext/bin:/opt/homebrew/bin:$PATH" \
./gradlew :app:testDebugUnitTest \
  --tests "org.fcitx.fcitx5.android.input.voice.*" \
  --tests "org.fcitx.fcitx5.android.input.keyboard.*" \
  --tests "org.fcitx.fcitx5.android.ui.setup.*"
```

### 編譯 `arm64-v8a` Debug APK（自動內建 `rime_config/*.yaml`）

```bash
cd fcitx5-android && \
JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
ANDROID_HOME="$HOME/Library/Android/sdk" \
PATH="/opt/homebrew/opt/gettext/bin:/opt/homebrew/bin:$PATH" \
./gradlew :app:assembleDebug -PbuildABI=arm64-v8a
```

### 重建萌典台灣四字成語與雙讀音詞庫

```bash
UV_PYTHON_PREFERENCE=only-managed uv run --script rime_config/build_taiwan_idioms.py
UV_PYTHON_PREFERENCE=only-managed uv run --script rime_config/build_taiwan_moedict_chars.py
```

### 延伸閱讀
- 實戰結案文稿紀實：[docs/CHRONICLE.md](docs/CHRONICLE.md)
- 專案知識庫索引：[docs/wiki/index.md](docs/wiki/index.md)
- 系統架構與模組細節：[docs/wiki/architecture.md](docs/wiki/architecture.md)
- 10 大實機開發踩坑與對策：[docs/wiki/pitfalls.md](docs/wiki/pitfalls.md)

---

## 致謝與上游開源專案

天音輸入法之所以能在短短幾天內從想法落地成順手的日常工具，完全建立在無數開源前輩多年累積的基石之上。謹向以下專案、作者與社群致上最誠摯的感謝：

| 上游專案／開放資料 | 角色與貢獻 | 授權／出處 |
| :--- | :--- | :--- |
| **[fcitx5-android](https://github.com/fcitx5-android/fcitx5-android)** | 天音主程式 Fork 的原生 Android 輸入法骨幹與現代化 Kotlin 鍵盤架構，讓我們得以零改動 C++ 底層專注打磨台灣注音與內嵌語音體驗 | `LGPL-2.1` |
| **[fcitx5-android-rime](https://github.com/fcitx5-android/fcitx5-android-rime)** 與 **[Fcitx5](https://github.com/fcitx/fcitx5)** | 提供乾淨的輸入法框架與官方 RIME 外掛架構 | `LGPL-2.1` |
| **[RIME 中州韻輸入法引擎（librime）](https://github.com/rime/librime)** | 提供強大的跨平台輸入法核心、開放式組字規則與 `userdb` 動態詞頻記憶 | `BSD-3-Clause` |
| **[rime-bopomofo](https://github.com/rime/rime-bopomofo)** 與 **[rime-terra-pinyin](https://github.com/rime/rime-terra-pinyin)** | 佛振與 RIME 社群維護的台灣正體注音方案（`bopomofo_tw`、`zhuyin.yaml`）與地球拼音基礎詞庫（拼音碼表改編自 **[CC-CEDICT](https://cc-cedict.org/wiki/)**） | `LGPL-3.0`／`CC BY-SA 3.0` |
| **[萌典開放資料（g0v/moedict-data）](https://github.com/g0v/moedict-data)** | 承載中華民國教育部《重編國語辭典修訂本》開放語料；天音的 35,303 筆台灣四字成語簡拼與 4,698 筆台灣正音雙讀音補遺皆由此自動轉檔與反向校驗而來 | 依原教育部辭典與萌典開放資料授權標註出處 |
| **[同文輸入法（Trime）](https://github.com/osfans/trime)** | 長期深耕 Android RIME 生態，提供珍貴的行動端注音設計參考與比較基準 | `GPL-3.0` |

> 各引用元件與衍生詞庫均保留其原始授權條款與著作權聲明；Fork 主程式子模組（[`moregatest/fcitx5-android`](https://github.com/moregatest/fcitx5-android)）完整沿用上游 `LGPL-2.1` 授權。
