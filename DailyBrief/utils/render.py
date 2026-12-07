"""把一天的资料画成一张长图。只用 Pillow；字体用 gsuid_core 自带的 MiSans。

配色是粉、蓝、紫的泡泡主题：背景渐变、柔光、泡泡和星点全部由代码画出，不带外部素材。
"""

from __future__ import annotations

import calendar
import io
import os
import random
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .calendar_info import DayInfo

try:  # 在 gscore 里用核心字体；本地测试时用环境变量指定的字体
    from gsuid_core.utils.fonts.fonts import core_font as _core_font
except Exception:  # noqa: BLE001
    _core_font = None

RGB = Tuple[int, int, int]

W = 1080
PAD = 40  # 卡片离画布左右边
CW = W - PAD * 2  # 整行卡片宽
IN = 34  # 卡片内边距
GAP = 26  # 卡片之间
HALF = (CW - GAP) // 2  # 并排卡片宽

# 头图槽位（左上角）
SLOT_W, SLOT_H = 400, 480

CARD: RGB = (255, 252, 254)
TEXT: RGB = (66, 46, 80)
SUB: RGB = (140, 122, 152)
LINE: RGB = (240, 228, 240)

ACCENT: Dict[str, RGB] = {
    "date": (228, 108, 158),
    "moyu": (146, 112, 222),
    "60s": (234, 104, 146),
    "ai": (130, 104, 228),
    "it": (74, 146, 226),
    "games": (88, 160, 214),
}

# 背景渐变：粉 → 淡紫 → 淡蓝 → 粉
BG_STOPS: List[Tuple[float, RGB]] = [
    (0.00, (252, 224, 238)),
    (0.30, (234, 222, 250)),
    (0.65, (218, 232, 252)),
    (1.00, (248, 226, 242)),
]


@dataclass
class BriefData:
    title: str
    subtitle: str
    day: DayInfo
    news: List[str] = field(default_factory=list)
    tip: str = ""
    ai: List[Tuple[str, str]] = field(default_factory=list)
    it: List[str] = field(default_factory=list)
    games: List[Tuple[str, str, Optional[bytes]]] = field(default_factory=list)
    header: Optional[Path] = None
    sources: str = "60s API · 橘鸦AI早报 · IT之家 · Steam"
    notes: List[str] = field(default_factory=list)
    slot_label: str = ""  # 没有头图时槽位里写的字（预览用）
    header_focus: float = 0.35  # 头图裁切取景高度 0~1


# ---------------------------------------------------------------- 基础工具

_font_cache: Dict[Tuple[int, int], ImageFont.FreeTypeFont] = {}


def font(size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
    key = (size, weight)
    if key in _font_cache:
        return _font_cache[key]
    if _core_font is not None:
        f = _core_font(size, weight)
    else:
        f = ImageFont.truetype(os.environ.get("DAILYBRIEF_FONT", "MiSansVF.ttf"), size)
        try:
            f.set_variation_by_axes([float(weight)])
        except Exception:  # noqa: BLE001
            pass
    _font_cache[key] = f
    return f


_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]")
_NO_HEAD = set("，。、；：！？）》」』】”’,.;:!?)%…·")


def clean(s: str) -> str:
    return _EMOJI.sub("", s).strip()


def _tokens(text: str) -> List[str]:
    # 连续的英文数字算一个词，其余逐字
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9.+\-_/%]*|\s+|.", text)


def wrap(text: str, f: ImageFont.FreeTypeFont, width: int) -> List[str]:
    lines: List[str] = []
    cur = ""
    for tk in _tokens(clean(text)):
        if not cur and tk.isspace():
            continue
        trial = cur + tk
        if f.getlength(trial) <= width or not cur:
            cur = trial
            continue
        if tk[0] in _NO_HEAD and f.getlength(trial) <= width + f.size:  # 标点不放行首
            cur = trial
            continue
        if f.getlength(tk) > width:  # 超长英文串按字拆
            for ch in tk:
                if f.getlength(cur + ch) > width and cur:
                    lines.append(cur.rstrip())
                    cur = ch
                else:
                    cur += ch
            continue
        lines.append(cur.rstrip())
        cur = tk.lstrip()
    if cur.strip():
        lines.append(cur.rstrip())
    return lines


def ellipsis(text: str, f: ImageFont.FreeTypeFont, width: int) -> str:
    text = clean(text)
    if f.getlength(text) <= width:
        return text
    while text and f.getlength(text + "…") > width:
        text = text[:-1]
    return text + "…"


def tint(c: RGB, k: float) -> RGB:
    """往白色混：k=0 原色，k=1 白色。"""
    return tuple(int(v + (255 - v) * k) for v in c)  # type: ignore[return-value]


def mix(a: RGB, b: RGB, t: float) -> RGB:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def rounded_mask(size: Tuple[int, int], r: int, value: int = 255) -> Image.Image:
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), r, fill=value)
    return m


def cover_crop(img: Image.Image, size: Tuple[int, int], focus_y: float = 0.5) -> Image.Image:
    tw, th = size
    scale = max(tw / img.width, th / img.height)
    nw, nh = max(tw, round(img.width * scale)), max(th, round(img.height * scale))
    img = img.resize((nw, nh), Image.LANCZOS)
    x = (nw - tw) // 2
    y = int((nh - th) * focus_y)
    return img.crop((x, y, x + tw, y + th))


# ---------------------------------------------------------------- 背景

def _gradient(h: int) -> Image.Image:
    col = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        for (t0, c0), (t1, c1) in zip(BG_STOPS, BG_STOPS[1:], strict=False):
            if t0 <= t <= t1:
                col.putpixel((0, y), mix(c0, c1, (t - t0) / (t1 - t0)))
                break
    return col.resize((W, h))


def _star(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    """四角星。"""
    k = r * 0.28
    pts = [(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
           (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)]
    d.polygon(pts, fill=fill)


def _bubble(layer: Image.Image, cx: int, cy: int, r: int, hue: RGB) -> None:
    d = ImageDraw.Draw(layer)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=hue + (34,), outline=(255, 255, 255, 170), width=max(2, r // 18))
    # 内侧一圈彩色反光
    rr = int(r * 0.84)
    d.arc((cx - rr, cy - rr, cx + rr, cy + rr), 200, 320, fill=tint(hue, 0.2) + (120,), width=max(2, r // 14))
    # 左上高光
    hr = max(3, r // 4)
    hx, hy = cx - int(r * 0.42), cy - int(r * 0.42)
    d.ellipse((hx - hr, hy - hr // 2, hx + hr, hy + hr // 2), fill=(255, 255, 255, 190))


def background(h: int, seed: int) -> Image.Image:
    rnd = random.Random(seed)
    base = _gradient(h).convert("RGBA")

    # 柔光色块
    glow = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    palette = [(255, 182, 214), (190, 170, 250), (170, 208, 255), (255, 200, 230)]
    y = -200
    while y < h + 200:
        for _ in range(2):
            cx = rnd.choice([rnd.randint(-120, 260), rnd.randint(820, 1200)])
            r = rnd.randint(260, 420)
            c = rnd.choice(palette)
            gd.ellipse((cx - r, y - r, cx + r, y + r), fill=c + (110,))
        y += rnd.randint(520, 760)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    base = Image.alpha_composite(base, glow)

    # 泡泡
    bub = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    hues = [(255, 170, 210), (180, 160, 255), (150, 200, 255)]
    for _ in range(max(10, h // 260)):
        r = rnd.choice([rnd.randint(14, 34), rnd.randint(36, 80)])
        cx = rnd.choice([rnd.randint(4, 46), rnd.randint(W - 46, W - 4), rnd.randint(0, W)])
        cy = rnd.randint(0, h)
        _bubble(bub, cx, cy, r, rnd.choice(hues))
    base = Image.alpha_composite(base, bub)

    # 星点
    st = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    for _ in range(h // 90):
        cx, cy = rnd.randint(0, W), rnd.randint(0, h)
        if rnd.random() < 0.35:
            _star(sd, cx, cy, rnd.randint(7, 14), (255, 255, 255, 220))
        else:
            r = rnd.randint(2, 4)
            sd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, rnd.randint(140, 230)))
    base = Image.alpha_composite(base, st)
    return base.convert("RGB")


# ---------------------------------------------------------------- 卡片

class Card:
    """在一张够高的画布上从上往下画，最后裁到实际高度。"""

    def __init__(self, accent: RGB, width: int = CW, max_h: int = 6000):
        self.accent = accent
        self.w = width
        self.img = Image.new("RGB", (width, max_h), CARD)
        self.d = ImageDraw.Draw(self.img)
        self.y = IN

    def header(self, title: str, meta: str = "") -> None:
        a = self.accent
        d = self.d
        # 标题前的小泡泡
        d.ellipse((IN, self.y + 6, IN + 30, self.y + 36), fill=tint(a, 0.75))
        d.ellipse((IN + 7, self.y + 13, IN + 23, self.y + 29), fill=a)
        d.ellipse((IN + 9, self.y + 14, IN + 15, self.y + 19), fill=(255, 255, 255))
        d.text((IN + 44, self.y + 21), title, font=font(34, 700), fill=TEXT, anchor="lm")
        if meta:
            d.text((self.w - IN, self.y + 21), meta, font=font(21, 400), fill=SUB, anchor="rm")
        self.y += 42 + 22

    def text_block(self, text: str, size: int, color: RGB, x: int, width: int, lh: int, weight: int = 400) -> None:
        f = font(size, weight)
        for ln in wrap(text, f, width):
            self.d.text((x, self.y), ln, font=f, fill=color)
            self.y += lh

    def numbered(self, items: Sequence[str], size: int = 27, lh: int = 40, gap: int = 16, filled: bool = True) -> None:
        a = self.accent
        f = font(size, 400)
        nf = font(20, 700)
        tx = IN + 52
        for i, it in enumerate(items, 1):
            cy = self.y + lh // 2 - 1
            if filled:
                self.d.ellipse((IN, cy - 17, IN + 34, cy + 17), fill=tint(a, 0.86))
                self.d.text((IN + 17, cy), str(i), font=nf, fill=a, anchor="mm")
            else:
                self.d.text((IN + 17, cy), f"{i:02d}", font=font(24, 700), fill=tint(a, 0.2), anchor="mm")
            for ln in wrap(it, f, self.w - IN - tx):
                self.d.text((tx, self.y + (lh - size) // 2 - 3), ln, font=f, fill=TEXT)
                self.y += lh
            self.y += gap
        self.y -= gap

    def pill(self, x: int, y: int, text: str, fg: RGB, bg: RGB, size: int = 21, h: int = 38) -> int:
        f = font(size, 600)
        w = int(f.getlength(text)) + 26
        self.d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=bg)
        self.d.text((x + w // 2, y + h // 2), text, font=f, fill=fg, anchor="mm")
        return x + w

    def pills(self, tags: Sequence[Tuple[str, RGB, RGB]], gap: int = 10, h: int = 38) -> None:
        """一排放不下就换行。"""
        x = IN
        for t, fg, bg in tags:
            w = int(font(21, 600).getlength(t)) + 26
            if x > IN and x + w > self.w - IN:
                x = IN
                self.y += h + gap
            x = self.pill(x, self.y, t, fg, bg, h=h) + gap
        self.y += h

    def done(self, min_h: int = 0) -> Image.Image:
        return self.img.crop((0, 0, self.w, max(min_h, self.y + IN)))


def card_date(data: BriefData) -> Card:
    di = data.day
    c = Card(ACCENT["date"], HALF)
    a = c.accent
    d = c.d
    top = c.y
    big = font(118, 700)
    num = f"{di.day.day:02d}"
    d.text((IN - 4, top - 18), num, font=big, fill=a)
    x = IN + int(big.getlength(num)) + 18
    d.text((x, top + 8), f"{di.day.month}月", font=font(34, 700), fill=TEXT)
    d.text((x, top + 54), di.weekday, font=font(26, 600), fill=SUB)
    d.text((x, top + 92), f"{di.day.year} · {di.day.strftime('%b').upper()}", font=font(19, 600), fill=tint(a, 0.3))
    c.y = top + 136
    d.line((IN, c.y, c.w - IN, c.y), fill=LINE, width=2)
    c.y += 20
    d.text((IN, c.y), f"农历 {di.lunar_text}", font=font(26, 600), fill=TEXT)
    c.y += 40
    d.text((IN, c.y), f"{di.zodiac}年 · 第 {di.iso_week} 周", font=font(22, 400), fill=SUB)
    c.y += 44
    _mini_month(c, di)
    c.y += 18
    tags: List[Tuple[str, RGB, RGB]] = []
    if di.holiday_badge:
        tags.append((di.holiday_badge, (255, 255, 255), a))
    for fe in di.festivals[:2]:
        tags.append((fe, a, tint(a, 0.86)))
    blue = ACCENT["it"]
    if di.term_today:
        tags.append((f"今日{di.term_today}", (255, 255, 255), blue))
    tags.append((f"距{di.next_term[0]} {di.next_term[1]} 天", blue, tint(blue, 0.86)))
    c.pills(tags)
    return c


def _mini_month(c: Card, di: DayInfo) -> None:
    """当月小月历，今天画实心圆，周末淡一点。"""
    a = c.accent
    d = c.d
    cw = (c.w - IN * 2) / 7
    rh = 36
    hf = font(18, 600)
    nf = font(20, 500)
    for i, wd in enumerate("一二三四五六日"):
        d.text((IN + cw * i + cw / 2, c.y + 12), wd, font=hf, fill=tint(a, 0.25) if i >= 5 else SUB, anchor="mm")
    c.y += 32
    first = di.day.replace(day=1)
    lead = first.weekday()
    days = calendar.monthrange(di.day.year, di.day.month)[1]
    for n in range(1, days + 1):
        idx = lead + n - 1
        row, col = divmod(idx, 7)
        cx = IN + cw * col + cw / 2
        cy = c.y + row * rh + rh / 2
        if n == di.day.day:
            d.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=a)
            d.text((cx, cy), str(n), font=font(20, 700), fill=(255, 255, 255), anchor="mm")
        else:
            color = tint(a, 0.3) if col >= 5 else (TEXT if n > di.day.day else tint(TEXT, 0.55))
            d.text((cx, cy), str(n), font=nf, fill=color, anchor="mm")
    c.y += ((lead + days + 6) // 7) * rh


def card_moyu(data: BriefData) -> Card:
    di = data.day
    c = Card(ACCENT["moyu"], HALF)
    a = c.accent
    d = c.d
    c.header("摸鱼日历")
    lab = font(22, 600)
    num = font(20, 600)
    bx0, bx1 = IN + 60, c.w - IN - 62
    for name, passed, total in di.progress:
        pct = passed / total
        cy = c.y + 12
        d.text((IN, cy), name, font=lab, fill=TEXT, anchor="lm")
        d.rounded_rectangle((bx0, cy - 7, bx1, cy + 7), 7, fill=tint(a, 0.86))
        d.rounded_rectangle((bx0, cy - 7, bx0 + max(14, int((bx1 - bx0) * pct)), cy + 7), 7, fill=a)
        d.text((c.w - IN, cy), f"{round(pct * 100)}%", font=num, fill=SUB, anchor="rm")
        c.y += 38
    c.y += 10
    cols = 2
    gw = (c.w - IN * 2 - 14) // cols
    gh = 84
    deep = mix(a, TEXT, 0.35)
    for i, (name, days) in enumerate(di.countdowns[:6]):
        r, k = divmod(i, cols)
        x = IN + k * (gw + 14)
        y = c.y + r * (gh + 14)
        d.rounded_rectangle((x, y, x + gw, y + gh), 18, fill=tint(a, 0.9))
        d.text((x + 18, y + 24), f"距{name}", font=font(20, 600), fill=deep, anchor="lm")
        nf = font(38, 700)
        d.text((x + 18, y + 60), str(days), font=nf, fill=a, anchor="lm")
        d.text((x + 18 + nf.getlength(str(days)) + 6, y + 64), "天", font=font(19, 600), fill=deep, anchor="lm")
    rows = (min(6, len(di.countdowns)) + cols - 1) // cols
    c.y += rows * (gh + 14) - 14
    return c


def card_list(key: str, title: str, meta: str, items: Sequence[str], filled: bool = True) -> Image.Image:
    c = Card(ACCENT[key])
    c.header(title, meta)
    c.numbered(items, filled=filled)
    return c.done()


def card_ai(items: Sequence[Tuple[str, str]], meta: str) -> Image.Image:
    c = Card(ACCENT["ai"])
    a = c.accent
    d = c.d
    c.header("AI 资讯", meta)
    f = font(27, 400)
    last = None
    first = True
    for cat, text in items:
        if cat and cat != last:
            if not first:
                c.y += 10
            c.pill(IN, c.y, cat, a, tint(a, 0.88), size=21, h=36)
            c.y += 50
            last = cat
        first = False
        d.ellipse((IN + 4, c.y + 15, IN + 14, c.y + 25), fill=tint(a, 0.35))
        for ln in wrap(text, f, c.w - IN * 2 - 28):
            d.text((IN + 28, c.y), ln, font=f, fill=TEXT)
            c.y += 40
        c.y += 12
    c.y -= 12
    return c.done()


def card_games(games: Sequence[Tuple[str, str, Optional[bytes]]]) -> Image.Image:
    c = Card(ACCENT["games"])
    a = c.accent
    d = c.d
    c.header("新游戏资讯", "Steam 热门即将推出")
    cols = 2
    gap = 24
    gw = (c.w - IN * 2 - gap) // cols
    gh = round(gw * 215 / 460)
    for i, (name, released, cover) in enumerate(games):
        r, k = divmod(i, cols)
        x = IN + k * (gw + gap)
        y = c.y + r * (gh + 108)
        pic = None
        if cover:
            try:
                pic = cover_crop(Image.open(io.BytesIO(cover)).convert("RGB"), (gw, gh))
            except Exception:  # noqa: BLE001
                pic = None
        if pic is None:
            pic = Image.new("RGB", (gw, gh), tint(a, 0.85))
            ImageDraw.Draw(pic).text((gw // 2, gh // 2), "暂无封面", font=font(26, 600), fill=a, anchor="mm")
        c.img.paste(pic, (x, y), rounded_mask((gw, gh), 16))
        d.text((x + 4, y + gh + 16), ellipsis(name, font(26, 700), gw - 8), font=font(26, 700), fill=TEXT)
        rel = released
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", released):
            rel = f"{int(released[5:7])}月{int(released[8:10])}日 发售"
        c.pill(x + 2, y + gh + 56, rel, a, tint(a, 0.88), size=19, h=32)
    rows = (len(games) + cols - 1) // cols
    c.y += rows * (gh + 108) - 24
    return c.done()


def card_note(text: str) -> Image.Image:
    c = Card(SUB)
    c.text_block(text, 22, SUB, IN, c.w - IN * 2, 34)
    c.y -= 4
    return c.done()


# ---------------------------------------------------------------- 头部：左上角头图 + 右侧标题

def _slot_image(data: BriefData) -> Image.Image:
    if data.header and data.header.exists():
        try:
            return cover_crop(Image.open(data.header).convert("RGB"), (SLOT_W, SLOT_H), focus_y=data.header_focus)
        except Exception:  # noqa: BLE001
            pass
    # 没头图：泡泡渐变占位
    img = Image.new("RGB", (SLOT_W, SLOT_H))
    top, bot = (246, 190, 220), (180, 196, 250)
    for y in range(SLOT_H):
        ImageDraw.Draw(img).line((0, y, SLOT_W, y), fill=mix(top, bot, y / SLOT_H))
    layer = Image.new("RGBA", (SLOT_W, SLOT_H), (0, 0, 0, 0))
    for cx, cy, r in ((300, 110, 70), (110, 330, 96), (320, 380, 40), (90, 90, 28)):
        _bubble(layer, cx, cy, r, (255, 255, 255))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    if data.slot_label:
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((14, 14, SLOT_W - 15, SLOT_H - 15), 22, outline=(255, 255, 255), width=3)
        d.text((SLOT_W // 2, SLOT_H // 2 - 20), data.slot_label, font=font(34, 700), fill=(255, 255, 255), anchor="mm")
        d.text((SLOT_W // 2, SLOT_H // 2 + 26), f"{SLOT_W}×{SLOT_H}，自动裁切", font=font(22, 500),
               fill=(255, 255, 255), anchor="mm")
    return img


def draw_head(canvas: Image.Image, data: BriefData, y0: int) -> int:
    """画在 canvas 上，返回下一块的起始 y。"""
    x0 = PAD
    # 头图：白边 + 阴影
    frame = 10
    fw, fh = SLOT_W + frame * 2, SLOT_H + frame * 2
    _paste_shadow(canvas, x0, y0, fw, fh, 30, blur=22, alpha=60)
    canvas.paste(CARD, (x0, y0), rounded_mask((fw, fh), 30))
    canvas.paste(_slot_image(data), (x0 + frame, y0 + frame), rounded_mask((SLOT_W, SLOT_H), 22))

    d = ImageDraw.Draw(canvas)
    rx = x0 + fw + 40
    rw = W - PAD - rx
    di = data.day
    y = y0 + 30
    if data.subtitle:
        d.text((rx + 2, y), "  ".join(data.subtitle.upper()), font=font(20, 600), fill=ACCENT["moyu"])
        y += 44
    tf = font(84, 700)
    title = ellipsis(data.title, tf, rw)
    tw = int(tf.getlength(title))
    # 记号笔式的底色
    d.rounded_rectangle((rx - 4, y + 62, rx + tw + 8, y + 92), 14, fill=tint(ACCENT["date"], 0.7))
    d.text((rx, y), title, font=tf, fill=TEXT)
    y += 122
    d.text((rx + 2, y), f"{di.day.year}.{di.day.month:02d}.{di.day.day:02d}  {di.weekday}", font=font(28, 700),
           fill=TEXT)
    y += 52
    # 一句话
    if data.tip:
        qf = font(23, 400)
        lines = wrap(data.tip, qf, rw - 64)[:4]
        bh = 34 * len(lines) + 40
        box = Image.new("RGBA", (rw, bh), (0, 0, 0, 0))
        ImageDraw.Draw(box).rounded_rectangle((0, 0, rw - 1, bh - 1), 22, fill=(255, 255, 255, 170))
        canvas.paste(box, (rx, y), box)
        d.text((rx + 18, y + 6), "“", font=font(52, 700), fill=tint(ACCENT["date"], 0.35))
        ty = y + 20
        for ln in lines:
            d.text((rx + 48, ty), ln, font=qf, fill=SUB)
            ty += 34
        y += bh
    # 右下角几颗泡泡和星星点缀
    deco = Image.new("RGBA", (rw, 120), (0, 0, 0, 0))
    _bubble(deco, rw - 60, 60, 38, (190, 170, 255))
    _bubble(deco, rw - 130, 86, 20, (255, 170, 210))
    _star(ImageDraw.Draw(deco), rw - 190, 40, 12, (255, 255, 255, 230))
    by = max(y + 6, y0 + fh - 120)
    canvas.paste(deco, (rx, by), deco)
    return y0 + fh + GAP + 6


# ---------------------------------------------------------------- 组装

def _shadow_mask(w: int, h: int, r: int, blur: int = 14, alpha: int = 46) -> Tuple[Image.Image, int]:
    """返回 (阴影蒙版, 外扩边距)。边距取模糊半径的三倍，阴影边缘才不会被切成方框。"""
    pad = blur * 3
    sh = Image.new("L", (w + pad * 2, h + pad * 2), 0)
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 4, pad + w, pad + 4 + h), r, fill=alpha)
    return sh.filter(ImageFilter.GaussianBlur(blur)), pad


def _paste_shadow(canvas: Image.Image, x: int, y: int, w: int, h: int, r: int, blur: int = 14, alpha: int = 46):
    mask, pad = _shadow_mask(w, h, r, blur, alpha)
    canvas.paste((150, 110, 170), (x - pad, y - pad), mask)


def _paste_card(canvas: Image.Image, card: Image.Image, x: int, y: int) -> None:
    _paste_shadow(canvas, x, y, card.width, card.height, 28)
    canvas.paste(card, (x, y), rounded_mask(card.size, 28))


def render(data: BriefData) -> bytes:
    left = card_date(data)
    right = card_moyu(data)
    pair_h = max(left.y, right.y) + IN
    pair = (left.done(pair_h), right.done(pair_h))

    blocks: List[Image.Image] = []
    if data.news:
        blocks.append(card_list("60s", "60 秒看世界", "每天 60 秒读懂世界", data.news))
    if data.ai:
        blocks.append(card_ai(data.ai, "橘鸦 AI 早报"))
    if data.it:
        blocks.append(card_list("it", "IT 资讯", "IT 之家热榜", data.it, filled=False))
    if data.games:
        blocks.append(card_games(data.games))
    if data.notes:
        blocks.append(card_note("；".join(data.notes)))

    head_top = 44
    head_h = SLOT_H + 20 + GAP + 6
    foot_h = 110
    total = head_top + head_h + pair_h + GAP + sum(b.height + GAP for b in blocks) - GAP + foot_h
    seed = int(data.day.day.strftime("%Y%m%d"))
    canvas = background(total, seed)

    y = draw_head(canvas, data, head_top)
    _paste_card(canvas, pair[0], PAD, y)
    _paste_card(canvas, pair[1], PAD + HALF + GAP, y)
    y += pair_h + GAP
    for b in blocks:
        _paste_card(canvas, b, PAD, y)
        y += b.height + GAP

    d = ImageDraw.Draw(canvas)
    d.text((W // 2, total - 70), f"数据来源：{data.sources}", font=font(20, 400), fill=SUB, anchor="mm")
    d.text(
        (W // 2, total - 40),
        f"生成于 {datetime.now().strftime('%Y-%m-%d %H:%M')} · {data.title}",
        font=font(18, 400),
        fill=mix(SUB, (255, 255, 255), 0.25),
        anchor="mm",
    )
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=90, optimize=True, progressive=True)
    return out.getvalue()


