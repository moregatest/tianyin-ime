# 天音輸入法（`tianyin-ime`）專案知識庫

最後查證：2026-12-29

## 索引
- [架構與交付現況](architecture.md)：雙層架構、官方 RIME 插件白名單載入、41 鍵大千注音、不跳鍵盤內嵌語音、APK 內建詞庫與四步開箱精靈。
- [實機開發踩坑與對策](pitfalls.md)：Android 16 外存擁有者權限、RIME `fluency_editor` 標點丟字、兩岸異讀缺字、Chrome 網址列、語音跨輪串音與密碼欄守門。

## 專案結構與常用指令
- 頂層主倉庫：`tianyin-ime`（分支 `main`，含 `rime_config/`、`scripts/`、`docs/` 與 `fcitx5-android` 子模組）
- Fork 主程式倉庫：`fcitx5-android/`（子模組指向 `https://github.com/moregatest/fcitx5-android`，分支 `master`，基於上游 `a2734138` 疊加 9 筆 Kotlin／資源提交至 `29f5c27c`）
- 取得完整程式碼（含子模組）：
  ```bash
  git clone --recursive https://github.com/moregatest/tianyin-ime.git
  ```
- 重跑全部自寫單元測試（25 項）：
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
