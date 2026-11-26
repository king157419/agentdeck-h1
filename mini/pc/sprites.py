"""像素角色与素材：Clawd 小螃蟹、同族的 Codex / DeepSeek / 其他 agent，以及 CC0 瓦片。

Clawd 直接读 mini/assets/_private/clawd/svg/clawd-static-base.svg 的 15×16 格子（每个 rect 是 1 格），
素材缺失时用内置的同一份格子常量。所有角色都在逻辑像素格上画，由场景整数倍放大，不做模糊缩放。
"""

from functools import lru_cache
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageEnhance

ASSETS = Path(__file__).resolve().parents[1] / "assets"
CLAWD_SVG = ASSETS / "_private" / "clawd" / "svg" / "clawd-static-base.svg"

# Clawd 15×16 格子的内置副本（素材文件缺失时使用）：部件名 -> (x, y, w, h)
CLAWD_PARTS = {
    "torso": (2, 6, 11, 7), "left-arm": (0, 9, 2, 2), "right-arm": (13, 9, 2, 2),
    "outer-left-leg": (3, 13, 1, 2), "inner-left-leg": (5, 13, 1, 2),
    "inner-right-leg": (9, 13, 1, 2), "outer-right-leg": (11, 13, 1, 2),
    "left-eye": (4, 8, 1, 2), "right-eye": (10, 8, 1, 2),
}
DARK = "dark"  # 眼睛等“挖孔”颜色：彩屏是深褐，1 位屏是熄灭
HOLES = {DARK: "#3B2F2D", "bang": "#C0803E", "dots": "#8F7D70"}  # 都是 1 位屏里“熄灭”的孔


@lru_cache
def clawd_parts():
    """返回 (部件字典, 来源)。来源是 "svg" 或 "builtin"。"""
    try:
        text = CLAWD_SVG.read_text(encoding="utf-8")
        found = {name: tuple(int(v) for v in rest) for name, *rest in
                 re.findall(r'<rect id="([\w-]+)" x="(\d+)" y="(\d+)" width="(\d+)" height="(\d+)"', text)}
        if all(found.get(name) == box for name, box in CLAWD_PARTS.items()):
            return dict(found), "svg"
    except OSError:
        pass
    return dict(CLAWD_PARTS), "builtin"


def hex_rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, amount):
    """a 向 b 靠 amount（0..1），返回 #RRGGBB。"""
    ra, rb = hex_rgb(a), hex_rgb(b)
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * amount) for x, y in zip(ra, rb))


def shade(color, amount=0.16):
    return mix(color, "#3A2A28", amount)


def lift(color, amount=0.18):
    return mix(color, "#FFF4DE", amount)


# 同一家族：身体颜色沿用 cue_render.AGENT 的品牌色，Claude 用 Clawd 本色（略压饱和）。
BODY = {"claude": "#D98E74", "codex": "#7FAA95", "deepseek": "#8C99CC", "other": "#9A978F"}
EYE = "#3B2F2D"


class Pen:
    """在逻辑像素图上画矩形；1 位屏时所有颜色变成亮/灭。"""

    def __init__(self, image, tone=None):
        self.image = image
        self.mono = image.mode == "1"
        self.draw = ImageDraw.Draw(image)
        self.tone = tone  # 全息屏用：把颜色整体提亮

    def color(self, value):
        if self.mono:
            return 0 if value in HOLES or value == "off" else 255
        value = HOLES.get(value, value)
        return self.tone(value) if self.tone else value

    def rect(self, x, y, w, h, color):
        if w > 0 and h > 0:
            self.draw.rectangle((x, y, x + w - 1, y + h - 1), fill=self.color(color))

    def dot(self, x, y, color):
        self.rect(x, y, 1, 1, color)

    def line(self, x0, y0, x1, y1, color):
        self.draw.line((x0, y0, x1, y1), fill=self.color(color))

    def paste(self, sprite, x, y):
        """贴 RGBA 精灵。1 位屏按透明度二值化。"""
        if self.mono:
            mask = sprite.getchannel("A").point(lambda v: 255 if v > 100 else 0)
            self.image.paste(255, (x, y), mask)
        else:
            rgb = sprite.convert("RGB")
            if self.tone:
                rgb = rgb.point(lambda v: min(255, round(v * 1.18 + 8)))
            self.image.paste(rgb, (x, y), sprite.getchannel("A"))

    def glow(self, cx, cy, radius, color, strength=0.5, steps=4):
        """柔和光晕：同心椭圆分档叠加，像素风里看着像一圈一圈的暖光。"""
        if self.mono:
            return
        overlay = Image.new("L", self.image.size, 0)
        painter = ImageDraw.Draw(overlay)
        for i in range(steps):
            r = radius * (1 - i / steps)
            painter.ellipse((cx - r, cy - r * 0.8, cx + r, cy + r * 0.8),
                            fill=round(255 * strength * (i + 1) / steps))
        fill = Image.new("RGB", self.image.size, self.color(color))
        self.image.paste(fill, (0, 0), overlay)


def draw_agent(pen, kind, x, y, *, eyes="open", left="down", right="down", dy=0, squash=0,
               tint=None, shadow=None, tick=0):
    """画一个 15×16 的角色，(x, y) 是格子左上角，脚底在 y+15 行。

    kind: claude / codex / deepseek / other；eyes: open look_l look_r blink happy dizzy sleep wide；
    left/right: 手臂 down mid low up。tint 把身体向某色靠（出错时偏灰）。
    """
    parts, _ = clawd_parts()
    body = BODY.get(kind, BODY["other"])
    if tint:
        body = mix(body, *tint)
    dark = shade(body, .2)
    y += dy
    if shadow and dy == 0:
        pen.rect(x + 3, y + 15, 9, 1, shadow)
    tx, ty, tw, th = parts["torso"]
    # 腿
    for name in ("outer-left-leg", "inner-left-leg", "inner-right-leg", "outer-right-leg"):
        lx, ly, lw, lh = parts[name]
        pen.rect(x + lx, y + ly - (1 if dy < 0 else 0), lw, lh, dark if name.startswith("inner") else body)
    # 同族特征：Codex 小耳朵，DeepSeek 天线，其他一小撮毛
    if kind == "codex":
        pen.rect(x + 3, y + 4, 2, 2, body)
        pen.rect(x + 10, y + 4, 2, 2, body)
        pen.dot(x + 3, y + 4, dark)
        pen.dot(x + 11, y + 4, dark)
    elif kind == "deepseek":
        pen.rect(x + 7, y + 3, 1, 3, dark)
        tip = lift(body, .5) if (tick // 3) % 2 == 0 else lift(body, .25)
        pen.rect(x + 6, y + 2, 3, 1, tip)
        pen.dot(x + 7, y + 1, tip)
        pen.rect(x + 2, y + 6, 1, 1, lift(body, .15))
    elif kind == "other":
        pen.rect(x + 6, y + 5, 3, 1, body)
    # 躯干
    pen.rect(x + tx, y + ty + squash, tw, th - squash, body)
    pen.rect(x + tx, y + ty + th - 1, tw, 1, dark)
    pen.rect(x + tx, y + ty + squash, tw, 1, lift(body, .12))
    # 手臂
    for name, mode in (("left-arm", left), ("right-arm", right)):
        ax, ay, aw, ah = parts[name]
        if mode == "up":
            pen.rect(x + ax, y + 3, aw, 5, body)
        else:
            pen.rect(x + ax, y + ay + {"down": 0, "mid": -1, "low": 1}[mode] + squash, aw, ah, body)
    # 眼睛
    lx, ly, lw, lh = parts["left-eye"]
    rx = parts["right-eye"][0]
    ey = y + ly + squash
    if eyes in ("open", "look_l", "look_r"):
        shift = {"open": 0, "look_l": -1, "look_r": 1}[eyes]
        pen.rect(x + lx + shift, ey, lw, lh, DARK)
        pen.rect(x + rx + shift, ey, lw, lh, DARK)
    elif eyes == "wide":
        pen.rect(x + lx, ey - 1, lw, 3, DARK)
        pen.rect(x + rx, ey - 1, lw, 3, DARK)
    elif eyes == "blink":
        pen.rect(x + lx, ey + 1, lw, 1, DARK)
        pen.rect(x + rx, ey + 1, lw, 1, DARK)
    elif eyes == "happy":
        for cx in (lx, rx):
            pen.dot(x + cx - 1, ey + 1, DARK)
            pen.dot(x + cx, ey, DARK)
            pen.dot(x + cx + 1, ey + 1, DARK)
    elif eyes == "dizzy":
        for cx in (lx, rx):
            for px, py in ((-1, 0), (1, 0), (0, 1), (-1, 2), (1, 2)):
                pen.dot(x + cx + px, ey + py - 0, DARK)
    elif eyes == "sleep":
        pen.rect(x + lx - 1, ey + 1, 3, 1, DARK)
        pen.rect(x + rx - 1, ey + 1, 3, 1, DARK)


# ---- 小件：气泡、牌子、zZ、星星 ----

def sign(pen, x, y, color="#E3B567"):
    """举牌：牌子 7×7，中间一个“!”。(x, y) 是牌子左上角。"""
    pen.rect(x + 3, y + 7, 1, 3, "#8C6A52")
    pen.rect(x, y, 7, 7, "#F6E7C8")
    pen.rect(x, y, 7, 1, color)
    pen.rect(x, y + 6, 7, 1, color)
    pen.rect(x, y, 1, 7, color)
    pen.rect(x + 6, y, 1, 7, color)
    pen.rect(x + 3, y + 1, 1, 3, "bang")
    pen.dot(x + 3, y + 5, "bang")


def thought(pen, x, y, tick):
    """想事情的气泡：三个点一个个亮起。(x, y) 是气泡左上角，气泡 11×7。"""
    pen.rect(x + 1, y, 9, 7, "#F7F0E2")
    pen.rect(x, y + 1, 11, 5, "#F7F0E2")
    pen.dot(x + 2, y + 7, "#F7F0E2")
    pen.dot(x + 1, y + 9, "#F7F0E2")
    lit = (tick // 3) % 4
    for i in range(3):
        pen.rect(x + 2 + i * 3, y + 3, 2, 2, "dots" if i < lit else "#D9CDBA")


ZZ = ("111", "010", "100", "111")
ZZ_SMALL = ("11", "10", "01", "11")


def zzz(pen, x, y, tick, color="#B9B0C8"):
    """睡觉的 zZ：两个字母交替上飘。"""
    phase = tick % 16
    for index, rows in enumerate((ZZ_SMALL, ZZ)):
        shift = (phase + index * 8) % 16
        px, py = x + index * 4 + shift // 8, y - shift // 2 - index * 3
        if shift < 14:
            for r, row in enumerate(rows):
                for c, bit in enumerate(row):
                    if bit == "1":
                        pen.dot(px + c, py + r, color)


def sparkle(pen, x, y, color, size=1):
    pen.dot(x, y, color)
    if size > 0:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pen.dot(x + dx, y + dy, color)


CLOUD = ("....XXX......", "..XXXXXXX....", ".XXXXXXXXXXX.", "XXXXXXXXXXXXX",
         "XXXXXXXXXXXXX", ".XXXXXXXXXXX.")


def cloud(pen, x, y, color="#B9B4C4", light="#D6D1DC"):
    """小云朵，13×6，上半部亮一点。"""
    for r, row in enumerate(CLOUD):
        for c, ch in enumerate(row):
            if ch == "X":
                pen.dot(x + c, y + r, light if r < 2 and 2 < c < 9 else color)


# ---- 素材：CC0 瓦片 ----

def soften(image, color=0.72, warm="#F3DFC4", mix_amount=0.22):
    """把鲜艳素材压成柔和低对比：降饱和，再向暖奶油色靠一点（保留透明度）。"""
    alpha = image.getchannel("A")
    rgb = ImageEnhance.Color(image.convert("RGB")).enhance(color)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, hex_rgb(warm)), mix_amount)
    rgb.putalpha(alpha)
    return rgb


@lru_cache
def sheet(name):
    path = {"town": ASSETS / "cc0" / "kenney-tiny-town" / "Tilemap" / "tilemap_packed.png",
            "1bit": ASSETS / "cc0" / "kenney-1bit" / "Tilesheet" / "monochrome-transparent_packed.png",
            "plant": ASSETS / "cc0" / "oga-plant-growing" / "plant.png",
            "shore": ASSETS / "cc0" / "oga-shoreline" / "cc0waveanimtiles16x16.png"}[name]
    return Image.open(path).convert("RGBA")


@lru_cache
def tile(name, col, row, soft=True):
    """从 16 px 瓦片表取一块；彩色瓦片默认压成柔和色。"""
    image = sheet(name).crop((col * 16, row * 16, col * 16 + 16, row * 16 + 16))
    return soften(image) if soft and name == "town" else image


@lru_cache
def tile_mask(col, row):
    """Kenney 1-bit 瓦片的亮部（二值遮罩）。"""
    return sheet("1bit").crop((col * 16, row * 16, col * 16 + 16, row * 16 + 16)).getchannel("A")


def tinted_tile(col, row, color):
    """把 1-bit 瓦片染成某个柔和色（彩屏用）。"""
    image = Image.new("RGBA", (16, 16), hex_rgb(color) + (0,))
    image.putalpha(tile_mask(col, row).point(lambda v: 255 if v > 100 else 0))
    return image


STALK_LIGHT, STALK_DARK = "#97B88D", "#6E9473"


@lru_cache
def stalk(index, light=STALK_LIGHT, dark=STALK_DARK):
    """oga-plant-growing 第 index 帧（共 18 帧，由矮到高），重新上色成柔和鼠尾草绿。
    返回 (精灵, 茎底中心列)。"""
    frame = sheet("plant").crop((index * 26, 0, index * 26 + 26, 32))
    box = frame.getchannel("A").getbbox()
    frame = frame.crop(box)
    recolored = Image.new("RGBA", frame.size)
    source, target = frame.load(), recolored.load()
    light_rgb, dark_rgb = hex_rgb(light), hex_rgb(dark)
    for yy in range(frame.height):
        for xx in range(frame.width):
            r, g, b, a = source[xx, yy]
            if a:
                target[xx, yy] = (light_rgb if g > 150 else dark_rgb) + (255,)
    bottom = [xx for xx in range(frame.width) if source[xx, frame.height - 1][3]]
    return recolored, sum(bottom) // len(bottom)


@lru_cache
def foam(index):
    """oga-shoreline 的“BASE”行 8 帧（海浪退进退出）。沙=褐、泡沫=白、海水=品红。"""
    return sheet("shore").crop((1 + 17 * (index % 8), 9, 17 + 17 * (index % 8), 25)).convert("RGB")
