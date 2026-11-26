"""Cue Mini 的“氛围画面”：把所有 agent 放进同一幅像素画里（盆栽、星图、潮汐、小楼）。

每个会话 = 一个角色（Claude 是 Clawd 小螃蟹，其余同族）+ 它的“东西”（植物 / 星座 / 漂流瓶 / 窗户）。
状态：RUN 忙碌生长、ASK 举牌求关注并带暖光、DONE 小庆祝、ERR 枯叶/乌云、IDLE 睡觉 zZ。
全部是 (state, t) 的纯函数。彩屏先在 120×120（竖屏 120×160）的逻辑像素格上画，再整数倍放大 2×，
文字用原生分辨率叠在上面；单色屏直接按原生像素画。

背景：彩色 IPS 屏用暖色柔和的天空和地面，不用纯黑。OLED / 透明玻璃 / 全息棱镜里黑色就是“不发光”
（透明屏上还是透明），所以 mono、glass、holo、nano 保持黑底，只让角色和物件发光。
"""

from dataclasses import dataclass
from math import pi, sin

from PIL import Image, ImageDraw

import cue_render as R
from cue_brief import brief_request
from cue_state import Session
from sprites import (DARK, Pen, cloud, draw_agent, foam, hex_rgb, lift, mix, shade, sign, sparkle,
                     stalk, thought, tile, tile_mask, tinted_tile, zzz)

SCENES = ("garden", "stars", "tide", "town")
LOOKS = SCENES + ("panel",)
DEFAULT_SCENE = "garden"
NAMES = {"claude": "Claude", "codex": "Codex", "deepseek": "DeepSeek", "other": "Agent"}
NEAREST = Image.Resampling.NEAREST


def scenes_for(variant):
    """这块屏能放哪些场景（1 位屏只做了盆栽的 1-bit 版）。"""
    return ("garden", "panel") if variant["pixel_color"] else LOOKS


def tick(t):
    """8 fps 的动画拍子。"""
    return int(t * 8 + 1e-6)


@dataclass(frozen=True)
class Actor:
    session: object
    kind: str
    status: str
    label: str
    index: int


def actors(state, limit):
    """按会话原顺序排位（状态变化时角色不换位置）；超过 limit 个就留下最需要关注的。"""
    sessions = list(state.sessions)
    asking = state.pending.session_id if state.pending else None
    if len(sessions) > limit:
        ranked = sorted(range(len(sessions)), key=lambda i: (
            R.PRIORITY["ASK" if sessions[i].id == asking else sessions[i].status], i))
        sessions = [sessions[i] for i in sorted(ranked[:limit])]
    result = []
    for index, s in enumerate(sessions):
        status = "ASK" if s.id == asking else s.status
        label = (s.project or s.title or NAMES.get(s.agent, "Agent")).strip()
        result.append(Actor(s, s.agent if s.agent in NAMES else "other", status, label, index))
    return result


SLEEPER = Actor(Session("none", "claude", "", "", "IDLE"), "claude", "IDLE", "", 0)


def grid(n, tall):
    """n 个角色放成几列几行。"""
    if n <= 2:
        return max(n, 1), 1
    if n <= 4:
        return 2, 2
    return (2, 3) if tall else (3, 2)


def cells(n, box, tall):
    """把 box 切成格子，最后一行不满时居中。返回 [(中心 x, 行下沿 y, 格宽)]。"""
    x0, y0, x1, y1 = box
    cols, rows = grid(n, tall)
    width, height = (x1 - x0) / cols, (y1 - y0) / rows
    out = []
    for i in range(n):
        r, c = divmod(i, cols)
        in_row = min(cols, n - r * cols)
        offset = (cols - in_row) * width / 2
        out.append((round(x0 + offset + width * (c + .5)), round(y0 + height * (r + 1)), width))
    return out


# ---------------- 舞台 ----------------

class Stage:
    def __init__(self, variant, dark_bg):
        self.round = variant["shape"] == "round"
        self.w, self.h = variant["width"] // 2, variant["height"] // 2
        self.tall = self.h > 130
        self.dark = dark_bg
        self.floor = 97 if self.round else self.h - 17
        self.safe = (16, 12, self.w - 16, self.floor) if self.round else (0, 0, self.w, self.floor)
        self.limit = 4 if self.round else 6
        self.img = Image.new("RGB", (self.w, self.h), "#000000")
        self.pen = Pen(self.img, tone=R.brighter if dark_bg else None)
        self.texts = []

    def bands(self, y0, y1, top, bottom, steps=None):
        """纵向分档渐变（档数少一点，像素风里是一条一条的色带）。"""
        if self.dark:
            return
        steps = steps or max(2, (y1 - y0) // 8)
        for i in range(steps):
            a, b = y0 + (y1 - y0) * i // steps, y0 + (y1 - y0) * (i + 1) // steps
            self.pen.rect(0, a, self.w, b - a, mix(top, bottom, i / max(1, steps - 1)))

    def label(self, text, cx, y, color, width):
        """文字用原生像素叠在上面，坐标是逻辑坐标。"""
        self.texts.append((text, (round(cx * 2 - width), y * 2, round(cx * 2 + width), y * 2 + 17), color))


def hop_offsets():
    return (0, -2, -4, -5, -5, -4, -2, 0)


def pose(actor, k):
    """角色姿势：返回 draw_agent 的参数。k 已含个体相位。"""
    s, status = actor.session, actor.status
    if status == "RUN":
        beat = (k // 2) % 2
        eyes = "blink" if k % 26 == 0 else "look_r" if (k // 7) % 3 == 1 else "open"
        return dict(eyes=eyes, left="mid" if beat else "low", right="low" if beat else "mid",
                    dy=-1 if k % 8 == 0 else 0)
    if status == "ASK":
        return dict(eyes="wide", left="down", right="up", dy=0)
    if status == "DONE":
        cycle = k % 28
        if cycle < 8:
            return dict(eyes="happy", left="up", right="up", dy=hop_offsets()[cycle])
        return dict(eyes="happy", left="down", right="down", dy=0)
    if status == "ERR":
        return dict(eyes="dizzy", left="low", right="low", dy=0, tint=("#8E8A94", .32))
    return dict(eyes="sleep", left="low", right="low", dy=0, squash=1)


def overlay(pen, actor, x, y, k, *, cloud_color="#B9B4C4"):
    """角色头顶的小提示：举牌 / 想事情 / 庆祝亮点 / 乌云 / zZ。(x, y) 是角色格子左上角（没算 dy）。"""
    s, status = actor.session, actor.status
    if status == "ASK":
        sign(pen, x + 11, y - 6 - ((k // 3) % 2), "#E3B567")
    elif status == "RUN":
        if s.tool in ("Think", "") or "思考" in (s.detail or ""):
            thought(pen, x + 2, y - 12, k)
        else:
            for i in range(3):
                if (k // 2 + i) % 3:
                    pen.dot(x + 3 + i * 4, y - 3 - ((k // 2 + i * 2) % 3), "#F1DDA0")
    elif status == "DONE":
        cycle = k % 28
        if cycle < 16:
            spots = ((-3, 2), (16, 1), (2, -6), (13, -7), (-1, 10), (17, 9))
            colors = ("#F4D58E", "#EFA9A0", "#A8D1C4", "#F4D58E", "#B8C2EA", "#EFA9A0")
            for i, (dx, dy) in enumerate(spots):
                if (cycle + i * 2) % 6 < 4:
                    sparkle(pen, x + dx, y + dy - cycle // 4, colors[i], 0 if i % 2 else 1)
    elif status == "ERR":
        cloud(pen, x + 1, y - 9, cloud_color, lift(cloud_color, .25))
        drop = (k // 2) % 4
        pen.dot(x + 4, y - 2 + drop, "#9DB1C9")
        pen.dot(x + 8, y - 1 + (drop + 2) % 4, "#9DB1C9")
    else:
        zzz(pen, x + 11, y + 2, k)


def stand(pen, actor, x, y, k, *, shadow=None, cloud_color="#B9B4C4"):
    p = pose(actor, k)
    draw_agent(pen, actor.kind, x, y, shadow=shadow, tick=k, **p)
    overlay(pen, actor, x, y + p.get("dy", 0) if actor.status == "DONE" else y, k, cloud_color=cloud_color)


def sway_paste(pen, sprite, x, y, dx):
    """植物的上半截左右摆 1 格，下半截不动。"""
    half = max(1, sprite.height // 2)
    pen.paste(sprite.crop((0, half, sprite.width, sprite.height)), x, y + half)
    pen.paste(sprite.crop((0, 0, sprite.width, half)), x + dx, y)


SWAY = (0, 0, 0, 1, 1, 1, 0, 0, 0, -1, -1, -1)


# ---------------- 盆栽 ----------------

WALL_TOP, WALL_BOTTOM = "#F6E8D3", "#EFD2B5"
WOOD, WOOD_TOP, WOOD_LOW = "#B88A63", "#D3A77D", "#9E7452"


def plant(st, actor, pot_x, pot_top, k):
    """盆里的植物：RUN 按已用时长长高，DONE 开花，ERR 枯萎，IDLE 小芽。"""
    pen, s, status = st.pen, actor.session, actor.status
    elapsed = int(s.elapsed or 0)
    if status == "RUN":
        frame = min(12, 3 + elapsed // 12 + (1 if (k // 4) % 6 == 0 else 0))
    elif status == "ASK":
        frame = 7
    elif status == "DONE":
        frame = 10
    elif status == "ERR":
        frame = 6
    else:
        frame = 1
    light, dark = ("#B3A86F", "#8E8458") if status == "ERR" else ("#97B88D", "#6E9473")
    sprite, anchor = stalk(frame, light, dark)
    x, y = pot_x + 7 - anchor, pot_top - sprite.height
    sway_paste(pen, sprite, x, y, SWAY[(k // 3 + actor.index * 5) % 12] if status != "ERR" else 0)
    top_x, top_y = pot_x + 7, y
    if status == "DONE":
        breath = (k // 4) % 2
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            if breath or abs(dx) + abs(dy) <= 2:
                pen.dot(top_x + dx, top_y - 2 + dy, "#EDAEA6")
        pen.rect(top_x - 1, top_y - 3, 3, 3, "#F4D58E")
        pen.dot(top_x, top_y - 2, "#E6B866")
    elif status == "ERR":
        for dx, dy in ((0, 0), (1, 0), (2, 1), (3, 2), (3, 3)):
            pen.dot(top_x + dx, top_y - 1 + dy, "#A89A62")
        leaf = (k // 2) % 8
        pen.dot(top_x + 5 - leaf % 3, top_y + 4 + leaf, "#B3A86F")
    elif status == "RUN":
        for i in range(2):
            n = (k // 2 + i * 4) % 8
            pen.dot(top_x - 4 + i * 8 + (n % 2), top_y - n, "#F1DDA0")
    elif status == "ASK":
        pass


def pot(pen, x, y):
    """花盆：x 是左边，y 是盆底下边沿（落在木板上）。14 宽 10 高。"""
    pen.rect(x, y - 10, 14, 3, "#D39A74")
    pen.rect(x, y - 10, 14, 1, "#E4B18E")
    pen.rect(x + 1, y - 7, 12, 5, "#BE8260")
    pen.rect(x + 2, y - 2, 10, 2, "#A56C4D")
    pen.rect(x + 1, y - 7, 1, 5, "#CC9372")
    pen.rect(x + 2, y - 11, 10, 1, "#7F6150")


def background_garden(st, k):
    pen = st.pen
    if st.dark:
        return
    st.bands(0, st.h, WALL_TOP, WALL_BOTTOM, 12)
    pen.rect(78, 8, 18, 18, "#F6DDB0")
    pen.rect(80, 6, 14, 22, "#F6DDB0")
    pen.rect(76, 10, 22, 14, "#F6DDB0")
    pen.rect(80, 10, 14, 14, "#F9E7C3")
    for base, y, w in ((5, 14, 16), (60, 6, 20)):
        x = (base + k // 3) % (st.w + 40) - 30
        pen.rect(x + 3, y + 3, w - 6, 5, "#FBF2E3")
        pen.rect(x + 6, y, w - 12, 4, "#FBF2E3")


def garden(st, acts, t):
    pen, k = st.pen, tick(t)
    background_garden(st, k)
    x0, y0, x1, y1 = st.safe
    top = y0 + 4
    pen_color = (lambda c: c)
    for actor, (cx, bottom, width) in zip(acts, cells(len(acts), (x0, top, x1, y1), st.tall)):
        yp = bottom - 9
        # 木板：整行通栏，同一行只画一次
        if actor.index == 0 or yp != getattr(st, "_last_plank", None):
            plank_y = yp
            if st.dark:
                pen.rect(0, plank_y, st.w, 1, "#8A6C54")
            else:
                pen.rect(0, plank_y, st.w, 3, WOOD_TOP)
                pen.rect(0, plank_y + 3, st.w, 6, WOOD)
                pen.rect(0, plank_y + 9, st.w, 2, mix(WALL_BOTTOM, "#8C6A52", .18))
            st._last_plank = yp
        kk = k + actor.index * 3
        left = cx - 16
        y = yp - 16
        if actor.status == "ASK":
            radius = 16 + abs((k // 2) % 6 - 3)
            pen.glow(left + 7, y + 8, radius + 4, "#F6D79B", .50)
        stand(pen, actor, left, y, kk, shadow=None if st.dark else mix(WOOD_TOP, "#7D5B45", .35))
        pot(pen, left + 18, yp)
        plant(st, actor, left + 18, yp - 10, kk)
        st.label(actor.label, cx, yp + 2 if st.dark else yp + 3 - 1, "#FBF0DC" if not st.dark else "#E2C9AE",
                 max(20, min(int(width), 58)) - 2)


# ---------------- 星图 ----------------

CONSTELLATIONS = (
    ((-9, 6), (-4, -2), (2, 3), (8, -6), (11, 5)),
    ((-8, -6), (-1, -9), (5, -3), (1, 4), (-6, 8)),
    ((-10, 2), (-4, -5), (3, -6), (9, -1), (4, 7), (-3, 5)),
    ((-7, -8), (0, -2), (8, -8), (-5, 6), (6, 6)),
    ((-9, -3), (-3, 4), (4, -5), (10, 3), (0, 9)),
    ((-8, 5), (-2, -4), (4, 2), (10, -4)),
)
SKY_TOP, SKY_BOTTOM = "#272B4D", "#76607F"


def pseudo(seed):
    """确定性的“随机数”：同一个 seed 永远给同一个结果。"""
    seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    return seed


def stars(st, acts, t):
    pen, k = st.pen, tick(t)
    st.bands(0, st.h, SKY_TOP, SKY_BOTTOM, 14)
    # 背景小星星，一闪一闪
    seed = 7
    for i in range(34):
        seed = pseudo(seed)
        sx = seed % st.w
        seed = pseudo(seed)
        sy = seed % int(st.floor * .62)
        phase = (k // 3 + i) % 7
        pen.dot(sx, sy, "#EDE6D0" if phase else "#8F8BB5")
        if phase == 0 and i % 3 == 0:
            sparkle(pen, sx, sy, "#EDE6D0")
    # 月亮：亮圆减去错开的一个圆，减掉的部分取当地天空色
    mx, my = (st.w - 22, 16)
    pen.draw.ellipse((mx - 6, my - 6, mx + 6, my + 6), fill=pen.color("#F5EACF"))
    pen.draw.ellipse((mx - 2, my - 8, mx + 9, my + 4), fill=st.img.getpixel((mx + 12, my)) if not st.dark else 0)
    x0, y0, x1, y1 = st.safe
    ground = st.floor - 10
    if not st.dark:
        # 远处的小山和近处的草坡
        for x in range(0, st.w):
            far = ground - 8 + round(3 * sin(x / 13) + 2 * sin(x / 5 + 1))
            pen.rect(x, far, 1, st.h - far, "#52497A")
            near = ground + round(1.5 * sin(x / 9 + 2))
            pen.rect(x, near, 1, st.h - near, "#3B3A64")
            pen.dot(x, near, "#6A6496")
    else:
        pen.rect(0, ground, st.w, 1, "#8A86B0")
    n = len(acts)
    span = min(st.w - 8 if not st.round else x1 - x0, 40 * n)
    for actor in acts:
        cx = round((x0 + x1) / 2 - span / 2 + span / n * (actor.index + .5))
        kk = k + actor.index * 3
        cy = round(ground * (0.38 if not st.tall else 0.40))
        constellation(st, actor, cx, cy, kk, k)
        if actor.status == "ASK":
            pen.glow(cx, ground - 8, 17 + abs((k // 2) % 6 - 3), "#F6D79B", .42)
        stand(pen, actor, cx - 7, ground - 15, kk, shadow=None if st.dark else "#2C2C4E", cloud_color="#8B87A8")
        st.label(actor.label, cx, ground + 4, "#D4CCE6", max(14, int(span / n)) - 1)


def constellation(st, actor, cx, cy, k, global_k):
    pen, status = st.pen, actor.status
    shape = CONSTELLATIONS[actor.index % len(CONSTELLATIONS)]
    points = [(cx + dx, cy + dy) for dx, dy in shape]
    count = len(points)
    if status == "RUN":
        lit = 1 + (k // 4) % (count + 2)
        lit = min(lit, count)
        color, line = "#F4E3B0", "#8B86B3"
    elif status == "ASK":
        lit, color, line = count, "#F6CD86", "#B9966A"
        pen.glow(cx, cy, 15 + abs((k // 2) % 6 - 3), "#C9976A", .35)
    elif status == "DONE":
        lit, color, line = count, "#F8EDC6", "#A9A2C8"
    elif status == "ERR":
        lit, color, line = 2, "#8E89AE", "#6A6592"
    else:
        lit, color, line = 0, "#8E89AE", "#6A6592"
    for i in range(count - 1):
        if i + 1 < lit:
            pen.line(*points[i], *points[i + 1], line)
    for i, (x, y) in enumerate(points):
        if i < lit:
            pen.rect(x - 1 if (status != "RUN" or i == lit - 1) else x, y, 1, 1, color)
            pen.dot(x, y, color)
            if status in ("DONE", "ASK") or i == lit - 1:
                sparkle(pen, x, y, color, 1)
        else:
            pen.dot(x, y, "#6F6A9B")
    if status == "ERR":
        cloud(pen, cx - 6, cy - 4, "#8B87A8", "#A6A1C0")
        pen.dot(cx - 5, cy - 6, "#C98A82")
    if status == "DONE":
        cycle = (global_k + actor.index * 7) % 40
        if cycle < 14:
            sx, sy = 10 + cycle * 7 - 40 + st.w // 2, 6 + cycle * 3
            for j in range(6):
                pen.dot(sx - j, sy - j // 2, mix("#F8EDC6", SKY_TOP if not st.dark else "#000000", j / 6))
    if status == "IDLE":
        pass


# ---------------- 潮汐 ----------------

SEA_TOP, SEA_BOTTOM = "#B1D0CD", "#7BA6B4"
SAND, SAND_DARK = "#E8D3AA", "#D9BE91"


def bottle(pen, x, y, vertical=False):
    """漂流瓶：横躺 10×5，里面有张纸条；vertical 时竖着半沉。"""
    glass, edge = "#D5E9E4", "#8EB6B4"
    if vertical:
        pen.rect(x, y, 5, 9, edge)
        pen.rect(x + 1, y + 1, 3, 8, glass)
        pen.rect(x + 1, y + 4, 3, 3, "#F8EDD2")
        pen.rect(x + 1, y - 2, 3, 2, "#C9996B")
        return
    pen.rect(x + 3, y, 8, 5, edge)
    pen.rect(x + 4, y + 1, 6, 3, glass)
    pen.rect(x, y + 1, 4, 3, edge)
    pen.rect(x + 1, y + 2, 3, 1, glass)
    pen.rect(x - 2, y + 1, 2, 3, "#C9996B")
    pen.rect(x + 5, y + 1, 4, 3, "#F8EDD2")
    pen.dot(x + 6, y + 2, "#B99A78")


def tide(st, acts, t):
    pen, k = st.pen, tick(t)
    x0, y0, x1, y1 = st.safe
    base = st.floor - 10
    horizon = round(st.h * .26)
    shore = base - 24
    if not st.dark:
        st.bands(0, horizon, "#F8E6CC", "#F3CDB5", 4)
        st.bands(horizon, shore + 6, SEA_TOP, SEA_BOTTOM, 6)
        # 太阳半个落在海平线上
        pen.rect(82, horizon - 9, 15, 9, "#F8DAAA")
        pen.rect(84, horizon - 11, 11, 3, "#F8DAAA")
        pen.rect(86, horizon - 9, 7, 8, "#FBE8C4")
        for i in range(5):
            pen.rect(84 + (i * 5 + k // 3) % 12 - 2, horizon + 3 + i * 6, 8 - i, 1, "#F2DDB8")
        for base_x, y, w in ((8, 10, 16), (56, 4, 14)):
            x = (base_x + k // 4) % (st.w + 40) - 30
            pen.rect(x + 3, y + 2, w - 6, 4, "#FCF1E0")
            pen.rect(x + 6, y, w - 12, 3, "#FCF1E0")
        # 海面波纹
        for row, y in enumerate(range(horizon + 5, shore, 7)):
            shift = (k // 2) * (1 if row % 2 else -1)
            for x in range(-18, st.w + 18, 22):
                pen.rect(x + (row * 9 + shift) % 22, y, 5, 1, "#CFE5E1")
        # 沙滩
        pen.rect(0, shore + 16, st.w, st.h - shore - 16, SAND)
        for i in range(26):
            sx = pseudo(i * 31 + 5) % st.w
            sy = shore + 20 + pseudo(i * 17 + 9) % max(1, st.h - shore - 20)
            pen.dot(sx, sy, SAND_DARK)
        # 海岸线：oga-shoreline 的 8 帧浪花（上沙下水翻成上水下沙，再把素材颜色换成柔和色）
        frame = foam((k // 2) % 8).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        mapped = Image.new("RGB", frame.size)
        for yy in range(16):
            for xx in range(16):
                px = frame.getpixel((xx, yy))
                mapped.putpixel((xx, yy), hex_rgb({(255, 0, 255): SEA_BOTTOM, (255, 255, 255): "#F3EEE2"}.get(px, SAND)))
        for x in range(0, st.w, 16):
            st.img.paste(mapped, (x, shore))
    else:
        for row, y in enumerate(range(horizon + 5, shore, 9)):
            shift = (k // 2) * (1 if row % 2 else -1)
            for x in range(-18, st.w + 18, 26):
                pen.rect(x + (row * 9 + shift) % 26, y, 5, 1, "#78A3B1")
        for x in range(0, st.w, 2):
            pen.dot(x, shore + 12 + round(sin(x / 6 + k / 3) * 1.4), "#E8D3AA")
    n = len(acts)
    span = min(st.w - 8 if not st.round else x1 - x0, 40 * n)
    for actor in acts:
        cx = round((x0 + x1) / 2 - span / 2 + span / n * (actor.index + .5))
        kk = k + actor.index * 3
        status = actor.status
        by = horizon + 14 + (actor.index % 2) * 13
        bob = (0, 1, 1, 0, 0, -1, -1, 0)[(k // 2 + actor.index * 3) % 8]
        if status == "RUN":
            bx = cx - 6 + round(13 * sin(2 * pi * (t / 6 + actor.index * .21)))
            bottle(pen, bx, by + bob)
            pen.rect(bx - 2, by + 6 + bob, 14, 1, "#D9ECE8")
        elif status == "ASK":
            pen.glow(cx + 14, base - 1, 16 + abs((k // 2) % 6 - 3), "#F6D79B", .55)
            bottle(pen, cx + 8, base - 4)
            sparkle(pen, cx + 13, base - 9 - (k // 3) % 2, "#F6CD86", 0)
        elif status == "DONE":
            bottle(pen, cx - 5, by + bob)
            if (k // 3) % 3 == 0:
                sparkle(pen, cx - 6, by - 3, "#FFF3C8")
            sparkle(pen, cx + 7, by - 1 - (k // 4) % 3, "#F4D58E", 0)
        elif status == "ERR":
            bottle(pen, cx - 2, by + 2 + bob, vertical=True)
            pen.rect(cx - 4, by + 9 + bob, 9, 1, "#9CB4C4")
        else:
            bottle(pen, cx - 5, by + (0 if (k // 6) % 2 else 1))
        if status == "ASK":
            pen.glow(cx, base - 8, 15 + abs((k // 2) % 6 - 3), "#F6D79B", .42)
        stand(pen, actor, cx - 7, base - 15, kk, shadow=None if st.dark else SAND_DARK, cloud_color="#B6B2C4")
        st.label(actor.label, cx, base + 2, "#8A6F55" if not st.dark else "#D9C2A0", max(14, int(span / n)) - 1)


# ---------------- 小楼 ----------------

def tiled(pen, tile_image, box, mask=None):
    x0, y0, x1, y1 = box
    layer = Image.new("RGB", (x1 - x0, y1 - y0))
    for yy in range(0, y1 - y0, 16):
        for xx in range(0, x1 - x0, 16):
            layer.paste(tile_image.convert("RGB"), (xx, yy))
    pen.image.paste(layer, (x0, y0), mask)


def town(st, acts, t):
    pen, k = st.pen, tick(t)
    x0, y0, x1, y1 = st.safe
    n = len(acts)
    cols, rows = grid(n, st.tall)
    if st.round:
        hx0, hx1 = 24, st.w - 24
    elif cols == 3:
        hx0, hx1 = 6, st.w - 6
    else:
        hx0, hx1 = 18, st.w - 18
    ground = st.floor - 3
    if not st.dark:
        st.bands(0, ground, "#F6E3CB", "#F3D2B8", 6)
        for base_x, y, w in ((70, 8, 16), (6, 16, 12)):
            x = (base_x + k // 4) % (st.w + 40) - 30
            pen.rect(x + 3, y + 2, w - 6, 4, "#FCF1E0")
            pen.rect(x + 6, y, w - 12, 3, "#FCF1E0")
        pen.rect(0, ground, st.w, st.h - ground, "#B9C98F")
        grass = tile("town", 0, 0)
        for x in range(0, st.w, 16):
            for y in range(ground, st.h, 16):
                st.img.paste(grass.convert("RGB"), (x, y))
        pen.rect(0, ground, st.w, 1, "#8EAA73")
    roof_top = y0 + (12 if not st.round else 0)
    wall_top = roof_top + (22 if not st.round else 16)
    wall_bottom = ground
    # 屋顶：梯形，铺 Kenney Tiny Town 的红瓦
    roof = Image.new("L", st.img.size, 0)
    ImageDraw.Draw(roof).polygon([(hx0 - 4, wall_top), (hx1 + 4, wall_top), (hx1 - 14, roof_top), (hx0 + 14, roof_top)], fill=255)
    if not st.dark:
        layer = Image.new("RGB", st.img.size)
        for yy in range(roof_top, wall_top, 16):
            for xx in range(0, st.w, 16):
                layer.paste(tile("town", 5, 4).convert("RGB"), (xx, yy))
        st.img.paste(layer, (0, 0), roof)
        pen.rect(hx0 - 4, wall_top - 1, hx1 - hx0 + 8, 2, "#B5694F")
        wall = tile("town", 1, 6).convert("RGB")
        layer = Image.new("RGB", st.img.size)
        for yy in range(wall_top, wall_bottom, 16):
            for xx in range(0, st.w, 16):
                layer.paste(wall, (xx, yy))
        mask = Image.new("L", st.img.size, 0)
        ImageDraw.Draw(mask).rectangle((hx0, wall_top, hx1 - 1, wall_bottom - 1), fill=255)
        st.img.paste(layer, (0, 0), mask)
        pen.rect(hx0, wall_bottom - 2, hx1 - hx0, 2, "#8E6A55")
        # 烟囱和冒烟
        cxm = hx1 - 24
        pen.rect(cxm, roof_top - 6, 7, 9, "#A9795F")
        pen.rect(cxm - 1, roof_top - 7, 9, 2, "#8E6249")
        for i in range(3):
            p = (k // 2 + i * 3) % 9
            pen.rect(cxm + 2 + (p // 3) - 1, roof_top - 10 - p, 3, 2, mix("#FCF1E0", "#F3D2B8", p / 10))
    else:
        pen.draw.polygon([(hx0 - 4, wall_top), (hx1 + 4, wall_top), (hx1 - 14, roof_top), (hx0 + 14, roof_top)],
                         outline=pen.color("#C98B74"))
        pen.draw.rectangle((hx0, wall_top, hx1 - 1, wall_bottom - 1), outline=pen.color("#B08A74"))
    # 窗户格子
    area_h = wall_bottom - wall_top - 6
    cw, ch = (hx1 - hx0) / cols, area_h / rows
    for actor, (cx, bottom, width) in zip(acts, cells(n, (hx0, wall_top + 3, hx1, wall_bottom - 3), st.tall)):
        window(st, actor, cx, bottom - round(ch) + 1, int(cw), int(ch), k)
    # 两侧的树和花
    if not st.dark and cols < 3 and not st.round:
        for tx in (2, st.w - 18):
            pen.image.paste(tile("town", 4, 0), (tx, ground - 32), tile("town", 4, 0))
            pen.image.paste(tile("town", 4, 1), (tx, ground - 16), tile("town", 4, 1))
    if not acts:
        pass


def window(st, actor, cx, top, cw, ch, k):
    pen = st.pen
    kk = k + actor.index * 3
    small = ch < 34
    ww, wh = min(cw - 8, 30), min(ch - (8 if small else 14), 28)
    x, y = cx - ww // 2, top + 3
    interior = {"RUN": "#F6DC9C", "ASK": "#F4BC72", "DONE": "#F7E4AE", "ERR": "#A9B3C6", "IDLE": "#6F7898"}[actor.status]
    if actor.status == "ASK":
        interior = "#F4BC72" if (k // 3) % 2 == 0 else "#F8D08C"
        pen.glow(cx, y + wh // 2, ww // 2 + 8 + abs((k // 2) % 6 - 3), "#F6D79B", .4)
    frame = "#8E6A55" if not st.dark else "#C98B74"
    if st.dark:
        pen.rect(x - 2, y - 2, ww + 4, wh + 4, "#000000")
    pen.rect(x - 2, y - 2, ww + 4, wh + 4, frame)
    if st.dark and actor.status in ("IDLE",):
        pen.rect(x, y, ww, wh, "#000000")
    else:
        pen.rect(x, y, ww, wh, interior if not st.dark else mix(interior, "#000000", .55))
    if not st.dark:
        pen.rect(x, y + wh - 1, ww, 1, shade(interior, .12))
    pen.rect(x - 3, y + wh + 2, ww + 6, 2, "#B58A6F" if not st.dark else "#C98B74")
    # 里面的角色
    ax = cx - 7
    ay = y + wh - 15
    p = pose(actor, kk)
    draw_agent(pen, actor.kind, ax, ay, **p)
    # 提示（缩进窗内的小版本）
    ox = ax
    if actor.status == "ASK":
        sign(pen, ox + 11, max(y + 1, ay - 6 - ((k // 3) % 2)), "#E3B567")
    elif actor.status == "ERR":
        cloud(pen, cx - 6, y + 1, "#B7B3C6", "#D2CEDD")
    elif actor.status == "IDLE":
        zzz(pen, cx + 5, y + wh // 2, kk)
    elif actor.status == "DONE":
        for i, (dx, dy) in enumerate(((-ww // 2 + 3, 4), (ww // 2 - 4, 6), (0, 3))):
            if (kk // 3 + i) % 3:
                sparkle(pen, cx + dx, y + dy, ("#EFA9A0", "#A8D1C4", "#F4B97A")[i], 0)
        # 窗台花
        pen.rect(x - 1, y + wh - 1, ww + 2, 1, "#9CBF8F")
        for i in range(3):
            pen.dot(x + 3 + i * (ww // 3), y + wh - 3 - (i % 2), ("#EDAEA6", "#F4D58E", "#EDAEA6")[i])
    elif actor.status == "RUN":
        if actor.session.tool in ("Think", ""):
            thought(pen, cx - 5, max(y + 1, ay - 12), kk)
    if not small:
        st.label(actor.label, cx, y + wh + 4, "#F8ECD8" if not st.dark else "#E2C9AE", max(14, cw) - 1)


SCENE_FUNCS = {"garden": garden, "stars": stars, "tide": tide, "town": town}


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
        return (f"{text} · 去电脑上看", text, "#E3B567")
    for status, word, color in (("ERR", "出错了", "#D49A90"), ("DONE", "完成了", "#9FC3A8")):
        who = next((a for a in acts if a.status == status), None)
        if who:
            text = f"{NAMES[who.kind]} {word}"
            return (f"{text} · 去电脑上看" if status == "ERR" else text, text, color)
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
    """在 canvas 上画场景。彩屏：逻辑图 2× 放大 + 原生文字；1 位屏：原生像素。"""
    if variant["pixel_color"]:
        return draw_mono(canvas, state, variant, t)
    holo = variant["mirror"]
    st = Stage(variant, holo)
    acts = actors(state, st.limit) or [SLEEPER]
    SCENE_FUNCS[scene](st, acts, t)
    canvas.image.paste(st.img.resize((st.w * 2, st.h * 2), NEAREST), (0, 0))
    for text, box, color in st.texts:
        if text:
            canvas.text(text, box, color if not holo else R.brighter(color), 11, center=True)
    draw_banner(canvas, state, [a for a in acts if a is not SLEEPER], st.floor * 2, holo)


# ---------------- 1 位屏 ----------------

def mono_plant(pen, x, ground, actor, k):
    """1 位屏的盆栽：小花盆 + 茎和叶；完成时换成 Kenney 1-bit 的整棵树。"""
    status = actor.status
    if status == "DONE":
        pen.image.paste(255, (x - 1, ground - 16), tile_mask(2, 1).point(lambda v: 255 if v > 100 else 0))
        return
    pen.rect(x + 1, ground - 4, 10, 1, 255)
    pen.rect(x + 2, ground - 3, 8, 3, 255)
    pen.rect(x + 3, ground - 2, 6, 1, "off")
    height = {"RUN": 5 + min(6, int(actor.session.elapsed or 0) // 15), "ASK": 9, "ERR": 7, "IDLE": 2}[status]
    sx = x + 6
    top = ground - 5 - height
    pen.rect(sx, top, 1, height, 255)
    for i, y in enumerate(range(top + 3, ground - 6, 3)):
        side = -1 if i % 2 else 1
        pen.dot(sx + side, y, 255)
        pen.dot(sx + side * 2, y - 1, 255)
    sway = SWAY[(k // 3) % 12]
    if status == "ERR":
        for dx, dy in ((1, 0), (2, 1), (3, 2), (3, 3)):
            pen.dot(sx + dx, top + dy, 255)
    else:
        pen.rect(sx - 1 + sway, top - 1, 3, 1, 255)
        pen.dot(sx + sway, top - 2, 255)
        if status == "RUN" and (k // 2) % 4 == 0:
            pen.dot(sx + 3, top - 3, 255)


def draw_mono(canvas, state, variant, t):
    """OLED / 透明玻璃 / Nano：黑底（不发光），角色是亮色剪影，眼睛是熄灭的孔。"""
    img, k = canvas.image, tick(t)
    pen = Pen(img)
    nano = variant["layout"] == "nano"
    acts = actors(state, 1 if nano else 4)
    if nano:
        acts = sorted(actors(state, 6), key=lambda a: R.PRIORITY[a.status])[:1] + []
        everyone = actors(state, 6)
    else:
        everyone = acts
    if not acts:
        acts = [SLEEPER]
    w, h = img.size
    ground = 35 if nano else 46
    # 天上：一小朵漂移的云（1 位线条）
    cx0 = (k // 3) % (w + 20) - 10
    cy0 = 3 if nano else 6
    if not nano:
        pen.rect(cx0 + 2, cy0, 7, 1, 255)
        pen.rect(cx0, cy0 + 1, 11, 1, 255)
        pen.rect(cx0 + 3, cy0 - 1, 4, 1, 255)
        pen.draw.ellipse((w - 18, 3, w - 9, 12), outline=255)
    cell = w // max(1, 1 if nano else len(acts))
    for i, actor in enumerate(acts):
        kk = k + i * 3
        left = 3 if nano else cell * i + (cell - 32) // 2 + 1
        y = ground - 16
        p = pose(actor, kk)
        draw_agent(pen, actor.kind, left, y, **p)
        overlay(pen, actor, left, y + p.get("dy", 0) if actor.status == "DONE" else y, kk)
        mono_plant(pen, left + 18, ground, actor, kk)
        if not nano:
            canvas.ascii(R.agent(actor.session)[0], (left + 3, 50, left + 20, 58))
            canvas.pixels(R.ICONS[actor.status], left + 17, 50) if (actor.status != "ASK" or (k // 3) % 2 == 0) else None
    pen.rect(0, ground, w, 1, 255)
    if nano:
        for j, other in enumerate(everyone[:8]):
            x = 3 + j * 5
            if other.status == "ASK" and (k // 3) % 2:
                continue
            pen.rect(x, 3, 3, 3, 255) if other.status in ("RUN", "ASK", "ERR") else pen.rect(x + 1, 4, 1, 1, 255)
