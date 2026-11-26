"""Cue Mini 的氛围画面：所有 agent 合成一幅画（海边小院），不是一人一盆。

画里的东西各管一种状态：
- 盆栽：正在干活的会话。一盆植物，每个干活的会话是其中一枝，干得越久长得越高；出错的那枝发黄耷拉，头顶飘一朵下雨的云。
- 漂流瓶：等你确认的会话。每个是一只被浪推上岸的瓶子，带一圈暖光。
- 新土：做完和歇着的会话。做完的在土里开一朵花，歇着的是一小堆新翻的土（种子埋着，等下一个任务）。
- 小螃蟹（Clawd）是画里唯一的角色，跑去最要紧的地方：等你时守在瓶子边举牌，出错时抬头看乌云，
  干活时在盆栽边来回走，做完在花旁边蹦，全歇着就睡觉。
- 哪个会话属于哪个 agent 只用颜色暗示：枝头花苞、瓶塞、花心是该 agent 的颜色（Claude 橙、Codex 绿、DeepSeek 蓝）。
- 屏幕最下面一行字只说最要紧的一件事。

全部是 (state, t) 的纯函数。彩屏在 120×120（竖屏 120×160）的逻辑像素格上画，再整数倍放大 2×；
1 位屏（mono / glass / nano）直接按原生像素画同一幅画的线稿版。
背景：彩色 IPS 用暖色天空和沙滩；全息棱镜里黑色就是透明，只画发光的物件。
"""

from dataclasses import dataclass
from math import cos, log2, pi, sin

from PIL import Image

import cue_render as R
from cue_brief import brief_request
from cue_state import Session
from sprites import BODY, Pen, cloud, draw_agent, foam, hex_rgb, lift, mix, sign, sparkle, zzz

SCENES = ("shore",)
LOOKS = SCENES + ("panel",)
DEFAULT_SCENE = "shore"
NAMES = {"claude": "Claude", "codex": "Codex", "deepseek": "DeepSeek", "other": "Agent"}
NEAREST = Image.Resampling.NEAREST
MAX_BRANCHES, MAX_BOTTLES, MAX_BED = 4, 3, 4


def scenes_for(variant):
    return LOOKS


def tick(t):
    """8 fps 的动画拍子。"""
    return int(t * 8 + 1e-6)


@dataclass(frozen=True)
class Actor:
    session: object
    kind: str
    status: str
    index: int


def actors(state):
    """按会话原顺序；等你确认的那个会话记成 ASK。"""
    asking = state.pending.session_id if state.pending else None
    out = []
    for index, s in enumerate(state.sessions):
        status = "ASK" if s.id == asking else s.status
        out.append(Actor(s, s.agent if s.agent in NAMES else "other", status, index))
    return out


def groups(acts):
    """把会话分到画里的三样东西上（各有上限，超出的不画，但下面那行字照样会说）。"""
    branches = [a for a in acts if a.status in ("RUN", "ERR")][:MAX_BRANCHES]
    bottles = [a for a in acts if a.status == "ASK"][:MAX_BOTTLES]
    bed = ([a for a in acts if a.status == "DONE"] + [a for a in acts if a.status == "IDLE"])[:MAX_BED]
    return branches, bottles, bed


def focus(acts):
    """小螃蟹去哪：最要紧的那个状态。"""
    return min((a.status for a in acts), key=lambda s: R.PRIORITY[s], default="IDLE")


def tint(kind):
    return BODY.get(kind, BODY["other"])


# ---------------- 舞台 ----------------

SKY_TOP, SKY_BOTTOM = "#F8E6CC", "#F3CDB5"
SEA_TOP, SEA_BOTTOM = "#B1D0CD", "#7BA6B4"
SAND, SAND_DARK, SAND_WET = "#E8D3AA", "#D9BE91", "#DCC49B"
SOIL, SOIL_LIGHT, SOIL_DARK = "#8A6A55", "#A2826A", "#6F5444"
GLOW = "#F6D79B"


class Stage:
    def __init__(self, variant, dark_bg):
        self.round = variant["shape"] == "round"
        self.w, self.h = variant["width"] // 2, variant["height"] // 2
        self.dark = dark_bg
        self.floor = 97 if self.round else self.h - 17
        self.base = self.floor - 5            # 物件落脚的那一行
        self.shore = self.base - 30           # 浪花带顶
        self.horizon = self.shore - (38 if self.h > 130 else 36)
        self.left = 13 if self.round else 5
        self.right = self.w - (13 if self.round else 5)
        self.img = Image.new("RGB", (self.w, self.h), "#000000")
        self.pen = Pen(self.img, tone=R.brighter if dark_bg else None)

    def bands(self, y0, y1, top, bottom, steps):
        if self.dark:
            return
        for i in range(steps):
            a, b = y0 + (y1 - y0) * i // steps, y0 + (y1 - y0) * (i + 1) // steps
            self.pen.rect(0, a, self.w, b - a, mix(top, bottom, i / max(1, steps - 1)))


def pseudo(seed):
    return (seed * 1103515245 + 12345) & 0x7FFFFFFF


def backdrop(st, k):
    """天、海、浪花、沙滩。"""
    pen, w = st.pen, st.w
    hz, shore = st.horizon, st.shore
    if st.dark:
        for row, y in enumerate(range(hz + 6, shore, 9)):
            shift = (k // 2) * (1 if row % 2 else -1)
            for x in range(-18, w + 18, 26):
                pen.rect(x + (row * 9 + shift) % 26, y, 5, 1, "#78A3B1")
        for x in range(0, w, 2):
            pen.dot(x, shore + 12 + round(sin(x / 6 + k / 3) * 1.4), "#C9B48E")
        return
    st.bands(0, hz, SKY_TOP, SKY_BOTTOM, max(3, hz // 9))
    st.bands(hz, shore + 8, SEA_TOP, SEA_BOTTOM, 6)
    # 太阳半落在海平线上，水面一条碎金
    sx = w - 30
    pen.rect(sx, hz - 9, 15, 9, "#F8DAAA")
    pen.rect(sx + 2, hz - 11, 11, 3, "#F8DAAA")
    pen.rect(sx + 4, hz - 9, 7, 8, "#FBE8C4")
    for i in range(4):
        pen.rect(sx + 2 + (i * 5 + k // 3) % 12 - 2, hz + 3 + i * 6, 8 - i * 2, 1, "#F2DDB8")
    for base_x, y, cw in ((8, hz // 3, 16), (58, max(3, hz // 6), 13)):
        x = (base_x + k // 4) % (w + 40) - 30
        pen.rect(x + 3, y + 2, cw - 6, 4, "#FCF1E0")
        pen.rect(x + 6, y, cw - 12, 3, "#FCF1E0")
    for row, y in enumerate(range(hz + 5, shore, 7)):
        shift = (k // 2) * (1 if row % 2 else -1)
        for x in range(-18, w + 18, 22):
            pen.rect(x + (row * 9 + shift) % 22, y, 5, 1, "#CFE5E1")
    # 远处一只小帆船，很慢地漂
    bx = (k // 12) % (w + 30) - 15
    pen.rect(bx, hz + 2, 9, 2, "#9C8C84")
    pen.rect(bx + 1, hz + 4, 7, 1, "#8A7B74")
    for j in range(6):
        pen.rect(bx + 4, hz + 1 - j, max(1, 5 - j), 1, "#FBF3E6")
    pen.rect(bx + 3, hz - 5, 1, 7, "#8A7B74")
    # 沙滩，再铺 oga-shoreline 的 8 帧浪花（上水下沙）
    pen.rect(0, shore + 16, w, st.h - shore - 16, SAND)
    for i in range(30):
        x = pseudo(i * 31 + 5) % w
        y = shore + 20 + pseudo(i * 17 + 9) % max(1, st.h - shore - 20)
        pen.dot(x, y, SAND_DARK)
    frame = foam((k // 2) % 8).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    mapped = Image.new("RGB", frame.size)
    palette = {(255, 0, 255): SEA_BOTTOM, (255, 255, 255): "#F3EEE2"}
    for yy in range(16):
        for xx in range(16):
            mapped.putpixel((xx, yy), hex_rgb(palette.get(frame.getpixel((xx, yy)), SAND_WET)))
    for x in range(0, w, 16):
        st.img.paste(mapped, (x, shore))


# ---------------- 盆栽：干活的会话 ----------------

def pot(pen, x, bottom, shadow):
    """大花盆，22 宽 14 高，x 是左边，bottom 是盆底那一行。"""
    if shadow:
        pen.rect(x + 2, bottom + 1, 20, 1, shadow)
    pen.rect(x + 2, bottom - 15, 18, 1, SOIL_DARK)
    pen.rect(x, bottom - 14, 22, 4, "#D39A74")
    pen.rect(x, bottom - 14, 22, 1, "#E4B18E")
    pen.rect(x + 1, bottom - 10, 20, 7, "#BE8260")
    pen.rect(x + 2, bottom - 3, 18, 3, "#A56C4D")
    pen.rect(x + 2, bottom - 10, 2, 7, "#CC9372")
    pen.rect(x + 1, bottom - 10, 20, 1, "#A8714F")


SPREAD = {1: (0,), 2: (-3, 3), 3: (-5, 0, 5), 4: (-6, -2, 2, 6)}
SWAY = (0, 0, 0, 1, 1, 1, 0, 0, 0, -1, -1, -1)
LEAF, LEAF_DARK = "#97B88D", "#6E9473"
WILT, WILT_DARK = "#C9B47E", "#A08E5E"


def branch_height(actor):
    """干得越久越高，先快后慢：20 秒约 14 格，1 分钟约 20 格，10 分钟顶到 30 格。"""
    if actor.status == "ERR":
        return 12
    elapsed = max(0, int(actor.session.elapsed or 0))
    return 8 + min(22, round(6 * log2(1 + elapsed / 20)))


def branch(pen, x, soil, height, lean, sway, wilted, bud):
    """一枝：茎往外斜着长，叶子左右交替；出错的那枝发黄、梢头耷拉下来。返回梢头 (x, y)。"""
    light, dark = (WILT, WILT_DARK) if wilted else (LEAF, LEAF_DARK)
    sx = x
    for j in range(height):
        f = j / max(1, height - 1)
        sx = x + round(lean * 4 * f * f) + (round(sway * f) if j > height // 2 else 0)
        pen.dot(sx, soil - j, dark)
        if j >= 2 and j % 3 == 2 and j < height - 1:
            side = 1 if (j // 3) % 2 else -1
            if wilted:
                pen.dot(sx + side, soil - j + 1, light)
                pen.dot(sx + side * 2, soil - j + 2, light)
            else:
                pen.rect(sx + side * 2 if side < 0 else sx + 1, soil - j - 1, 2, 1, light)
                pen.dot(sx + side, soil - j, light)
                pen.dot(sx + side * 3, soil - j - 2, lift(light, .15))
    tip_x, tip_y = sx, soil - height + 1
    if wilted:
        d = 1 if lean >= 0 else -1
        for ddx, ddy in ((d, 0), (2 * d, 1), (2 * d, 2), (3 * d, 3)):
            pen.dot(tip_x + ddx, tip_y + ddy, dark)
        pen.dot(tip_x + 3 * d, tip_y + 4, light)
        return tip_x, tip_y
    pen.rect(tip_x - 1, tip_y - 2, 3, 2, bud)
    pen.dot(tip_x, tip_y - 3, lift(bud, .35))
    pen.dot(tip_x - 1, tip_y, light)
    pen.dot(tip_x + 1, tip_y, light)
    return tip_x, tip_y - 3


def potted(st, branches, k):
    """一盆植物，每个干活的会话一枝。返回 (盆中心 x, 最高枝顶 y)。"""
    pen = st.pen
    x = st.left + 2
    cx, soil = x + 11, st.base - 16
    pot(pen, x, st.base, None if st.dark else mix(SAND, "#7D5B45", .3))
    if not branches:
        for dx, h in ((-1, 4), (1, 3)):
            branch(pen, cx + dx, soil, h, dx, 0, False, LEAF)
        return cx, soil - 6
    top = soil
    for i, (actor, dx) in enumerate(zip(branches, SPREAD[len(branches)])):
        err = actor.status == "ERR"
        lean = (-1 if dx < 0 else 1 if dx > 0 else 0) if len(branches) > 1 else 0
        sway = 0 if err else SWAY[(k // 3 + i * 4) % 12]
        tip_x, tip_y = branch(pen, cx + dx, soil, branch_height(actor), lean, sway, err, tint(actor.kind))
        top = min(top, tip_y)
        if not err:
            n = (k // 2 + i * 3) % 8
            if n < 5:
                pen.dot(tip_x + 3 - n % 2, tip_y - n, "#F1DDA0")
    return cx, top


def rain(st, cx, top, k):
    """出错：盆栽上方一朵下雨的云。"""
    pen = st.pen
    y = max(2, top - 13)
    x = cx - 6 + (1 if (k // 6) % 2 else 0)
    cloud(pen, x, y, "#ADA9BC", "#C9C5D5")
    for i in range(4):
        drop = (k + i * 3) % 7
        pen.dot(x + 2 + i * 3, y + 7 + drop, "#9DB1C9")


# ---------------- 漂流瓶：等你的会话 ----------------

def bottle(pen, x, y, cork):
    """横躺的漂流瓶 13×5：瓶塞是 agent 的颜色，里面一张纸条。"""
    glass, edge = "#D5E9E4", "#8EB6B4"
    pen.rect(x + 3, y, 8, 5, edge)
    pen.rect(x + 4, y + 1, 6, 3, glass)
    pen.rect(x, y + 1, 4, 3, edge)
    pen.rect(x + 1, y + 2, 3, 1, glass)
    pen.rect(x - 2, y + 1, 2, 3, cork)
    pen.rect(x + 5, y + 1, 4, 3, "#F8EDD2")
    pen.dot(x + 6, y + 2, "#B99A78")


def bottle_spots(st, n):
    """瓶子在浪花带里被推上岸：从盆栽右边一直排到右边，前后错开；第一只离螃蟹最近。"""
    x0, x1 = st.left + 50, st.right - 12
    step = (x1 - x0) / max(1, n) if n > 1 else 0
    return [(round(x0 + step * i), st.shore + 8 + (i % 2) * 5) for i in range(n)]


def bottles(st, asking, k):
    pen = st.pen
    spots = bottle_spots(st, len(asking))
    for i, (actor, (x, y)) in enumerate(zip(asking, spots)):
        pulse = abs((k // 2 + i * 2) % 6 - 3)
        pen.glow(x + 5, y + 2, 11 + pulse, GLOW, .55)
    for i, (actor, (x, y)) in enumerate(zip(asking, spots)):
        bob = (0, 0, 1, 1, 0, 0, -1, -1)[(k // 2 + i * 3) % 8]
        roll = (0, 1, 1, 0)[(k // 5 + i) % 4]
        bottle(pen, x + roll, y + bob, tint(actor.kind))
        if (k // 3 + i) % 4 == 0:
            sparkle(pen, x + 11, y - 3, "#FFF3C8", 0)
    return spots


# ---------------- 新土：做完 / 歇着的会话 ----------------

def bed_box(st):
    x1 = st.right
    x0 = x1 - 38
    return x0, st.base - 7, x1, st.base


def flower(pen, x, ground, actor, k, i):
    """做完：土里开一朵花，花心是 agent 的颜色。"""
    sway = (0, 0, 1, 0, 0, -1)[(k // 4 + i * 2) % 6]
    pen.rect(x, ground - 8, 1, 8, "#7FA676")
    pen.rect(x - 2, ground - 4, 2, 1, "#97B88D")
    pen.rect(x + 1, ground - 6, 2, 1, "#97B88D")
    fx, fy = x + sway, ground - 11
    petals = ("#EDAEA6", "#F4D58E", "#C9B8E6", "#A8D1C4")[i % 4]
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        pen.dot(fx + dx, fy + dy, petals)
    pen.rect(fx - 1, fy - 1, 3, 3, petals)
    pen.dot(fx, fy, tint(actor.kind))
    if (k // 3 + i * 5) % 9 == 0:
        sparkle(pen, fx + 4, fy - 3, "#FFF3C8", 0)


def mound(pen, x, ground, actor):
    """歇着：一小堆新翻的土，插一根小木签（签头是 agent 的颜色）。"""
    pen.rect(x - 3, ground - 2, 7, 2, SOIL_LIGHT)
    pen.rect(x - 2, ground - 3, 5, 1, SOIL_LIGHT)
    pen.dot(x - 1, ground - 3, lift(SOIL_LIGHT, .2))
    pen.rect(x + 3, ground - 7, 1, 5, "#C9A882")
    pen.rect(x + 2, ground - 8, 3, 2, tint(actor.kind))


def soil_bed(st, resting, k):
    pen = st.pen
    x0, y0, x1, y1 = bed_box(st)
    if not st.dark:
        pen.rect(x0 + 1, y1 + 1, x1 - x0 - 1, 1, mix(SAND, "#7D5B45", .3))
    pen.rect(x0, y0, x1 - x0, y1 - y0, SOIL)
    pen.rect(x0, y0, x1 - x0, 1, SOIL_LIGHT)
    for i in range(10):
        pen.dot(x0 + 2 + pseudo(i * 13 + 3) % (x1 - x0 - 4), y0 + 2 + pseudo(i * 7 + 1) % (y1 - y0 - 3), SOIL_DARK)
    pen.rect(x0 - 1, y1 - 3, x1 - x0 + 2, 3, "#B88A63")
    pen.rect(x0 - 1, y1 - 3, x1 - x0 + 2, 1, "#D3A77D")
    n = len(resting)
    slots = [round(x0 + (x1 - x0) * (i + .5) / max(1, n)) for i in range(n)]
    for i, (actor, x) in enumerate(zip(resting, slots)):
        if actor.status == "DONE":
            flower(pen, x, y1 - 3, actor, k, i)
        else:
            mound(pen, x, y1 - 3, actor)
    return slots


# ---------------- 小螃蟹 ----------------

def crab(st, status, k, t, pot_cx, spots, slots):
    pen = st.pen
    y = st.base - 15
    shadow = None if st.dark else SAND_DARK
    arms = dict(left="low", right="low")
    if status == "ASK":
        x = max(pot_cx + 12, spots[0][0] - 22)
        draw_agent(pen, "claude", x, y, eyes="wide", left="down", right="up", shadow=shadow, tick=k)
        sign(pen, x + 11, y - 6 - ((k // 3) % 2), "#E3B567")
        return
    if status == "ERR":
        x = pot_cx + 13
        draw_agent(pen, "claude", x, y, eyes="dizzy", tint=("#8E8A94", .25), shadow=shadow, tick=k, **arms)
        return
    if status == "RUN":
        x0, x1 = pot_cx + 13, bed_box(st)[0] - 17
        phase = 2 * pi * t / 7
        x = round((x0 + x1) / 2 + (x1 - x0) / 2 * sin(phase))
        beat = (k // 2) % 2
        draw_agent(pen, "claude", x, y, eyes="look_r" if cos(phase) > 0 else "look_l",
                   left="mid" if beat else "low", right="low" if beat else "mid",
                   dy=-1 if k % 4 == 0 else 0, shadow=shadow, tick=k)
        return
    if status == "DONE":
        x = bed_box(st)[0] - 16
        cycle = k % 28
        dy = (0, -2, -4, -5, -5, -4, -2, 0)[cycle] if cycle < 8 else 0
        up = "up" if cycle < 8 else "down"
        draw_agent(pen, "claude", x, y, eyes="happy", left=up, right=up, dy=dy, shadow=shadow, tick=k)
        return
    x = round((pot_cx + 12 + bed_box(st)[0] - 16) / 2)
    draw_agent(pen, "claude", x, y, eyes="sleep", squash=1, shadow=shadow, tick=k, **arms)
    zzz(pen, x + 12, y + 2, k)


def shore(st, acts, t):
    k = tick(t)
    backdrop(st, k)
    branches, asking, resting = groups(acts)
    pot_cx, top = potted(st, branches, k)
    if any(a.status == "ERR" for a in branches):
        rain(st, pot_cx, top, k)
    spots = bottles(st, asking, k) if asking else []
    slots = soil_bed(st, resting, k)
    crab(st, focus(acts), k, t, pot_cx, spots, slots)


SCENE_FUNCS = {"shore": shore}


# ---------------- 说明条 ----------------

def banner_lines(state, acts):
    """屏幕下方最多一行中文：谁在等你 / 出错 / 完成。命令原文不上屏，走 cue_brief 的大致归类。"""
    if not acts:
        return None
    pending = state.pending
    asking = [a for a in acts if a.status == "ASK"]
    if asking:
        who = next((a for a in asking if pending and a.session.id == pending.session_id), asking[0])
        name = NAMES[who.kind]
        what = brief_request(pending.command, pending.tool) if pending and who.session.id == pending.session_id else ""
        text = f"{name} {what}" if what else f"{name} 等你确认"
        more = f" 等 {len(asking)} 个" if len(asking) > 1 else ""
        return (f"{text}{more} · 去电脑上看", text, "#E3B567")
    for status, word, color in (("ERR", "出错了", "#D49A90"), ("DONE", "完成了", "#9FC3A8")):
        who = next((a for a in acts if a.status == status), None)
        if who:
            text = f"{NAMES[who.kind]} {word}"
            return (f"{text} · 去电脑上看" if status == "ERR" else text, text, color)
    working = sum(a.status == "RUN" for a in acts)
    if working:
        text = f"{working} 个在干活"
        return (text, text, "#9FC3A8")
    return None


def draw_banner(canvas, state, acts, floor_real, dark):
    info = banner_lines(state, acts)
    if not info:
        return
    width = canvas.image.width
    pad = 44 if canvas.round else 10
    face = R.font(13)
    text = next((s for s in info[:2] if face.getlength(s) <= width - 2 * pad - 30), info[1])
    top = floor_real + 6
    textw = min(face.getlength(text) + 30, width - 2 * pad)
    left = int((width - textw) // 2)
    if not dark:
        canvas.draw.rounded_rectangle((left, top, left + int(textw), top + 20), radius=10, fill="#5E4D47")
    canvas.draw.ellipse((left + 8, top + 7, left + 13, top + 12), fill=info[2])
    canvas.text(text, (left + 18, top + 2, left + int(textw) - 6, top + 19), "#F8EEDD", 13, center=True)


# ---------------- 入口 ----------------

def draw(canvas, state, variant, t, scene):
    """彩屏：逻辑图 2× 放大；1 位屏：原生像素线稿。"""
    if variant["pixel_color"]:
        return draw_mono(canvas, state, variant, t)
    holo = variant["mirror"]
    st = Stage(variant, holo)
    acts = actors(state)
    SCENE_FUNCS[scene](st, acts, t)
    canvas.image.paste(st.img.resize((st.w * 2, st.h * 2), NEAREST), (0, 0))
    draw_banner(canvas, state, acts, st.floor * 2, holo)


# ---------------- 1 位屏：同一幅画的线稿 ----------------

def mono_branches(pen, cx, ground, branches, k):
    """1 位屏的盆栽：一个小盆，每个干活的会话一根茎。"""
    pen.rect(cx - 6, ground - 5, 13, 1, 255)
    pen.rect(cx - 5, ground - 4, 11, 4, 255)
    pen.rect(cx - 4, ground - 3, 9, 2, "off")
    soil = ground - 6
    if not branches:
        pen.rect(cx, soil - 2, 1, 2, 255)
        pen.dot(cx - 1, soil - 3, 255)
        pen.dot(cx + 1, soil - 3, 255)
        return soil - 3
    top = soil
    offsets = {1: (0,), 2: (-2, 2), 3: (-3, 0, 3), 4: (-4, -1, 2, 4)}[len(branches)]
    for i, (actor, dx) in enumerate(zip(branches, offsets)):
        height = 7 if actor.status == "ERR" else min(16, 5 + int(actor.session.elapsed or 0) // 12)
        sx, tip = cx + dx, soil - height
        lean = 0 if actor.status == "ERR" else SWAY[(k // 3 + i * 4) % 12]
        pen.rect(sx, tip + 2, 1, height - 2, 255)
        pen.dot(sx + lean, tip + 1, 255)
        for j, y in enumerate(range(tip + 4, soil - 1, 3)):
            side = -1 if (j + i) % 2 else 1
            pen.dot(sx + side, y, 255)
        if actor.status == "ERR":
            for ddx, ddy in ((1, 1), (2, 2), (2, 3)):
                pen.dot(sx + ddx, tip + ddy, 255)
        else:
            pen.rect(sx - 1 + lean, tip, 3, 1, 255)
            if (k // 2 + i) % 4 == 0:
                pen.dot(sx + 2, tip - 2, 255)
        top = min(top, tip)
    return top


def mono_bottle(pen, x, y):
    pen.rect(x + 2, y, 5, 3, 255)
    pen.rect(x + 3, y + 1, 3, 1, "off")
    pen.rect(x, y + 1, 2, 1, 255)


def mono_bed(pen, x0, x1, ground, resting, k):
    pen.rect(x0, ground - 1, x1 - x0, 1, 255)
    for x in range(x0 + 1, x1 - 1, 2):
        pen.dot(x, ground - 2 - (x // 2) % 2, 255)
    n = len(resting)
    for i, actor in enumerate(resting):
        x = round(x0 + (x1 - x0) * (i + .5) / max(1, n))
        if actor.status == "DONE":
            pen.rect(x, ground - 7, 1, 5, 255)
            fy = ground - 9 - (1 if (k // 4 + i) % 6 == 0 else 0)
            for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                pen.dot(x + dx, fy + dy, 255)
        else:
            pen.rect(x - 2, ground - 3, 5, 1, 255)
            pen.rect(x - 1, ground - 4, 3, 1, 255)


def draw_mono(canvas, state, variant, t):
    """OLED / 透明玻璃 / Nano：黑底（不发光），同一幅画的亮线稿。"""
    img, k = canvas.image, tick(t)
    pen = Pen(img)
    nano = variant["layout"] == "nano"
    w, h = img.size
    acts = actors(state)
    branches, asking, resting = groups(acts)
    if nano:
        branches, asking, resting = branches[:3], asking[:2], resting[:3]
    ground = 35 if nano else 46
    # 海：两行慢慢错动的浪线
    for row, y in enumerate((ground - 18, ground - 12) if not nano else (ground - 15,)):
        shift = (k // 3) * (1 if row % 2 else -1)
        for x in range(-12, w + 12, 12):
            xx = x + (shift + row * 5) % 12
            pen.rect(xx, y, 3, 1, 255)
            pen.dot(xx + 3, y - 1, 255)
    if not nano:
        pen.draw.ellipse((w - 16, 2, w - 8, 10), outline=255)
    pot_cx = 7 if nano else 10
    top = mono_branches(pen, pot_cx, ground, branches, k)
    if any(a.status == "ERR" for a in branches):
        cy = max(0, top - 9)
        cloud(pen, pot_cx - 6, cy, 255, 255)
        for i in range(3):
            pen.dot(pot_cx - 3 + i * 3, cy + 7 + (k + i * 2) % 4, 255)
    bed0, bed1 = (w - 20, w - 1) if nano else (w - 34, w - 3)
    spots = []
    for i, actor in enumerate(asking):
        x = (34 if nano else 46) + i * (9 if nano else 12)
        y = ground - 8 + (i % 2) * 2 + (1 if (k // 3 + i) % 4 < 2 else 0)
        if (k // 3 + i) % 6 != 5:
            mono_bottle(pen, x, y)
        spots.append(x)
    mono_bed(pen, bed0, bed1, ground, resting, k)
    status = focus(acts)
    y = ground - 16
    if status == "ASK":
        x = max(pot_cx + 8, spots[0] - 15)
    elif status == "ERR":
        x = pot_cx + 8
    elif status == "RUN":
        span0, span1 = pot_cx + 8, bed0 - 16
        x = round((span0 + span1) / 2 + (span1 - span0) / 2 * sin(2 * pi * t / 7))
    elif status == "DONE":
        x = bed0 - 16
    else:
        x = round((pot_cx + 8 + bed0 - 16) / 2)
    eyes = {"ASK": "wide", "ERR": "dizzy", "RUN": "open", "DONE": "happy"}.get(status, "sleep")
    hop = (0, -2, -3, -2)[(k // 2) % 4] if status == "DONE" and k % 28 < 8 else 0
    arms = ("down", "up") if status == "ASK" else ("up", "up") if hop else ("low", "low")
    draw_agent(pen, "claude", x, y, eyes=eyes, left=arms[0], right=arms[1], dy=hop, squash=status == "IDLE")
    if status == "ASK" and not nano:
        sign(pen, x + 11, y - 6 - ((k // 3) % 2))
    elif status == "IDLE":
        zzz(pen, x + 11, y + 2, k)
    pen.rect(0, ground, w, 1, 255)
    if nano:
        return
    # 最下面一行：每种状态一个小图标 + 个数
    counts = [(s, sum(a.status == s for a in acts)) for s in ("ASK", "ERR", "RUN", "DONE", "IDLE")]
    x = 2
    for s, n in counts:
        if not n:
            continue
        if s != "ASK" or (k // 3) % 2 == 0:
            canvas.pixels(R.ICONS[s], x, 51)
        canvas.ascii(str(n), (x + 7, 50, x + 14, 58))
        x += 20
