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
CHAPTERS = (0, 4, 11, 19, 27, 36, 41, END)
CHECKS = (3.2, 5.3, 6.9, 8.2, 9.2, 11.9, 13.9, 15.8, 18.3, 22.1, 23.1, 24.2,
          24.7, 26.3, 28.8, 31.8, 34.8, 37.4, 39.3, 41.6, 42.6, 43.9, 45, 47.5)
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
        (1260, 840), {'aligned': (0, 122, 1260, 704)}),
    "m4-evidence/m4_07_zong4_fixed.png": (
        "6dfa04d325d0ad8a0a8a18d40b2e0227a057ff3bba88867bcd2a60f8d00e0c3a",
        (1440, 3120), {'four': (0, 1789, 1440, 2016)}),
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
    "m4-evidence/m4_20_english_top_right_bksp_caps.png": (
        "97e6da8d1a2a98e1445ba0dc0f79eb5a006fcad63b0a3a73494675f20139fa22",
        (1440, 3120), {'caps': (0, 2001, 1440, 2950)}),
    "m4-evidence/m4_21_english_top_right_bksp_tap_test.png": (
        "112db1fa3dd341536fd7f5fa16cf11b6e3c45d8f0042a94301d04149aa2e9f01",
        (1440, 3120), {'lower': (0, 2001, 1440, 2950), 'result': (96, 1274, 328, 1428)}),
    "m4-evidence/m4_22_voice_live_update_capsule.png": (
        "723715f7c8521495f7fc2783b4e9cca69352e79503fc682107472fad91e2be8f",
        (1440, 3120), {'previous': (0, 2001, 1440, 2950), 'mic': (195, 31, 454, 115)}),
    "m4-evidence/m4_23_voice_waveform_capsule.png": (
        "619208c7c6620b5c7a00aff623013e8ecabd6228612af614576a3d0c9abf45ba",
        (1440, 3120), {'listening': (0, 2001, 1440, 2950), 'chip': (170, 31, 429, 115), 'green': (1174, 30, 1370, 114)}),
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
        label = ["", "雙層音波", "連續聽寫", "中英鍵盤", "成語簡拼", "台灣讀音", "快速設定"][idx]
        text(im, f"0{idx}", 145, 48, AQUA, 696, face="num")
        line(im, (758, 124, 743, 165), "#597281", 3)
        text(im, label, 145, 40, SOFT, 981, align="right")


def progress(im, t):
    d = ImageDraw.Draw(im)
    for j, (a, b) in enumerate(zip(CHAPTERS, CHAPTERS[1:])):
        x = 78+134*j
        d.rounded_rectangle((x, 1784, x+120, 1790), 3, "#344751")
        part = clamp((t-a)/(b-a))
        if part:
            d.rounded_rectangle((x, 1784, x+max(5, 120*part), 1790), 3,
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


# 依專案 ic_voice_wave_0..5 與 VoiceLiveUpdateSpec 的 6 組柱高製作動態示意。
# 只在示意鏡頭替換音柱，實機特寫保留截圖原貌。
CHIP_BARS = ((4, 6, 8, 6, 4), (5, 11, 8, 10, 5), (7, 13, 18, 11, 6),
             (6, 10, 14, 18, 8), (10, 18, 13, 19, 9), (12, 16, 21, 15, 11))


def level(t):
    """片頭與功能介紹沒有口白，使用示意節奏。"""
    a = t % 3.5
    gate = smooth((a-.22)/.26)*smooth((2.17-a)/.27)
    return gate*(.55+.28*math.sin(a*9)+.14*math.sin(a*21))


@lru_cache(None)
def dictation_audio():
    """只讀取剪好的合成例句。聲線和原始試音不參與重建。"""
    path = OUT / "assets" / "dictation-zh-TW.wav"
    expected = "25517b036498a1863666e47bdd6771c6e8437db42d4a97c75da113977af11747"
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("聽寫音檔已更動，請重新校對逐字時間與混音")
    with wave.open(str(path), "rb") as src:
        if src.getparams()[:4] != (1, 2, SR, SR*6):
            raise ValueError("聽寫音檔須為 6 秒、48 kHz、16 位元單聲道")
        return np.frombuffer(src.readframes(src.getnframes()), "<i2").astype(float)/32768


def speech_level(t, duration):
    """以人聲的均方根音量驅動兩處音柱，排除伴奏與提示音。"""
    audio = dictation_audio()
    i = round(t*SR)
    r = round(duration*SR/2)
    window = audio[max(0, i-r):i+r]
    if not len(window):
        return 0.
    rms = math.sqrt(np.mean(window**2))
    return min(1., max(0., (rms-.004)/.185))


def animated_voice(t, *, speaking=False):
    chip = SHOTS["chip"].copy()
    keys = SHOTS["listening"].copy()
    step = math.floor(t/.26)
    # 狀態列取整個刷新區間的音量，以免兩次刷新間漏掉短音節。
    if speaking:
        v = speech_level((step+.5)*.26, .26)
        strength = speech_level(t, .1)
    else:
        v = level(step*.26)
        strength = .14+.86*level(t)
    index = 0 if v < .14 else 1 if v < .36 else (2 if v < .68 else 4) + step % 2
    # 狀態列每 260 毫秒刷新一次，鍵盤音柱則逐格平滑改變。
    def bars(layer, box, levels):
        x, y, w, h = box
        bg = layer.getpixel((x, y))
        ink = layer.getpixel((x+w//2, y+h//2))
        band = Image.new("RGB", (w*4, h*4), bg)
        d = ImageDraw.Draw(band)
        gap = band.width/5
        radius = gap*.27
        for i, height in enumerate(levels):
            cx = (i+.5)*gap
            half = max(radius, height*2)
            d.rounded_rectangle((cx-radius, 2*h-half, cx+radius, 2*h+half),
                                round(radius), fill=ink)
        layer.paste(band.resize((w, h), R.LANCZOS), (x, y))

    bars(chip, (23, 18, 45, 48), [h*1.86 for h in CHIP_BARS[index]])
    heights = []
    for i, weight in enumerate((.48, .85, 1, .82, .52)):
        osc = .5+.5*math.sin(11*t+i*1.15)
        heights.append(98*min(1, .18+weight*strength*(.45+.55*osc)))
    bars(keys, (28, 18, 98, 104), heights)
    return chip, keys


def capsule(im, chip, x, y, w, alpha=1):
    h = round(chip.height*w/chip.width)
    layer = chip.resize((w, h), R.LANCZOS)
    layer.putalpha(corners(w, h, h//2))
    at(im, layer, x, y, alpha)


def signal(im, t, y, strength):
    """青藍與琥珀色的聲紋帶。"""
    field = Image.new("RGBA", (W*2, 660))
    d = ImageDraw.Draw(field)
    for i in range(93):
        v = i/92
        x = W*2*v
        a = .5+.5*math.sin(t*7+v*45)
        b = .5+.5*math.cos(t*5-v*15)
        h = 10+(50+190*strength)*(.15+.85*b)*(.24+.76*a)
        d.rounded_rectangle((x-6, 330-h, x+6, 330+h), 6,
                            (*mix(AQUA, GOLD, smooth((v-.4)*4)), 204))
    at(im, field.resize((W, 330), R.LANCZOS), 540, y)


def opening(im, t):
    e = enter(t+.15, .75)
    text(im, "天音", 358+65*(1-e), 177, AQUA, 80, align="left", stroke=1)
    text(im, "輸入法", 358+65*(1-e), 177, WHITE, 442, align="left", stroke=1)
    text(im, "換口氣，接著說", 558, 92, GOLD, x=85, align="left",
         alpha=enter(t-.1, .54))
    chip, keys = animated_voice(t+.95)
    signal(im, t, 812, .42+.55*level(t+.95))
    capsule(im, chip, 540, 812, 540+round(48*e))
    push = smooth(t/4)
    w = round(858+45*e+26*push)
    phone = device(keys, w, 41, 21).rotate(5-2.8*push, R.BICUBIC, expand=True)
    at(im, phone, 540, 1300+68*(1-e)-13*math.sin(t))
    text(im, "連續聽寫   ·   雙層音波   ·   中英鍵盤", 1716, 46, WHITE,
         alpha=enter(t-.84))


def speech(im, t):
    y = 1192
    if t < 2:
        headline(im, t, "點一下麥克風", "鍵盤留在原地")
        w = round(865+55*smooth(t/2))
        at(im, device(SHOTS["lower"], w, 30, 18), 540, y)
        x = 540+w*(1230/1440-.5)
        cy = y-w*(949/2-71)/1440
        text(im, "從工具列直接開始聽寫", 743, 54, GOLD, 87, align="left",
             alpha=enter(t-.16))
        line(im, (680, 743, x, 743, x, cy-60), GOLD, 4)
        focus(im, (x-45, cy-41, x+45, cy+41), GOLD, enter(t-.35))
        touch(im, x, cy, t-1.75)
        text(im, "啟動遇到暫時錯誤，會自動重試一次", 1650, 48, SOFT)
        return
    latest = t >= 3.5
    dt = t-3.5 if latest else t-2
    if latest:
        headline(im, dt, "上看狀態列", "下看鍵盤音波")
        # 換成新版時先停一拍給觀眾看未加動畫的實機圖。
        if dt < .8:
            chip, keys = SHOTS["chip"], SHOTS["listening"]
        else:
            chip, keys = animated_voice(dt-.8)
        label = "第 10 輪  ·  上下兩處都隨音量跳動"
    else:
        headline(im, dt, "開始聽寫", "頂端就有提示")
        chip, keys = SHOTS["mic"], SHOTS["previous"]
        label = "第 8 輪  ·  Android 16 聆聽膠囊"
    text(im, "狀態列", 731, 46, SOFT, 88, align="left")
    capsule(im, chip, 538, 731, 464)
    if latest:
        capsule(im, SHOTS["green"], 904, 731, 180, enter(dt))
    at(im, device(keys, 920, 30, 18), 540, y)
    if latest:
        # 保留圖示右側與「聆」之間的空隙，邊框只從上下收攏。
        pad = round(10*(1-enter(dt-.28)))
        if dt >= .28:
            focus(im, (88, 896-pad, 169, 972+pad), RED, width=4)
        focus(im, (336, 679, 435, 783), GOLD, enter(dt-.1), 34)
    text(im, label, 1627, 46, AQUA if latest else GOLD)
    if latest and dt >= .8:
        text(im, "音波動態示意", 1711, 35, SOFT)


def dictation(im, t):
    headline(im, t, "說完一句", "自動接著聽")
    chip, keys = animated_voice(t, speaking=True)
    capsule(im, chip, 792, 695, 387)
    text(im, "合成語音示意", 695, 46, SOFT, 91, align="left")
    # 依剪好的人聲逐字對時，另排在實機鍵盤上方。
    cues = (.56, .85, 1.12, 1.49, 3.98, 4.26, 4.57, 4.92)
    count = sum(t >= k for k in cues)
    for i, c in enumerate("明天晚上一起吃飯"[:count]):
        text(im, c, 874, 101, WHITE if i < 4 else AQUA, 139+i*108)
    if (t*2) % 1 < .65:
        line(im, (85+count*108, 822, 85+count*108, 929), GOLD, 6)
    line(im, (83, 980, 994, 980), "#375769")
    at(im, device(keys, 882, 26, 17), 540, 1332)
    if t < 2:
        caption = "第一句先轉成文字"
    elif t < 3.7:
        caption = "150 毫秒後自動續錄"
    elif t < 5.65:
        caption = "換口氣，繼續說下一句"
    else:
        caption = "講完按停止，長時間無聲也會自動收起"
        focus(im, (767, 1052, 864, 1120), GOLD, enter(t-5.65))
        touch(im, 814, 1085, t-7.5)
    text(im, caption, 1710, 46, GOLD)


# 英文驗收實打順序，座標以裁好的原始鍵盤為準。聲音、點按和示意文字共用時間。
KEY_EVENTS = ((.25, 786, 422, "H"), (.75, 958, 208, "Hi"), (1.25, 425, 628, "Hix"),
              (1.85, 1362, 242, "Hi"), (2.35, 1362, 444, "Hi?"), (2.85, 1362, 650, "Hi?!"))


def keyboards(im, t):
    if t < 3.5:
        text(im, "中英切換", 324, 116, WHITE, 82, align="left")
        text(im, "刪除鍵都在右上", 467, 116, AQUA, 82, align="left")
        w = 872
        for j, (src, title, y) in enumerate([
                (SHOTS["aligned"], "41 鍵大千注音   /   4 排 12 欄", 874),
                (SHOTS["caps"].crop((0, 140, 1440, 748)), "英文大寫   /   三排同步切換", 1454)]):
            e = .33+.67*enter(t-.49*j)
            text(im, title, 590+588*j, 45, SOFT, 102, align="left", alpha=e)
            at(im, device(src, w, 20), 540, y+33*(1-e), e)
            top = y-src.height*w/(2*src.width)
            focus(im, (881, top+5, 971, top+(117 if j else 97)), GOLD, enter(t-.93))
            if j:
                focus(im, (881, top+126, 971, top+364), AQUA, enter(t-2))
        line(im, (926, 1101, 926, 1101+138*enter(t-1.12)), GOLD, 3)
        return
    dt = t-3.5
    headline(im, dt, "打錯了？", "按右上角刪除")
    step = sum(dt >= event[0] for event in KEY_EVENTS)
    src = SHOTS["caps" if dt < .69 else "lower"]
    w, y = 926, 1234
    at(im, device(src, w, 30, 18), 540, y)
    if step:
        start, px, py, result = KEY_EVENTS[step-1]
        x = 540+(px-720)*w/1440
        cy = y+(py-474.5)*w/1440
        focus(im, (x-42, cy-44, x+42, cy+44), GOLD if step <= 4 else AQUA)
        touch(im, x, cy, dt-start)
        if dt < 3.25:
            text(im, result, 726, 157, RED if step == 3 else WHITE, 88, align="left")
    if dt >= 3.25:
        text(im, "實機結果", 725, 61, AQUA, 88, align="left")
        at(im, device(SHOTS["result"], 357, 18, 12), 795, 722)
    else:
        text(im, "按鍵示意", 730, 44, SOFT, 969, align="right")
    text(im, "右側就有半形問號和驚嘆號" if step >= 5 else "先打 Hix，再刪掉多出的 x",
         1677, 52, SOFT)


def idioms(im, t):
    i = int(t//3)
    dt = t % 3
    entry = enter(dt, .52)
    title, sub, code, word, shot, foot = [
        ("四字成語", "只打四個聲母", "ㄅㄓㄅㄐ", "不知不覺", "bu", "內建 35,303 筆萌典四字成語"),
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
    headline(im, t, "「綜」怎麼打？", "兩種讀音都行")
    for j, (note, label, key, c) in enumerate([
            ("ㄗㄨㄥˋ", "四聲，排第一", "four", AQUA),
            ("ㄗㄨㄥˉ", "一聲，也在同一頁", "one", GOLD)]):
        dt = t-(.25 if j == 0 else 2)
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
    text(im, "保留原有讀音，再補入 4,698 筆台灣讀音", 1598, 44, SOFT, alpha=enter(t-1))


def setup(im, t):
    text(im, "四步開始打字", 330, 118, x=77, align="left", stroke=0)
    text(im, "主程式內建台灣詞庫，另裝 RIME 外掛", 472, 47, AQUA, 80, align="left")
    change = (0, 1, 2, 3.25)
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
    else:
        at(im, device(SHOTS["step4"], 872), 540, 1056+22*(1-e))
        at(im, device(SHOTS["trial"], 872), 540, 1450+22*(1-e))


def ending(im, t):
    waves(im, t+1, 1300, .72)
    text(im, "七天，十輪實機微調", 465, 63, GOLD, alpha=enter(t))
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
    scenes = (opening, speech, dictation, keyboards, idioms, readings, setup)
    idx = sum(t >= v for v in CHAPTERS[1:-1])
    if t >= 45.5:
        ending(im, t-45.5)
    else:
        scenes[idx](im, t-CHAPTERS[idx])
    if not cover:
        progress(im, t)
    return im


def sheet(images, path):
    board = Image.new("RGB", (4*379+18, math.ceil(len(CHECKS)/4)*702+18), "#03070A")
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
    for t in (*CHECKS, 16.9, 17.8, 24.9, 25.4):
        frame(t)
    print(f"素材 {len(CUTS)} 張，字形與字級 {check_letter.cache_info().currsize} 組通過", flush=True)


def preview():
    folder = Path(tempfile.mkdtemp(prefix="tianyin-preview-"))
    print(folder, flush=True)
    frame(3.2, True).save(folder/"cover.png")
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
        if bar not in (0, 2, 5, 6, 7, 11, 12, 13, 14, 15, 20, 21, 22):
            for i, pos in enumerate(((.25, .875, 1.5), (.375, 1.25, 1.75))[bar % 2]):
                degree = ((1, 3, 2), (0, 2, 1), (3, 2, 0))[bar % 3][i]
                pluck(start+pos, chord[degree]+(12 if i == 1 else 0),
                      .056 if i == 0 else .046, .3*(-1)**i, .21)
    for start, notes in [(.5, [66, 69, 73, 76]), (27.25, [64, 68, 69, 73]),
                         (30.25, [69, 64, 66, 64])]:
        for i, n in enumerate(notes):
            tap(start+i*.25, .044)
            pluck(start+i*.25, n, .076, -.33+.22*i, .145)
    for at_time, n in [(5.75, 71), (6, 73), (7.5, 78),
                       (18.5, 69), (20, 73), (21.5, 76), (25.75, 76),
                       (32.5, 71), (33, 76), (36.25, 76), (38, 73), (41, 69),
                       (42, 73), (43, 76), (44.25, 78)]:
        tap(at_time, .047)
        pluck(at_time, n, .067, .16, .16)
    for pos, *_ in KEY_EVENTS:
        tap(22.5+pos, .083)
    for change in [4, 7.5, 11, 19, 22.5, 27, 36, 41, 45.5]:
        t = times(.6)
        breeze = texture(.6, 39)*np.exp(-((t-.42)/.12)**2)*np.clip((.6-t)*20, 0, 1)
        add(change-.45, breeze, .023, -.33)
        add(change-.415, breeze, .016, .48)
    # 人聲置中，開口前漸降伴奏。換氣時保留輕拍，整句說完才回到原音量。
    start = CHAPTERS[2]
    voice = dictation_audio()
    bed = mixdown[start*SR:start*SR+len(voice)]
    bed *= np.interp(np.arange(len(voice))/SR,
                     [0, .39, 1.71, 2.42, 3.38, 3.81, 5.13, 5.97],
                     [1, .24, .24, .39, .39, .24, .24, 1])[:, None]
    add(start, np.tanh(voice*2.1), .32)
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
        # 限制峰值位元率時，多執行緒的畫格排程會影響量化。單執行緒可在同機逐位元重建。
        "-c:v", "libx264", "-threads:v", "1", "-preset", "fast", "-crf", "16", "-profile:v", "high",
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
        frame(3.2, True).save(cover)
        compose(score)
        encode(video, score)
        verify(video)
        sheet(samples(video), board)
        for src in (video, cover, board):
            src.replace(OUT/src.name)
            print(OUT/src.name)


if __name__ == "__main__":
    main()
