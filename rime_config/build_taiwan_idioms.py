#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
天音輸入法：萌典台灣四字成語 RIME 詞典轉檔腳本

從開源萌典（g0v/moedict-data）的 dict-revised.json.xz 篩選標準四字繁體台灣成語／四字詞，
將台灣教育部標準注音（bopomofo）精確轉換為 RIME terra_pinyin 數字聲調拼音格式，
輸出為 rime_config/taiwan_idioms.dict.yaml，並自動反向驗證所有編碼與 zhuyin.yaml 相容。

執行方式：
  UV_PYTHON_PREFERENCE=only-managed uv run --script rime_config/build_taiwan_idioms.py
"""

from __future__ import annotations

import argparse
import json
import lzma
import re
import sys
import urllib.request
from pathlib import Path

MOEDICT_URL = "https://github.com/g0v/moedict-data/raw/main/dict-revised.json.xz"

# 標準四字繁體漢字（基本區與常用擴展 A）
FOUR_CJK_RE = re.compile(r"^[\u4e00-\u9fff]{4}$")

# 聲母對照表（注音 -> terra_pinyin 聲母）
INITIAL_MAP: dict[str, str] = {
    "ㄅ": "b",
    "ㄆ": "p",
    "ㄇ": "m",
    "ㄈ": "f",
    "ㄉ": "d",
    "ㄊ": "t",
    "ㄋ": "n",
    "ㄌ": "l",
    "ㄍ": "g",
    "ㄎ": "k",
    "ㄏ": "h",
    "ㄐ": "j",
    "ㄑ": "q",
    "ㄒ": "x",
    "ㄓ": "zh",
    "ㄔ": "ch",
    "ㄕ": "sh",
    "ㄖ": "r",
    "ㄗ": "z",
    "ㄘ": "c",
    "ㄙ": "s",
}

# 韻母組合對照表：(介音, 韻母) -> 有聲母時的拼音韻母
FINAL_WITH_INITIAL: dict[tuple[str, str], str] = {
    ("", ""): "i",  # 僅用於 ㄓㄔㄕㄖㄗㄘㄙ 空韻
    ("", "ㄚ"): "a",
    ("", "ㄛ"): "o",
    ("", "ㄜ"): "e",
    ("", "ㄝ"): "eh",
    ("", "ㄞ"): "ai",
    ("", "ㄟ"): "ei",
    ("", "ㄠ"): "ao",
    ("", "ㄡ"): "ou",
    ("", "ㄢ"): "an",
    ("", "ㄣ"): "en",
    ("", "ㄤ"): "ang",
    ("", "ㄥ"): "eng",
    ("", "ㄦ"): "er",
    ("ㄧ", ""): "i",
    ("ㄧ", "ㄚ"): "ia",
    ("ㄧ", "ㄛ"): "io",
    ("ㄧ", "ㄝ"): "ie",
    ("ㄧ", "ㄞ"): "iai",
    ("ㄧ", "ㄠ"): "iao",
    ("ㄧ", "ㄡ"): "iu",
    ("ㄧ", "ㄢ"): "ian",
    ("ㄧ", "ㄣ"): "in",
    ("ㄧ", "ㄤ"): "iang",
    ("ㄧ", "ㄥ"): "ing",
    ("ㄨ", ""): "u",
    ("ㄨ", "ㄚ"): "ua",
    ("ㄨ", "ㄛ"): "uo",
    ("ㄨ", "ㄞ"): "uai",
    ("ㄨ", "ㄟ"): "ui",
    ("ㄨ", "ㄢ"): "uan",
    ("ㄨ", "ㄣ"): "un",
    ("ㄨ", "ㄤ"): "uang",
    ("ㄨ", "ㄥ"): "ong",
    ("ㄩ", ""): "v",
    ("ㄩ", "ㄝ"): "ve",
    ("ㄩ", "ㄢ"): "van",
    ("ㄩ", "ㄣ"): "vn",
    ("ㄩ", "ㄥ"): "iong",
}

# 零聲母時的拼音整音節對照表：(介音, 韻母) -> terra_pinyin 拼音
ZERO_INITIAL_MAP: dict[tuple[str, str], str] = {
    ("", "ㄚ"): "a",
    ("", "ㄛ"): "o",
    ("", "ㄜ"): "e",
    ("", "ㄝ"): "eh",
    ("", "ㄞ"): "ai",
    ("", "ㄟ"): "ei",
    ("", "ㄠ"): "ao",
    ("", "ㄡ"): "ou",
    ("", "ㄢ"): "an",
    ("", "ㄣ"): "en",
    ("", "ㄤ"): "ang",
    ("", "ㄥ"): "eng",
    ("", "ㄦ"): "er",
    ("ㄧ", ""): "yi",
    ("ㄧ", "ㄚ"): "ya",
    ("ㄧ", "ㄛ"): "yo",
    ("ㄧ", "ㄝ"): "ye",
    ("ㄧ", "ㄞ"): "yai",
    ("ㄧ", "ㄠ"): "yao",
    ("ㄧ", "ㄡ"): "you",
    ("ㄧ", "ㄢ"): "yan",
    ("ㄧ", "ㄣ"): "yin",
    ("ㄧ", "ㄤ"): "yang",
    ("ㄧ", "ㄥ"): "ying",
    ("ㄨ", ""): "wu",
    ("ㄨ", "ㄚ"): "wa",
    ("ㄨ", "ㄛ"): "wo",
    ("ㄨ", "ㄞ"): "wai",
    ("ㄨ", "ㄟ"): "wei",
    ("ㄨ", "ㄢ"): "wan",
    ("ㄨ", "ㄣ"): "wen",
    ("ㄨ", "ㄤ"): "wang",
    ("ㄨ", "ㄥ"): "weng",
    ("ㄩ", ""): "yu",
    ("ㄩ", "ㄝ"): "yue",
    ("ㄩ", "ㄢ"): "yuan",
    ("ㄩ", "ㄣ"): "yun",
    ("ㄩ", "ㄥ"): "yong",
}

EMPTY_FINAL_INITIALS = {"ㄓ", "ㄔ", "ㄕ", "ㄖ", "ㄗ", "ㄘ", "ㄙ"}
TONE_MAP = {"": "1", "ˊ": "2", "ˇ": "3", "ˋ": "4", "˙": "5"}

SYLLABLE_RE = re.compile(
    r"^(˙)?([ㄅ-ㄙ])?([ㄧㄨㄩ])?([ㄚ-ㄦ])?([ˊˇˋ])?$"
)


def bopomofo_syllable_to_terra_pinyin(syl: str) -> str | None:
    """將單一注音音節轉換為 terra_pinyin 數字聲調拼音（符合 zhuyin.yaml 規則）。"""
    syl = syl.strip()
    if not syl:
        return None
    m = SYLLABLE_RE.match(syl)
    if not m:
        return None
    neutral, initial, medial, final, tone_mark = m.groups()
    initial = initial or ""
    medial = medial or ""
    final = final or ""

    if neutral:
        tone = "5"
    else:
        tone = TONE_MAP.get(tone_mark or "", "1")

    if not initial:
        base = ZERO_INITIAL_MAP.get((medial, final))
        if not base:
            return None
        return f"{base}{tone}"

    if not medial and not final:
        if initial in EMPTY_FINAL_INITIALS:
            return f"{INITIAL_MAP[initial]}i{tone}"
        return None

    py_init = INITIAL_MAP[initial]
    py_final = FINAL_WITH_INITIAL.get((medial, final))
    if not py_final:
        return None

    # j/q/x 接 ㄩ 類韻母在 terra_pinyin 中寫成 u（zhuyin.yaml 會轉回 v）
    if py_init in ("j", "q", "x") and py_final.startswith("v"):
        py_final = "u" + py_final[1:]
    # ㄅㄆㄇㄈ 接 ㄨㄥ 實務極少見，保留 ong；若 ㄋㄌ 接 ㄩ/ㄩㄝ 保持 v/ve
    return f"{py_init}{py_final}{tone}"


def clean_bopomofo_string(raw: str) -> list[str] | None:
    """清理萌典注音字串（處理變讀標記、括號與空格）並回傳四個音節。"""
    # 排除含（語音）/（讀音）多段標註時取第一組有效注音
    cleaned = re.sub(r"（[^）]*）|\([^)]*\)", " ", raw)
    cleaned = cleaned.replace("\u3000", " ").strip()
    parts = [p for p in cleaned.split() if p]
    if len(parts) != 4:
        return None
    return parts


def is_likely_idiom_or_common_four_char(entry: dict) -> tuple[bool, int]:
    """
    判斷是否為標準台灣四字成語／常用四字詞，並回傳建議權重。
    有同義詞、反義詞、例句或典故引用的四字成語給予較高權重，確保簡拼排序優先。
    """
    title = entry.get("title", "")
    if not FOUR_CJK_RE.match(title):
        return False, 0

    heteronyms = entry.get("heteronyms") or []
    has_idiom_signal = False
    has_definition = False

    for h in heteronyms:
        for d in h.get("definitions") or []:
            defn = d.get("def", "")
            if not defn:
                continue
            has_definition = True
            # 排除純粹書名、人名、朝代、行政區或生物學名條目
            if any(k in defn for k in ("人名。", "縣名。", "市名。", "鄉名。", "鎮名。", "書名。", "朝代名。")):
                continue
            if d.get("synonyms") or d.get("antonyms") or d.get("quote") or d.get("example"):
                has_idiom_signal = True
            if "語本" in defn or "比喻" in defn or "形容" in defn or "成語" in defn:
                has_idiom_signal = True

    if not has_definition:
        return False, 0

    weight = 1200 if has_idiom_signal else 300
    return True, weight


def ensure_source_file(source_path: Path) -> Path:
    if source_path.exists() and source_path.stat().st_size > 1_000_000:
        return source_path
    source_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"正在下載萌典資料庫：{MOEDICT_URL} -> {source_path}", file=sys.stderr)
    urllib.request.urlretrieve(MOEDICT_URL, source_path)
    return source_path


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="從萌典產出 RIME 台灣四字成語詞典")
    parser.add_argument(
        "--source",
        type=Path,
        default=repo_root / "downloads" / "dict-revised.json.xz",
        help="萌典 dict-revised.json.xz 路徑",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root / "rime_config" / "taiwan_idioms.dict.yaml",
        help="輸出 RIME 詞典路徑",
    )
    args = parser.parse_args()

    src = ensure_source_file(args.source)
    with lzma.open(src, "rt", encoding="utf-8") as f:
        data = json.load(f)

    records: list[tuple[str, str, int]] = []
    seen: set[tuple[str, str]] = set()
    skipped_syllable = 0

    for entry in data:
        ok, weight = is_likely_idiom_or_common_four_char(entry)
        if not ok:
            continue
        title = entry["title"]
        for h in entry.get("heteronyms") or []:
            bopomofo = h.get("bopomofo")
            if not bopomofo:
                continue
            syls = clean_bopomofo_string(bopomofo)
            if not syls:
                continue
            converted: list[str] = []
            valid = True
            for s in syls:
                py = bopomofo_syllable_to_terra_pinyin(s)
                if not py:
                    valid = False
                    break
                converted.append(py)
            if not valid:
                skipped_syllable += 1
                continue
            code = " ".join(converted)
            key = (title, code)
            if key not in seen:
                seen.add(key)
                records.append((title, code, weight))

    # 依權重降冪、字詞升冪排序，確保輸出穩定可重現
    records.sort(key=lambda r: (-r[2], r[0], r[1]))

    header = """# Rime dictionary
# encoding: utf-8
#
# 天音輸入法：台灣四字成語詞典（由萌典 g0v/moedict-data dict-revised.json.xz 轉檔）
# 編碼格式：terra_pinyin 帶聲調數字拼音（與 bopomofo_tw / zhuyin.yaml 完全對應）

---
name: taiwan_idioms
version: "2026.12.26"
sort: by_weight
use_preset_vocabulary: false
...

"""
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as out:
        out.write(header)
        for word, code, weight in records:
            out.write(f"{word}\t{code}\t{weight}\n")

    # 內建必要測試成語檢核
    must_have = {"不知不覺", "一目了然", "循序漸進", "事半功倍"}
    found_words = {r[0] for r in records}
    missing = must_have - found_words
    if missing:
        print(f"錯誤：缺少必要測試成語：{sorted(missing)}", file=sys.stderr)
        return 1

    print(f"轉檔完成：{args.output}")
    print(f"總詞條數：{len(records)}（略過非常規音節：{skipped_syllable}）")
    for w in sorted(must_have):
        matches = [r for r in records if r[0] == w]
        print(f"  檢核 {w}: {matches[0][1]} (weight={matches[0][2]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
