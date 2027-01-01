# 天音輸入法（`tianyin-ime`）專案知識庫

最後查證：2027-01-01

## 索引
- [實戰結案文稿紀實](../CHRONICLE.md)：七天十輪微調全紀錄、架構決策與可複用工程經驗。
- [架構與交付現況](architecture.md)：雙層架構、官方 RIME 插件白名單載入、41 鍵大千與中英統一右上刪除鍵、連續聽寫與 Android 16 動態音波膠囊、APK 內建詞庫與四步開箱精靈。
- [實機開發踩坑與對策](pitfalls.md)：10 大實機踩坑（Android 16 權限、RIME 標點丟字、雙讀音、Chrome 網址列、英文大寫更新、連續聽寫與 Promoted Ongoing 節流等）。

## 專案結構與常用指令
- 頂層主倉庫：`tianyin-ime`（分支 `main`，含 `rime_config/`、`scripts/`、`docs/` 與 `fcitx5-android` 子模組）
- Fork 主程式倉庫：`fcitx5-android/`（子模組指向 `https://github.com/moregatest/fcitx5-android`，分支 `master`，基於上游 `a2734138` 疊加 12 筆 Kotlin／資源提交至 `fad0d5bc`）
- 取得完整程式碼（含子模組）：
  ```bash
  git clone --recursive https://github.com/moregatest/tianyin-ime.git
  ```
- 重跑全部自寫單元測試（34 項）：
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
- 重編 `arm64-v8a` Debug APK：
  ```bash
  cd fcitx5-android && \
  JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
  ANDROID_HOME="$HOME/Library/Android/sdk" \
  PATH="/opt/homebrew/opt/gettext/bin:/opt/homebrew/bin:$PATH" \
  ./gradlew :app:assembleDebug -PbuildABI=arm64-v8a
  ```
- 重建台灣詞庫（PEP 723，`uv run --script`）：
  ```bash
  UV_PYTHON_PREFERENCE=only-managed uv run --script rime_config/build_taiwan_idioms.py
  UV_PYTHON_PREFERENCE=only-managed uv run --script rime_config/build_taiwan_moedict_chars.py
  ```
