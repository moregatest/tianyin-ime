# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow==13.0.0", "numpy==2.6.0", "fonttools==4.69.1"]
# ///
"""天音輸入法實機短片。使用 macOS 的蘋方繁體、DIN Alternate 與含 libx264 的 FFmpeg。
UV_PYTHON_PREFERENCE=only-managed uv run --script scripts/render_showcase_video.py

可加 --preview 先檢查排版，僅在暫存目錄產生預覽，不取代成片抽幀表。
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

DOCS = Path(__file__).resolve().parents[1] / "docs"
OUT = DOCS / "demo"
W, H, FPS, SR, END = 1080, 1920, 30, 48000, 48
CHAPTERS = [0, 6, 15, 23, 31, 40, END]
CHECKS = (4, 7.9, 10.8, 13.6, 16.9, 19.5, 22.3, 24.6, 26.5, 29.3,
          32.2, 35.6, 37.9, 39.4, 40.7, 41.7, 42.9, 44, 45, 47.3)
INK, WHITE, SOFT = "#0D1117", "#F4F8FA", "#B3C5D2"
AQUA, GOLD, RED = "#56EFED", "#FFBD65", "#FF746F"
R = Image.Resampling
HERE = Path("/System/Library/Fonts")

# 來源白名單。解析度或內容變更均須重新目檢，不能直接沿用舊裁切位置。
# 同一張圖可取多個獨立區塊，後面所有的動畫與推鏡都只接收裁好的區塊。
CUTS = {
    "m1-evidence/idiom_02_buzhibujue.png": (
        "692b98644e2b5e958a6c8a16f3da9074becdfbdd18d27e24755201fc57d099d4",
        (1440, 3120), {'bu': (104, 314, 977, 583)}),
    "m1-evidence/idiom_04_shibangongbei.png": (
        "231b64329dcd2eaf32961291a911b26f36233a48896e786e0609f9dbdb995e83",
        (1440, 3120), {'first': (193, 314, 1066, 583)}),
    "readme-assets/keyboard_after_c2_aligned.png": (
        "6dc978da363dda393dc3b3ca50411aa2029471a01eb6f20b0772d074c4ec25c9",
        (1260, 840), {'new': (0, 0, 1260, 840), 'aligned': (0, 122, 1260, 704)}),
    "readme-assets/keyboard_before_misaligned.png": (
        "e00777818c62cd4343c2b9f83e56efd5a05748a526d47614b31eb893774734fb",
        (1260, 961), {'old': (0, 131, 1260, 800)}),
    "m4-evidence/m4_01_daqian_portrait.png": (
        "4a50bf01aa7e4aac3a2f709f25846b220006d571c0ce960d8ec9e5952fccf17b",
        (1440, 3120), {'idle': (0, 1876, 1440, 2954)}),
    "m4-evidence/m4_04_voice_with_daqian.png": (
        "c8d78faecc40e72879eaa5316391bc32fc43b79353f6f314565269f6aa6fb93d",
        (1440, 3120), {'voice': (0, 1876, 1440, 2954), 'mic': (1174, 30, 1370, 114)}),
    "m4-evidence/m4_07_zong4_fixed.png": (
        "6dfa04d325d0ad8a0a8a18d40b2e0227a057ff3bba88867bcd2a60f8d00e0c3a",
        (1440, 3120), {'four': (0, 1789, 1440, 2016)}),
    "m4-evidence/m4_08_taiwan_readings_fixed.png": (
        "6ae3f329c66f5cd3093beb3b252230916bc2541cc07bda64b7268674aa299f95",
        (1440, 3120), {'phrase': (175, 183, 865, 346)}),
    "m4-evidence/m4_09_zong_dual_readings.png": (
        "ce3f8ea27af2ce77c47844c4a61a7a7ee0a17323fe33c84690a42bfbea882243",
        (1440, 3120), {'one': (0, 1789, 1440, 2016)}),
    "m4-evidence/m4_10_setup_step1_enable.png": (
        "2fc52185190272eb9ee537a5f64266c2102cf836dc9ee5ef2c64ab23d1a1d798",
        (1440, 3120), {'step1': (0, 982, 1440, 2148)}),
    "m4-evidence/m4_11_setup_step2_select.png": (
        "c06dd331abdafe32ffe8e1c79684f88c4439327aba5c5e53235ed1e43d43b5b5",
        (1440, 3120), {'step2': (0, 982, 1440, 2148)}),
    "m4-evidence/m4_12_setup_step3_rime.png": (
        "960453c7545bef1562a601d804098cb529cc34982d197f95568cd351030df9e8",
        (1440, 3120), {'step3': (0, 828, 1440, 2280)}),
    "m4-evidence/m4_13_setup_step4_try_keyboard.png": (
        "1337efaf627055b759aa4dbb7a663b650564b47c315c0941883e7c4fd697541d",
        (1440, 3120), {'step4': (270, 391, 1170, 721), 'trial': (0, 1006, 1440, 1560)}),
    "m4-evidence/m4_14_main_quick_setup.png": (
        "c866218b04697909c5eea8457b4c151a9d540798ae5252a2befac78a6f87ceea",
        (1440, 3120), {'main': (0, 142, 1440, 556), 'reopen': (188, 548, 878, 668)}),
    "m4-evidence/m4_18_chrome_url_daqian.png": (
        "61c3f78105bd5fd646b9bde3c824501fcf39163cfd9325d6c9314c277e9b5ba1",
        (1440, 3120), {'zhbar': (0, 156, 1440, 338), 'zh': (0, 1876, 1440, 2954)}),
    "m4-evidence/m4_19_chrome_url_switch_en.png": (
        "edb0afdd14a95cf670334ae24a6c8d201370710f081c989e301435f2e21b1030",
        (1440, 3120), {'enbar': (0, 156, 1440, 338), 'en': (0, 1876, 1440, 2954)}),
    "m1-evidence/userdb_after_commit.png": (
        "15f7e3204b1195ff4e8f95d4dd30931f416ff3e987071a446f6215b8179e3a09",
        (1440, 3120), {'learned': (193, 314, 1066, 583)}),
}


def load_shots():
    crops = {}
    for name, (digest, size, boxes) in CUTS.items():
        path = DOCS / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"素材已變更，須重驗隱私與裁切位置：{name}")
        with Image.open(path) as src:
            if src.size != size:
                raise ValueError(name)
            for key, rect in boxes.items():
                crops[key] = src.crop(rect).convert("RGB")
    return crops


def faces():
    pf = [HERE / "PingFang.ttc", Path("/Library/Fonts/PingFang.ttc")]
    pf += sorted(Path("/System/Library/AssetsV2").glob(
        "com_apple_MobileAsset_Font*/*.asset/AssetData/PingFang.ttc"))
    fonts = {"num": (HERE / "Supplemental/DIN Alternate Bold.ttf", 0)}
    for file in filter(Path.is_file, pf):
        for i in range(40):
            try:
                family, weight = ImageFont.truetype(str(file), 32, index=i).getname()
            except OSError:
                break
            if family == "PingFang TC" and weight in ("Medium", "Semibold"):
                fonts[weight] = (file, i)
        if len(fonts) == 3:
            return fonts
    raise RuntimeError("找不到蘋方繁體中黑體與中粗體，請在字體簿安裝 PingFang TC")


FACES = faces()
SHOTS = load_shots()


@lru_cache(None)
def font(size, face="Semibold"):
    file, index = FACES[face]
    return ImageFont.truetype(str(file), size, index=index)


@lru_cache(None)
def coverage(face):
    file, index = FACES[face]
    with TTFont(file, fontNumber=index) as tt:
        return set(tt.getBestCmap())


@lru_cache(None)
def check_letter(c, size, face):
    if c.isspace():
        return
    f = font(size, face)
    mask = f.getmask(c)
    if (ord(c) not in coverage(face) or not mask.getbbox()
            or bytes(mask) == bytes(f.getmask(chr(0x10FFFF)))):
        raise ValueError(f"無法繪製 {c} U+{ord(c):04X}：{face} {size}")


def rgb(c):
    return ImageColor.getrgb(c) if isinstance(c, str) else c


def mix(a, b, p):
    return tuple(round(x + (y-x)*p) for x, y in zip(rgb(a), rgb(b)))


def clamp(p):
    return min(1., max(0., p))


def smooth(p):
    s = clamp(p)
    return s*s*(3-2*s)


def enter(t, d=.4):
    return 1 - (1-clamp(t/d))**4


def at(im, layer, x, y, alpha=1):
    if alpha <= 0:
        return
    x, y = round(x-layer.width/2), round(y-layer.height/2)
    mask = layer.getchannel("A") if layer.mode == "RGBA" else None
    if alpha < 1:
        mask = (mask or Image.new("L", layer.size, 255)).point(lambda v: v*alpha)
    im.paste(layer, (x, y), mask)


@lru_cache(400)
def lettering(s, size, color, face, stroke):
    for c in s:
        check_letter(c, size, face)
    f = font(size, face)
    x0, y0, x1, y1 = f.getbbox(s, stroke_width=stroke)
    layer = Image.new("RGBA", (x1-x0+6, y1-y0+6))
    ImageDraw.Draw(layer).text((3-x0, 3-y0), s, fill=color, font=f, stroke_width=stroke)
    return layer.crop(layer.getbbox())


def text(im, s, y, size, color=WHITE, x=540, *, align="center", face="Semibold",
         stroke=0, alpha=1, width=976):
    layer = lettering(s, size, color, face, stroke)
    if layer.width > width:
        raise ValueError(f"{s} 超寬 {layer.width}/{width}")
    x += {"left": .5, "center": 0, "right": -.5}[align]*layer.width
    if x < layer.width/2 or x+layer.width/2 > im.width:
        raise ValueError(f"{s} 超出畫面")
    at(im, layer, x, y, alpha)


def line(im, xy, color, width=2):
    ImageDraw.Draw(im).line(xy, fill=color, width=width)


def mark(im, x, y, scale=1):
    d = ImageDraw.Draw(im)
    for i, height in enumerate((24, 50, 74, 46, 23)):
        a, b = x + (i-2)*16*scale, height*scale/2
        d.rounded_rectangle((a-5*scale, y-b, a+5*scale, y+b), round(5*scale),
                            fill=GOLD if i == 4 else AQUA)


def backdrop():
    y, x = np.ogrid[:H, :W]
    def glow(x0, y0, dx, dy):
        return np.exp(-((x-x0)/dx)**2 - ((y-y0)/dy)**2)[..., None]
    a = rgb(INK) + glow(80, 830, 550, 900)*[0, 16, 25]
    a += glow(1010, 1240, 460, 600)*[15, 8, 4] + glow(540, 910, 610, 750)*[2, 10, 18]
    a += np.random.default_rng(43).normal(0, 1.4, (H, W, 1))
    a[::40, ::40] += 21
    return Image.fromarray(a.astype("uint8"))


BG = backdrop()


def waves(im, t, y=930, strength=1):
    """用不同相位的等距曲線繪出聲波光帶，避免疊在文字上。"""
    field = Image.new("RGBA", (W*2, 1580))
    d = ImageDraw.Draw(field)
    x = np.linspace(-.5, .5, 181)
    for j, color in enumerate((AQUA, GOLD)):
        for k in range(22):
            q = k/21
            v = (x*7 + 1.4*q + j*2.5 + .36*t)
            amp = 213 + 56*np.cos(4*x + t + j) - 95*q
            pos = 790 + 1.90*(amp*np.sin(v) - 114*x + 68*(q-.5))
            d.line(list(zip((x+.5)*W*2, pos)), fill=(*rgb(color),
                   int(strength*(70+147*(1-q)**2))), width=5 if k == 0 else 2)
    field = field.resize((W, 790), R.LANCZOS)
    at(im, field, 540, y)


def header(im, t):
    idx = sum(t >= v for v in CHAPTERS[1:-1])
    mark(im, 107, 146, .89)
    if idx == 0 or t >= 45.5:
        text(im, "Tianyin IME", 147, 45, x=172, align="left")
        for i, c in enumerate("ㄅㄆㄇㄈ"):
            pulse = math.exp(-((t-.5-.25*i)/.16)**2)
            text(im, c, 145-10*pulse, 41, mix(SOFT, GOLD, pulse), 742+77*i)
    else:
        text(im, "天音輸入法", 145, 40, x=170, align="left")
        label = ["", "成語簡拼", "台灣讀音", "內嵌語音", "鍵盤客製", "快速設定"][idx]
        text(im, f"0{idx}", 145, 48, AQUA, 696, face="num")
        line(im, (758, 124, 743, 165), "#597281", 3)
        text(im, label, 145, 40, SOFT, 981, align="right")


def progress(im, t):
    d = ImageDraw.Draw(im)
    for j, (a, b) in enumerate(zip(CHAPTERS, CHAPTERS[1:])):
        x = 78+156*j
        d.rounded_rectangle((x, 1784, x+141, 1790), 3, "#344751")
        part = clamp((t-a)/(b-a))
        if part:
            d.rounded_rectangle((x, 1784, x+max(5, 141*part), 1790), 3,
                                GOLD if j == 0 else AQUA)


def headline(im, t, top, lower, color=AQUA):
    for i, s in enumerate((top, lower)):
        e = enter(t+.06-.07*i, .43)
        text(im, s, 338+148*i+48*(1-e), 114, WHITE if i == 0 else color,
             78, align="left", stroke=0, alpha=e, width=930)


@lru_cache(48)
def corners(w, h, radius):
    mask = Image.new("L", (w*2, h*2))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 2*w-1, 2*h-1), 2*radius, 255)
    return mask.resize((w, h), R.LANCZOS)


@lru_cache(32)
def mount(w, h, radius, bezel):
    """實機畫面外的金屬邊框與環境光。"""
    m = 62
    a = Image.new("RGBA", (w+2*m, h+2*m))
    d = ImageDraw.Draw(a)
    d.rounded_rectangle((m-6, m+12, m+w+6, m+h+35), radius+14, (0, 0, 0, 204))
    a = a.filter(ImageFilter.GaussianBlur(17))
    for inset, c1, c2 in [(0, "#80A9B8", "#3D4855"), (2, "#1E313D", "#151B22"),
                          (5, "#425864", "#212E34"), (7, "#070A0D", "#05080B")]:
        if inset and inset >= bezel:
            continue
        b = bezel-inset
        band = Image.linear_gradient("L").resize((w+2*b, h+2*b))
        face = Image.composite(Image.new("RGB", band.size, c2), Image.new("RGB", band.size, c1), band)
        a.paste(face, (m-b, m-b), corners(*band.size, radius+b))
    return a


def device(shot, w, radius=26, bezel=15):
    h = round(shot.height*w/shot.width)
    base = mount(w, h, radius, bezel).copy()
    base.paste(shot.resize((w, h), R.LANCZOS), (62, 62), corners(w, h, radius))
    return base


def focus(im, box, color, progress=1, radius=16, width=5):
    x, y, a, b = map(round, box)
    if progress <= 0:
        return
    d = ImageDraw.Draw(im)
    # 邊框向外收攏，不掩住候選字。
    pad = int(13*(1-progress))
    d.rounded_rectangle((x-pad, y-pad, a+pad, b+pad), radius+pad,
                        outline=color, width=width)


def touch(im, x, y, t, color=GOLD):
    if not 0 <= t < .56:
        return
    p = t/.56
    d = ImageDraw.Draw(im, "RGBA")
    r = 22+72*(1-(1-p)**2)
    d.ellipse((x-r, y-r, x+r, y+r), outline=(*rgb(color), round(240*(1-p))), width=7)
    d.ellipse((x-25, y-25, x+25, y+25), fill=(*rgb(color), round(175*(1-p))))


@lru_cache(8)
def keycap(w, pressed):
    h = w+6
    pad = 24
    face = Image.new("RGBA", (w+48, h+48))
    d = ImageDraw.Draw(face)
    d.rounded_rectangle((pad, pad+9, pad+w, pad+h+7), 33, (0, 0, 0, 165))
    face = face.filter(ImageFilter.GaussianBlur(9))
    d = ImageDraw.Draw(face)
    d.rounded_rectangle((pad, pad+2, pad+w, pad+h), 34, fill="#0A101A", outline="#415464", width=2)
    top = pad+(9 if pressed else 0)
    d.rounded_rectangle((pad, top, pad+w, top+w-9), 32, fill=AQUA if pressed else "#263B4B",
                        outline=WHITE if pressed else "#597381", width=2)
    d.rounded_rectangle((pad+7, top+7, pad+w-7, top+w-16), 26,
                        fill="#6CFAED" if pressed else "#1B2A36")
    return face


def cap(im, s, x, y, w, dt):
    p = 0 <= dt < .27
    at(im, keycap(w, p), x, y)
    text(im, s, y-6+9*p, round(w*.54), INK if p else (AQUA if dt >= 0 else SOFT), x)


def opening(im, t):
    waves(im, t, 962)
    e = enter(t+.1, .75)
    text(im, "天音", 370+80*(1-e), 177, AQUA, 77, align="left", stroke=1)
    text(im, "輸入法", 370+80*(1-e), 177, WHITE, 438, align="left", stroke=1)
    text(im, "專為台灣注音打造的開源鍵盤", 551, 54, x=80, align="left",
         alpha=enter(t-.15, .65))
    push = smooth(t/6)
    w = round(824 + push*57 + 46*e)
    phone = device(SHOTS["new"], w, 44, 22)
    phone = phone.rotate(-8+4.8*push, R.BICUBIC, expand=True)
    at(im, phone, 540, 1000+114*(1-e)-18*math.sin(.9*t))
    for i, (n, label) in enumerate([("35,303", "筆萌典四字成語"), ("4,698", "筆台灣雙讀音")]):
        x = 79+i*524
        e = enter(t-1.45-.5*i, .66)
        text(im, n, 1489+42*(1-e), 132, GOLD, x, align="left", alpha=e, face="num")
        text(im, label, 1603+42*(1-e), 43, WHITE, x, align="left", alpha=e)
    if t > 1.45:
        line(im, (531, 1432, 531, 1432+194*enter(t-1.45)), "#36505D", 2)
    text(im, "41 鍵大千注音   ·   語音輸入不跳鍵盤", 1713, 44, AQUA, alpha=enter(t-2.65))


def idioms(im, t):
    i = int(t//3)
    dt = t % 3
    entry = enter(dt, .52)
    title, sub, code, word, shot, foot = [
        ("四字成語", "只打四個聲母", "ㄅㄓㄅㄐ", "不知不覺", "bu", "只按四下，第一個就是「不知不覺」"),
        ("同一組聲母", "這次選第二個", "ㄕㄅㄍㄅ", "事倍功半", "first", "點選第二個候選詞「事倍功半」"),
        ("再打一次", "它就排第一", "ㄕㄅㄍㄅ", "事倍功半", "learned", "選過一次，鍵盤就記住你的偏好"),
    ][i]
    headline(im, dt, title, sub, GOLD if i == 1 else AQUA)
    for j, (phonetic, han) in enumerate(zip(code, word)):
        x = 195+230*j
        delay = dt-.25-.25*j if i < 2 else t-3.25-.25*j
        cap(im, phonetic, x, 794+52*(1-entry) if i < 2 else 794, 189, delay)
        text(im, han, 1016+28*(1-enter(delay)), 91, WHITE, x, alpha=enter(delay))
    e = enter(dt-.86, .43) if i < 2 else 1
    w = 882+round(24*smooth(dt/3)) if i < 2 else 906
    y = 1321+round((1-e)*45)
    at(im, device(SHOTS[shot], w, 17), 540, y, e)
    s, x0, y0 = w/873, 540-w/2, y-w*269/1746
    if e == 1:
        focus(im, (x0+13, y0+8, x0+373*s, y0+127*s), AQUA)
        x = x0 + (445 if i == 1 else 7)*s
        focus(im, (x, y0+131*s, x+427*s, y0+267*s), GOLD, enter(dt-.1), radius=10)
        if i == 1:
            touch(im, x+236, y0+208, dt-2.5)
    text(im, foot, 1610, 50, SOFT, alpha=enter(dt-.95 if i < 2 else dt))


def readings(im, t):
    if t < 5.5:
        headline(im, t, "「綜」怎麼打？", "兩種讀音都行")
        for j, (note, label, key, c) in enumerate([
                ("ㄗㄨㄥˋ", "四聲，排第一", "four", AQUA),
                ("ㄗㄨㄥˉ", "一聲，也在同一頁", "one", GOLD)]):
            dt = t-(.25 if j == 0 else 2.55)
            e = enter(dt, .54)
            e = .34+.66*e if j else e
            y = 733+j*443+44*(1-e)
            text(im, note, y, 90, c, 93, align="left", alpha=e)
            text(im, label, y, 46, WHITE, 983, align="right", alpha=e)
            w = 888+round(26*smooth(dt/2.5))
            at(im, device(SHOTS[key], w, 17), 540, y+193, e)
            left = 540-w/2+w*(1082 if j else 0)/1440
            if e == 1:
                focus(im, (left+2, y+179, left+w*212/1440, y+261), c, enter(dt-.58), 13)
        text(im, "教育部正音與日常口語，兩種都保留", 1598, 50, SOFT,
             alpha=enter(t-2.68))
    else:
        dt = t-5.5
        headline(im, dt, "三個詞連著打", "不用手動選字")
        waves(im, t, 970, .32)
        for j, word in enumerate(("綜合", "研究", "危險")):
            e = enter(dt-.2-.3*j)
            text(im, word, 915+42*(1-e), 118, WHITE, 223+j*316, alpha=e, stroke=1)
            line(im, (108+j*316, 1043, 108+j*316+233*e, 1043), GOLD, 6)
        e = enter(dt-.9, .45)
        at(im, device(SHOTS["phrase"], round(848+48*e)), 540, 1351+40*(1-e), e)
        text(im, "連標點一起輸入", 1610, 50, SOFT, alpha=e)


def speech(im, t):
    headline(im, t, "按一下就能說", "鍵盤留在原地")
    live = t >= 2.5
    e = enter(t-2.5)
    if live:
        # 系統綠燈只取原生綠色膠囊，四角不顯示狀態列底色。
        lamp = SHOTS["mic"].convert("RGBA")
        lamp.putalpha(corners(196, 84, 42))
        at(im, lamp, 878, 718, e)
        text(im, "聆聽中", 716, 50, RED, 96, align="left", alpha=e)
        d = ImageDraw.Draw(im)
        for i in range(41):
            amp = (math.sin(i*.43+8*t)+math.cos(i*.23+5*t))**2
            x = 294+11*i
            b = 3 + (10+13*amp)*math.sin(math.pi*i/40)*e
            d.rounded_rectangle((x, 718-b, x+5, 718+b), 3, mix(AQUA, GOLD, i/40))
    else:
        text(im, "點右上角的麥克風", 718, 52, GOLD, 87, align="left", alpha=enter(t-.3))
        line(im, (560, 718, 868, 718, 868, 792), GOLD, 4)
    w = round(864+58*smooth(t/2.45))
    y = 1180
    at(im, device(SHOTS["voice" if live else "idle"], w, 31, 19), 540, y)
    top = y-w*539/1440
    if live:
        focus(im, (91, top+9, 279, top+81), RED, e)
        focus(im, (413, top+592, 753, top+665), AQUA, enter(t-3.5))
    else:
        x = 540+w*(1230/1440-.5)
        focus(im, (x-45, top+6, x+45, top+84), GOLD, enter(t-.57))
        touch(im, x, top+43, t-2.18)
    if t < 4.5:
        text(im, "41 鍵大千注音，全程留在畫面上", 1652, 48, SOFT)
    else:
        text(im, "四類密碼欄位都會停用語音", 1634, 52, WHITE, alpha=enter(t-4.5))
        text(im, "透過 VoiceEngine 介面隔離語音引擎", 1716, 37, SOFT,
             alpha=enter(t-4.66))


def grids(im, t):
    text(im, "從錯位到對齊", 322, 115, x=77, align="left", stroke=0)
    text(im, "6 輪實機微調，刪除鍵移到右上只花 15 分鐘", 456, 43, AQUA, 80, align="left")
    for j, (label, detail, key, y, c) in enumerate([
            ("改前", "首排 12 欄，下方 10 欄", "old", 846, RED),
            ("改後", "4 排 × 12 欄，直向對齊", "aligned", 1422, AQUA)]):
        dt = t-(.08 if j == 0 else 1.72)
        e = .32+.68*enter(dt) if j else enter(dt)
        caption = 548 if not j else 1154
        text(im, label, caption, 49, c, 99, align="left", alpha=e)
        text(im, detail, caption, 42, WHITE, 277, align="left", alpha=e)
        w = 869
        at(im, device(SHOTS[key], w, 15, 12), 540, y+36*(1-e), e)
        top = y-w*SHOTS[key].height/2520
        left = 540-w/2
        # 以首排實際欄寬 8.2% 為基準，兩張圖的參考線落在完全相同的位置。
        d = ImageDraw.Draw(im, "RGBA")
        for col in range(1, 12):
            x = round(left+w*.082*col)
            opacity = (185 if col in (3, 7, 10) else 86) * (1-.61*smooth(t-4.3))
            span = round(2*(y-top-4)*smooth((dt-.36-col*.035)/.7))
            for a in range(0, span, 18):
                d.line((x, top+5+a, x, top+5+min(a+11, span)),
                       (*rgb(c), round(opacity)), 3)
        if j and t >= 4:
            focus(im, (left+.902*w, top+3, left+w-3, top+99), GOLD, enter(t-4))
            focus(im, (left+.82*w, top+101, left+w-3, top+396), AQUA, enter(t-4.3))
    # 對齊實照是第 5 輪，畫面中的全形鍵帽之後才換成半形。
    if t < 4:
        text(im, "第 5 輪對齊 12 欄，縮短行距、放大到 21sp", 1711, 41, SOFT,
             alpha=enter(t-.6))
    else:
        text(im, "第 6 輪再把右側標點改為預設半形", 1711, 46, AQUA,
             alpha=enter(t-4, .25))


def browser(im, t):
    english = t >= 1.5
    headline(im, t, "在網址列", "中英也能切換")
    key = "en" if english else "zh"
    w = round(890+31*smooth(t/3))
    at(im, device(SHOTS[key+"bar"], w, 24, 9), 540, 732)
    at(im, device(SHOTS[key], w, 30, 18), 540, 1220)
    if not english:
        focus(im, (313, 1450, 400, 1545), GOLD, enter(t-.3))
        touch(im, 357, 1497, t-1.23)
    else:
        focus(im, (416, 1440, 756, 1534), AQUA, enter(t-1.5))
    text(im, "已切到英文鍵盤" if english else "輕點地球鍵", 1692, 51, GOLD if not english else AQUA)


def setup(im, t):
    text(im, "四步開始打字", 330, 118, x=77, align="left", stroke=0)
    text(im, "主程式內建台灣詞庫，另裝 RIME 外掛", 472, 47, AQUA, 80, align="left")
    change = (0, 1, 2, 3.5, 4.5)
    stage = sum(t >= p for p in change)-1
    e = enter(t-change[stage], .26)
    d = ImageDraw.Draw(im)
    for i, word in enumerate(("啟用", "設為預設", "載入詞庫", "試打")):
        x = 198+228*i
        c = GOLD if i == stage else AQUA if i < stage else "#748997"
        if i:
            line(im, (x-175, 665, x-53, 665), c, 3)
        d.ellipse((x-39, 626, x+39, 704), fill=c)
        text(im, str(i+1), 665, 51, INK, x, face="num")
        text(im, word, 772, 43, c, x)
    if stage < 3:
        w = round((826 if stage == 2 else 889)+22*e)
        at(im, device(SHOTS[f"step{stage+1}"], w), 540, 1291+29*(1-e))
    elif stage == 3:
        at(im, device(SHOTS["step4"], 872), 540, 1056+22*(1-e))
        at(im, device(SHOTS["trial"], 872), 540, 1450+22*(1-e))
    else:
        at(im, device(SHOTS["main"], 894), 540, 1040+17*(1-e))
        at(im, device(SHOTS["reopen"], 894), 540, 1339+17*(1-e))
        text(im, "從首頁就能重開導引", 1600, 59, GOLD, alpha=e)


def ending(im, t):
    waves(im, t+1, 1300, .72)
    text(im, "大客製時代來了", 465, 63, GOLD, alpha=enter(t))
    for j, s in enumerate(("你的輸入法", "由你定義")):
        e = enter(t-.2*j)
        text(im, s, 720+200*j+60*(1-e), 160, WHITE if not j else AQUA,
             stroke=1, alpha=e)
    for j, s in enumerate("ㄊㄧㄢㄧㄣ"):
        cap(im, s, 540+(j-2)*177, 1273, 149, t-.5-.125*j)
    text(im, "天音輸入法", 1580, 63, alpha=enter(t-.76))


def frame(t, cover=False):
    im = BG.copy()
    header(im, t)
    for start, scene in reversed([(0, opening), (6, idioms), (15, readings), (23, speech),
                                  (31, grids), (37, browser), (40, setup), (45.5, ending)]):
        if t >= start:
            scene(im, t-start)
            break
    if not cover:
        progress(im, t)
    return im


def sheet(images, path):
    board = Image.new("RGB", (4*379+18, 5*702+18), "#03070A")
    d = ImageDraw.Draw(board)
    for i, (t, im) in enumerate(zip(CHECKS, images, strict=True)):
        x = 18+(i%4)*379
        y = 18+(i//4)*702
        board.paste(im.resize((360, 640), R.LANCZOS), (x, y))
        d.text((x+4, y+650), f"00:{int(t):02d}.{round((t%1)*10)}", font=font(26, "num"), fill=AQUA)
    board.save(path)


def preflight():
    for s in ("ㄅㄆㄇㄈ", "ㄗㄨㄥˋ", "ㄗㄨㄥˉ", "綜", "刪除鍵"):
        lettering(s, 80, WHITE, "Semibold", 0)
    for t in CHECKS:
        frame(t)
    print(f"素材 {len(CUTS)} 張，字形與字級 {check_letter.cache_info().currsize} 組通過", flush=True)


def preview():
    folder = Path(tempfile.mkdtemp(prefix="tianyin-preview-"))
    print(folder, flush=True)
    frame(4, True).save(folder/"cover.png")
    sheet(map(frame, CHECKS), folder/"board.png")


def compose(path):
    """原創 120 拍電子配樂。每小節兩秒，提示音跟隨按鍵及選字畫格。"""
    rng = np.random.default_rng(1106)
    mixdown = np.zeros((END*SR, 2))
    tau = math.tau

    def times(dur):
        return np.arange(round(dur*SR))/SR

    def add(start, samples, gain, pan=0):
        pos = round(start*SR)
        dst = mixdown[pos:pos+len(samples)]
        if len(dst):
            dst += samples[:len(dst), None]*gain*np.sqrt([1-pan, 1+pan])

    def hz(note):
        return 440*2**((note-69)/12)

    def pluck(at_time, note, gain, pan, sustain=.25):
        t = times(5*sustain)
        phi = tau*hz(note)*t
        attack = 1-np.exp(-560*t)
        sig = np.sin(phi+.63*np.sin(phi*2)*np.exp(-t*18))
        sig += .16*np.sin(phi*2.002)*np.exp(-t*8)
        sig *= np.exp(-t/sustain)*attack * np.clip((t[-1]-t)*55, 0, 1)
        add(at_time, sig, gain, pan)
        add(at_time+.375, sig, gain*.19, -pan)
        add(at_time+.625, sig, gain*.078, pan)

    def bass(at_time, note, length):
        t = times(length)
        a = tau*hz(note)*t
        body = np.sin(a)+.31*np.sin(2*a)+.12*np.sin(3*a)
        env = (1-np.exp(-55*t))*np.exp(-t*3.3)*np.clip((length-t)*24, 0, 1)
        add(at_time, body*env, .161)

    def kick(t0, gain):
        t = times(.44)
        a = tau*(52*t+102*(1-np.exp(-39*t))/39)
        add(t0, np.tanh(1.3*np.sin(a))*np.exp(-14*t)*(1-np.exp(-780*t)), gain)

    def texture(dur, width):
        n = rng.standard_normal(round(SR*dur))
        return np.convolve(n, np.ones(width)/math.sqrt(width), mode="same")

    def tap(t0, gain):
        t = times(.12)
        wood = np.sin(tau*(832*t+.075*np.sin(470*t)))+.42*np.sin(tau*1301*t)
        add(t0, (wood+.46*texture(.12, 4))*np.exp(-69*t)*(1-np.exp(-2400*t)), gain)

    harmony = [
        (38, [57, 61, 64, 66]), (33, [56, 59, 61, 64]),
        (37, [56, 59, 64, 68]), (30, [57, 61, 64, 68]),
        (35, [54, 57, 61, 62]), (40, [56, 59, 62, 66]),
        (33, [57, 61, 64, 71]), (33, [56, 59, 61, 64]),
    ]
    sequence = [0, 1, 5, 3, 0, 1, 2, 4, 0, 1, 3, 5, 4, 3, 0, 5, 3, 0, 2, 5, 4, 0, 5, 6]
    for bar, idx in enumerate(sequence):
        start = bar*2
        root, chord = harmony[idx]
        for k, n in enumerate(chord):
            t = times(2.4)
            a = tau*hz(n)*t
            env = (1-np.exp(-9*t))*np.clip((2.4-t)*2, 0, 1)
            env *= .83-.15*np.cos(tau*2*t)
            pad = (np.sin(a)+.53*np.sin(a*1.003)+.12*np.sin(a*2))*env
            add(start, pad, .027, (-1)**k*.48)
        bass(start+.045, root, .65)
        kick(start, .287)
        if bar == 23:
            for i, n in enumerate((69, 73, 76, 71, 81)):
                pluck(start+.125*i, n, .087, .15*i-.3, .48)
            break
        bass(start+.78, root+12, .22)
        bass(start+1.27, root+(7 if bar % 2 else 12), .46)
        if bar not in (0, 2, 7, 11, 15, 22):
            kick(start+1, .21)
            if bar % 3 == 1:
                kick(start+1.74, .11)
        if bar >= 1:
            for offset in (.5, 1.5):
                t = times(.16)
                snare = texture(.16, 5)
                snap = snare*(np.exp(-t*36)+.48*np.exp(-abs(t-.013)*110))
                snap += .47*np.sin(tau*203*t)*np.exp(-33*t)
                add(start+offset, snap*(1-np.exp(-830*t)), .054, -.08)
            for i in range(4):
                t = times(.11)
                noise = texture(.11, 2)
                hat = (noise-np.roll(noise, 1))*np.exp(-t*56)
                add(start+.26+i*.5, hat, .022 if i % 2 == 0 else .014, .36*(-1)**i)
        # 讓按鍵提示音占前景，其他小節用切分音回應。
        if bar not in (0, 3, 4, 5, 12, 20, 21, 22):
            for i, pos in enumerate(((.25, .875, 1.5), (.375, 1.25, 1.75))[bar % 2]):
                degree = ((1, 3, 2), (0, 2, 1), (3, 2, 0))[bar % 3][i]
                pluck(start+pos, chord[degree]+(12 if i == 1 else 0),
                      .056 if i == 0 else .046, .3*(-1)**i, .21)
    for start, notes in [(.5, [66, 69, 73, 76]), (6.25, [64, 68, 69, 73]),
                         (9.25, [69, 64, 66, 64])]:
        for i, n in enumerate(notes):
            tap(start+i*.25, .044)
            pluck(start+i*.25, n, .076, -.33+.22*i, .145)
    for at_time, n in [(11.5, 71), (12, 76), (15.25, 78), (17.55, 76), (20.7, 73),
                       (21, 76), (21.3, 80), (25.5, 73), (25.64, 78), (32.75, 73),
                       (35, 76), (38.5, 71), (40, 66), (41, 69), (42, 73),
                       (43.5, 76), (44.5, 78)]:
        tap(at_time, .047)
        pluck(at_time, n, .067, .16, .16)
    for change in [6, 15, 23, 31, 37, 40, 45.5]:
        t = times(.6)
        breeze = texture(.6, 39)*np.exp(-((t-.42)/.12)**2)*np.clip((.6-t)*20, 0, 1)
        add(change-.45, breeze, .023, -.33)
        add(change-.415, breeze, .016, .48)
    fade = times(.67)
    mixdown[-len(fade):] *= np.cos(fade/.67*math.pi/2)[:, None]**2
    pcm = np.rint(mixdown * (29000/np.max(np.abs(mixdown)))).astype("<i2")
    with wave.open(str(path), "wb") as stream:
        stream.setparams((2, 2, SR, 0, "NONE", ""))
        stream.writeframes(pcm.tobytes())


def measure(path):
    meter = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn",
         "-af", "loudnorm=I=-18:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
        check=True, capture_output=True, text=True)
    data = json.loads(re.search(r'\{\s*"input_i".*?\}', meter.stderr, re.S)[0])
    return float(data["input_i"]), float(data["input_tp"])


def encode(path, score):
    loudness, peak = measure(score)
    gain = min(-18-loudness, -1.6-peak)
    command = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-video_size", f"{W}x{H}", "-framerate", str(FPS),
        "-i", "pipe:0", "-i", score, "-map_metadata", "-1",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-profile:v", "high",
        "-level:v", "4.1", "-maxrate", "16M", "-bufsize", "20M", "-g", "60",
        "-af", f"volume={gain:.3f}dB", "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
        "-ac", "2", "-movflags", "+faststart", path]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        with proc.stdin as pipe:
            for i in range(END*FPS):
                if i % (3*FPS) == 0:
                    print(f"合成 {i//FPS:02d}/{END} 秒", flush=True)
                pipe.write(frame(i/FPS).tobytes())
        if proc.wait():
            raise RuntimeError("影片編碼失敗")


def verify(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration,size:stream=codec_name,width,height,pix_fmt,r_frame_rate,"
        "nb_frames,sample_rate,channels,duration,profile", "-of", "json", path])
    data = json.loads(result)
    video, sound = data["streams"]
    expected = dict(codec_name="h264", width=W, height=H, pix_fmt="yuv420p",
                    r_frame_rate=f"{FPS}/1", nb_frames=str(END*FPS))
    audio = dict(codec_name="aac", channels=2, sample_rate=str(SR))
    print(result.decode())
    if not expected.items() <= video.items() or not audio.items() <= sound.items():
        raise ValueError("輸出規格有誤")
    for item in [video, sound, data["format"]]:
        if abs(float(item["duration"])-END) > .025:
            raise ValueError("音畫長度不符")
    level, peak = measure(path)
    print(f"整體響度 {level} LUFS，真峰值 {peak} dBTP")
    if not (-19 <= level <= -17 and peak < -1):
        raise ValueError("成片響度或真峰值不符")


def samples(path):
    # 依解碼後的畫格編號取樣，避免以繪圖預覽取代成品驗收。
    which = "+".join(f"eq(n\\,{round(s*FPS)})" for s in CHECKS)
    command = ["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", "select="+which,
               "-fps_mode", "vfr", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        while block := proc.stdout.read(W*H*3):
            yield Image.frombytes("RGB", (W, H), block)
        if proc.wait():
            raise RuntimeError("影片解碼失敗")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="僅在暫存目錄檢查分鏡")
    args = parser.parse_args()
    preflight()
    if args.preview:
        preview()
        return
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tianyin-", suffix=".tmp", dir=OUT) as temp:
        folder = Path(temp)
        video = folder/"tianyin-showcase-vertical.mp4"
        cover = folder/"tianyin-showcase-cover.png"
        board = folder/"storyboard-check.png"
        score = folder/"score.wav"
        frame(4, True).save(cover)
        compose(score)
        encode(video, score)
        verify(video)
        sheet(samples(video), board)
        for src in (video, cover, board):
            src.replace(OUT/src.name)
            print(OUT/src.name)


if __name__ == "__main__":
    main()
