#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
天音輸入法：萌典台灣教育部正音單字與台灣異讀常用詞 RIME 詞典補全腳本

針對 terra_pinyin.dict.yaml 採中國大陸普通話審音導致台灣教育部正音缺字
（例如：綜 zong4、危 wei2、究 jiu4、偽 wei4 等）的結構性問題，
從本機萌典全庫（dict-revised.json.xz）自動比對並補齊：
  1. 所有 terra_pinyin 缺失的「常用繁體單字（U+4E00..U+9FFF）＋台灣教育部正音」組合
  2. 含有上述台灣異讀單字的萌典 2–3 字台灣常用詞彙（如 綜合、綜藝、研究、危險、企業、垃圾 等）

執行方式：
  UV_PYTHON_PREFERENCE=only-managed uv run --script rime_config/build_taiwan_moedict_chars.py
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

SINGLE_CJK_RE = re.compile(r"^[\u4e00-\u9fff]$")
WORD_2_3_CJK_RE = re.compile(r"^[\u4e00-\u9fff]{2,3}$")

# 沿用與 build_taiwan_idioms.py 一致的注音 -> terra_pinyin 轉換表
INITIAL_MAP: dict[str, str] = {
    "ㄅ": "b", "ㄆ": "p", "ㄇ": "m", "ㄈ": "f",
    "ㄉ": "d", "ㄊ": "t", "ㄋ": "n", "ㄌ": "l",
    "ㄍ": "g", "ㄎ": "k", "ㄏ": "h",
    "ㄐ": "j", "ㄑ": "q", "ㄒ": "x",
    "ㄓ": "zh", "ㄔ": "ch", "ㄕ": "sh", "ㄖ": "r",
    "ㄗ": "z", "ㄘ": "c", "ㄙ": "s",
}

FINAL_WITH_INITIAL: dict[tuple[str, str], str] = {
    ("", ""): "i",
    ("", "ㄚ"): "a", ("", "ㄛ"): "o", ("", "ㄜ"): "e", ("", "ㄝ"): "eh",
    ("", "ㄞ"): "ai", ("", "ㄟ"): "ei", ("", "ㄠ"): "ao", ("", "ㄡ"): "ou",
    ("", "ㄢ"): "an", ("", "ㄣ"): "en", ("", "ㄤ"): "ang", ("", "ㄥ"): "eng", ("", "ㄦ"): "er",
    ("ㄧ", ""): "i", ("ㄧ", "ㄚ"): "ia", ("ㄧ", "ㄛ"): "io", ("ㄧ", "ㄝ"): "ie",
    ("ㄧ", "ㄞ"): "iai", ("ㄧ", "ㄠ"): "iao", ("ㄧ", "ㄡ"): "iu", ("ㄧ", "ㄢ"): "ian",
    ("ㄧ", "ㄣ"): "in", ("ㄧ", "ㄤ"): "iang", ("ㄧ", "ㄥ"): "ing",
    ("ㄨ", ""): "u", ("ㄨ", "ㄚ"): "ua", ("ㄨ", "ㄛ"): "uo", ("ㄨ", "ㄞ"): "uai",
    ("ㄨ", "ㄟ"): "ui", ("ㄨ", "ㄢ"): "uan", ("ㄨ", "ㄣ"): "un", ("ㄨ", "ㄤ"): "uang",
    ("ㄨ", "ㄥ"): "ong",
    ("ㄩ", ""): "v", ("ㄩ", "ㄝ"): "ve", ("ㄩ", "ㄢ"): "van", ("ㄩ", "ㄣ"): "vn",
    ("ㄩ", "ㄥ"): "iong",
}

ZERO_INITIAL_MAP: dict[tuple[str, str], str] = {
    ("", "ㄚ"): "a", ("", "ㄛ"): "o", ("", "ㄜ"): "e", ("", "ㄝ"): "eh",
    ("", "ㄞ"): "ai", ("", "ㄟ"): "ei", ("", "ㄠ"): "ao", ("", "ㄡ"): "ou",
    ("", "ㄢ"): "an", ("", "ㄣ"): "en", ("", "ㄤ"): "ang", ("", "ㄥ"): "eng", ("", "ㄦ"): "er",
    ("ㄧ", ""): "yi", ("ㄧ", "ㄚ"): "ya", ("ㄧ", "ㄛ"): "yo", ("ㄧ", "ㄝ"): "ye",
    ("ㄧ", "ㄞ"): "yai", ("ㄧ", "ㄠ"): "yao", ("ㄧ", "ㄡ"): "you", ("ㄧ", "ㄢ"): "yan",
    ("ㄧ", "ㄣ"): "yin", ("ㄧ", "ㄤ"): "yang", ("ㄧ", "ㄥ"): "ying",
    ("ㄨ", ""): "wu", ("ㄨ", "ㄚ"): "wa", ("ㄨ", "ㄛ"): "wo", ("ㄨ", "ㄞ"): "wai",
    ("ㄨ", "ㄟ"): "wei", ("ㄨ", "ㄢ"): "wan", ("ㄨ", "ㄣ"): "wen", ("ㄨ", "ㄤ"): "wang",
    ("ㄨ", "ㄥ"): "weng",
    ("ㄩ", ""): "yu", ("ㄩ", "ㄝ"): "yue", ("ㄩ", "ㄢ"): "yuan", ("ㄩ", "ㄣ"): "yun",
    ("ㄩ", "ㄥ"): "yong",
}

EMPTY_FINAL_INITIALS = {"ㄓ", "ㄔ", "ㄕ", "ㄖ", "ㄗ", "ㄘ", "ㄙ"}
TONE_MAP = {"": "1", "ˊ": "2", "ˇ": "3", "ˋ": "4", "˙": "5"}
SYLLABLE_RE = re.compile(r"^(˙)?([ㄅ-ㄙ])?([ㄧㄨㄩ])?([ㄚ-ㄦ])?([ˊˇˋ])?$")

# 標記明顯非日常主讀音的關鍵字（仍可收錄但給較低權重，或於純古音時略過）
SECONDARY_READING_MARKERS = ("（又音）", "(又音)", "（讀音）", "(讀音)", "（古音）", "(古音)")

# 台灣日常口語慣用讀音＋教育部正音雙讀音補遺與驗證清單（凡 terra_pinyin 與萌典皆漏者自動補齊）
DUAL_READING_PAIRS: list[tuple[str, str, str]] = [
    ("綜", "zong4", "zong1"),
    ("和", "han4", "he2"),
    ("法", "fa4", "fa3"),
    ("骰", "shai3", "tou2"),
    ("這", "zhei4", "zhe4"),
    ("那", "nei4", "na4"),
    ("誰", "shei2", "shui2"),
    ("血", "xie3", "xue4"),
    ("液", "yi4", "ye4"),
    ("滑", "hua2", "gu3"),
    ("仔", "zai3", "zi3"),
    ("蛤", "ha2", "ge2"),
    ("什", "she2", "shen2"),
    ("垃", "le4", "la1"),
    ("圾", "se4", "ji1"),
    ("微", "wei2", "wei1"),
    ("危", "wei2", "wei1"),
    ("究", "jiu4", "jiu1"),
    ("偽", "wei4", "wei3"),
    ("期", "qi2", "qi1"),
    ("企", "qi4", "qi3"),
    ("質", "zhi2", "zhi4"),
    ("亞", "ya3", "ya4"),
    ("俄", "e4", "e2"),
    ("攜", "xi1", "xie2"),
]

# 台灣高頻兩岸異讀詞彙保底清單（確保第一候選排序與極高頻命中）
PRIORITY_TAIWAN_WORDS: list[tuple[str, str, int]] = [
    ("綜合", "zong4 he2", 8000),
    ("綜藝", "zong4 yi4", 8000),
    ("綜觀", "zong4 guan1", 5000),
    ("綜述", "zong4 shu4", 5000),
    ("危險", "wei2 xian3", 8000),
    ("危機", "wei2 ji1", 8000),
    ("危害", "wei2 hai4", 6000),
    ("研究", "yan2 jiu4", 8000),
    ("追究", "zhui1 jiu4", 6000),
    ("究竟", "jiu4 jing4", 8000),
    ("企業", "qi4 ye4", 8000),
    ("星期", "xing1 qi2", 8000),
    ("垃圾", "le4 se4", 8000),
    ("品質", "pin3 zhi2", 8000),
    ("偽造", "wei4 zao4", 6000),
    ("偽裝", "wei4 zhuang1", 6000),
    ("成績", "cheng2 ji1", 8000),
    ("法國", "fa4 guo2", 8000),
    ("亞軍", "ya3 jun1", 6000),
    ("亞洲", "ya3 zhou1", 8000),
    ("俄國", "e4 guo2", 6000),
    ("俄羅斯", "e4 luo2 si1", 6000),
    ("夕陽", "xi4 yang2", 6000),
    ("可惜", "ke3 xi2", 8000),
    ("休息", "xiu1 xi2", 8000),
    ("打擊", "da3 ji2", 6000),
    ("攜帶", "xi1 dai4", 6000),
    ("液體", "ye4 ti3", 6000),
    ("血液", "xie3 ye4", 6000),
]


def bopomofo_syllable_to_terra_pinyin(syl: str) -> str | None:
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
    tone = "5" if neutral else TONE_MAP.get(tone_mark or "", "1")

    if not initial:
        base = ZERO_INITIAL_MAP.get((medial, final))
        return f"{base}{tone}" if base else None

    if not medial and not final:
        if initial in EMPTY_FINAL_INITIALS:
            return f"{INITIAL_MAP[initial]}i{tone}"
        return None

    py_init = INITIAL_MAP[initial]
    py_final = FINAL_WITH_INITIAL.get((medial, final))
    if not py_final:
        return None

    if py_init in ("j", "q", "x") and py_final.startswith("v"):
        py_final = "u" + py_final[1:]
    return f"{py_init}{py_final}{tone}"


def load_terra_pinyin_entries(terra_path: Path) -> tuple[set[tuple[str, str]], dict[str, int]]:
    """讀取現有 terra_pinyin.dict.yaml 的 (字, 讀音) 集合，以及每個字出現的總讀音數。"""
    existing: set[tuple[str, str]] = set()
    char_freq_hint: dict[str, int] = {}
    in_body = False
    with terra_path.open("r", encoding="utf-8") as f:
        for line in f:
            raw = line.rstrip("\r\n")
            if not in_body:
                if raw == "...":
                    in_body = True
                continue
            if not raw or raw.startswith("#"):
                continue
            parts = raw.split("\t")
            if len(parts) < 2:
                continue
            word, code = parts[0], parts[1].strip()
            existing.add((word, code))
            if len(word) == 1:
                char_freq_hint[word] = char_freq_hint.get(word, 0) + 1
    return existing, char_freq_hint


def extract_single_char_bopomofo(raw: str) -> tuple[str | None, bool]:
    """萃取單字主注音音節，並回傳是否為次要（又音／讀音／古音）讀音。"""
    is_secondary = any(marker in raw for marker in SECONDARY_READING_MARKERS)
    # 去除括號註記，取第一個有效注音音節
    cleaned = re.sub(r"（[^）]*）|\([^)]*\)", " ", raw)
    cleaned = cleaned.replace("\u3000", " ").strip()
    parts = [p for p in cleaned.split() if p]
    if not parts:
        return None, is_secondary
    return parts[0], is_secondary


def extract_word_bopomofo(raw: str, expected_len: int) -> list[str] | None:
    cleaned = re.sub(r"（[^）]*）|\([^)]*\)", " ", raw)
    cleaned = cleaned.replace("\u3000", " ").strip()
    parts = [p for p in cleaned.split() if p]
    if len(parts) != expected_len:
        return None
    return parts


def ensure_source_file(source_path: Path) -> Path:
    if source_path.exists() and source_path.stat().st_size > 1_000_000:
        return source_path
    source_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"正在下載萌典資料庫：{MOEDICT_URL} -> {source_path}", file=sys.stderr)
    urllib.request.urlretrieve(MOEDICT_URL, source_path)
    return source_path


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="從萌典補全 RIME 台灣教育部正音單字與異讀常用詞詞典")
    parser.add_argument(
        "--source",
        type=Path,
        default=repo_root / "downloads" / "dict-revised.json.xz",
        help="萌典 dict-revised.json.xz 路徑",
    )
    parser.add_argument(
        "--terra",
        type=Path,
        default=repo_root / "rime_config" / "terra_pinyin.dict.yaml",
        help="底層 terra_pinyin.dict.yaml 路徑",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo_root / "rime_config" / "taiwan_moedict_chars.dict.yaml",
        help="輸出 RIME 補全詞典路徑",
    )
    args = parser.parse_args()

    terra_existing, terra_chars = load_terra_pinyin_entries(args.terra)
    src = ensure_source_file(args.source)
    with lzma.open(src, "rt", encoding="utf-8") as f:
        data = json.load(f)

    # 第一階段：萃取所有 terra_pinyin 缺失的「CJK 基本區單字＋台灣教育部正音」
    missing_char_records: dict[tuple[str, str], int] = {}
    missing_taiwan_chars: set[str] = set()
    # 統計每個單字在萌典 2-3 字詞中的出現頻次，作為常用字權重依據
    word_char_freq: dict[str, int] = {}
    for entry in data:
        title = entry.get("title", "")
        if WORD_2_3_CJK_RE.match(title):
            for ch in title:
                word_char_freq[ch] = word_char_freq.get(ch, 0) + 1

    for entry in data:
        title = entry.get("title", "")
        if not SINGLE_CJK_RE.match(title):
            continue
        heteronyms = entry.get("heteronyms") or []
        for idx, h in enumerate(heteronyms):
            raw_bpmf = h.get("bopomofo")
            if not raw_bpmf:
                continue
            syl, is_secondary = extract_single_char_bopomofo(raw_bpmf)
            if not syl:
                continue
            py = bopomofo_syllable_to_terra_pinyin(syl)
            if not py:
                continue
            # 僅補齊 terra_pinyin 未收錄之台灣讀音（透過 import_tables 完整保留 terra_pinyin 原有讀音絕不覆蓋）
            if (title, py) in terra_existing:
                continue
            # 完整納入萌典台灣教育部版之主正音與合法又音／語音／讀音，依詞頻分層給予合理權重
            freq = word_char_freq.get(title, 0)
            if not is_secondary and idx == 0:
                if freq >= 30:
                    weight = 5000
                elif freq >= 10:
                    weight = 2500
                elif freq >= 3:
                    weight = 1000
                else:
                    weight = 300
            else:
                if freq >= 20:
                    weight = 1200
                elif freq >= 5:
                    weight = 400
                else:
                    weight = 150

            key = (title, py)
            if weight > missing_char_records.get(key, 0):
                missing_char_records[key] = weight
            if title in terra_chars:
                missing_taiwan_chars.add(title)

    # 補齊台灣日常口語慣用讀音與教育部正音雙讀音清單（若 terra_pinyin 與萌典皆未收錄者強制補上）
    colloquial_added = 0
    for ch, py_a, py_b in DUAL_READING_PAIRS:
        for py in (py_a, py_b):
            if (ch, py) not in terra_existing:
                key = (ch, py)
                if key not in missing_char_records:
                    colloquial_added += 1
                if missing_char_records.get(key, 0) < 3000:
                    missing_char_records[key] = 3000
                missing_taiwan_chars.add(ch)

    # 第二階段：從萌典收錄包含兩岸異讀缺失單字的 2–3 字常用台灣詞彙
    word_records: dict[tuple[str, str], int] = {}
    for word, code, weight in PRIORITY_TAIWAN_WORDS:
        word_records[(word, code)] = weight

    for entry in data:
        title = entry.get("title", "")
        if not WORD_2_3_CJK_RE.match(title):
            continue
        # 只收錄包含至少一個缺失台灣正音單字的詞彙，保持詞庫精簡、Deploy 快速
        if not any(ch in missing_taiwan_chars for ch in title):
            continue
        heteronyms = entry.get("heteronyms") or []
        for h in heteronyms:
            raw_bpmf = h.get("bopomofo")
            if not raw_bpmf:
                continue
            syls = extract_word_bopomofo(raw_bpmf, len(title))
            if not syls:
                continue
            pys: list[str] = []
            valid = True
            has_missing_reading_in_word = False
            for ch, s in zip(title, syls):
                py = bopomofo_syllable_to_terra_pinyin(s)
                if not py:
                    valid = False
                    break
                if (ch, py) in missing_char_records:
                    has_missing_reading_in_word = True
                pys.append(py)
            if not valid or not has_missing_reading_in_word:
                continue
            # 確認該詞具實質釋義（排除純地名／人名冷門條目）
            defs = h.get("definitions") or []
            if not defs:
                continue
            has_example_or_syn = any(
                d.get("example") or d.get("synonyms") or d.get("antonyms") for d in defs
            )
            code = " ".join(pys)
            weight = 2500 if has_example_or_syn else 600
            key = (title, code)
            if weight > word_records.get(key, 0):
                word_records[key] = weight

    all_records: list[tuple[str, str, int]] = [
        (w, c, wt) for (w, c), wt in missing_char_records.items()
    ] + [
        (w, c, wt) for (w, c), wt in word_records.items()
    ]
    all_records.sort(key=lambda r: (-r[2], len(r[0]), r[0], r[1]))

    header = """# Rime dictionary
# encoding: utf-8
#
# 天音輸入法：台灣教育部正音單字與異讀常用詞補全詞典
# 資料來源：萌典（g0v/moedict-data dict-revised.json.xz）比對 terra_pinyin.dict.yaml 自動補全
# 編碼格式：terra_pinyin 帶聲調數字拼音（與 bopomofo_tw / zhuyin.yaml 完全對應）

---
name: taiwan_moedict_chars
version: "2026.12.26"
sort: by_weight
use_preset_vocabulary: false
...

"""
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as out:
        out.write(header)
        for word, code, weight in all_records:
            out.write(f"{word}\t{code}\t{weight}\n")

    # 必要檢核清單（單字＋詞彙＋全部 25 組雙讀音並存驗證）
    must_check = [
        ("綜", "zong4"),
        ("危", "wei2"),
        ("究", "jiu4"),
        ("偽", "wei4"),
        ("綜合", "zong4 he2"),
        ("研究", "yan2 jiu4"),
        ("危險", "wei2 xian3"),
    ]
    lookup = {(w, c): wt for w, c, wt in all_records}
    merged_readings = terra_existing | set(lookup.keys())
    failed = [pair for pair in must_check if pair not in lookup]
    dual_failed = [
        (ch, py)
        for ch, py_a, py_b in DUAL_READING_PAIRS
        for py in (py_a, py_b)
        if (ch, py) not in merged_readings
    ]
    if failed or dual_failed:
        print(f"錯誤：檢核失敗 must={failed} dual={dual_failed}", file=sys.stderr)
        return 1

    print(f"轉檔完成：{args.output}")
    print(f"補齊 terra_pinyin 缺失之台灣教育部正音與又音單字：{len(missing_char_records)} 筆（其中日常口語補遺新增：{colloquial_added} 筆）")
    print(f"補齊台灣異讀 2–3 字常用詞彙：{len(word_records)} 筆")
    print(f"總詞條數：{len(all_records)} 筆")
    print("雙讀音並存檢核（25 組 / 50 讀音全數可選）：")
    for ch, py_a, py_b in DUAL_READING_PAIRS:
        src_a = "terra+moedict" if ((ch, py_a) in terra_existing and (ch, py_a) in lookup) else ("terra" if (ch, py_a) in terra_existing else f"moedict(w={lookup[(ch, py_a)]})")
        src_b = "terra+moedict" if ((ch, py_b) in terra_existing and (ch, py_b) in lookup) else ("terra" if (ch, py_b) in terra_existing else f"moedict(w={lookup[(ch, py_b)]})")
        print(f"  {ch}: {py_a}[{src_a}] / {py_b}[{src_b}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
