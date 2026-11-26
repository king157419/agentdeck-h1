"""Cue Mini 的原生像素布局。"""

from functools import lru_cache
from pathlib import Path
import logging
import os

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from cue_brief import brief, brief_request, short_label


# 柔和配色：饱和度压低、底色偏暖灰，避免荧光色压在纯黑上的刺眼感（用户 2026-11-25 要求）。
STATUS = {
    "RUN": "#86B08E", "ASK": "#D2AA66", "DONE": "#879FC6",
    "ERR": "#CD857B", "IDLE": "#7D8189",
}
AGENT = {
    "claude": ("CL", "#C8937A"), "codex": ("CX", "#7FAA95"),
    "deepseek": ("DS", "#8C99CC"), "other": ("AG", "#8A8E96"),
}
PRIORITY = {"ASK": 0, "ERR": 1, "RUN": 2, "DONE": 3, "IDLE": 4}
INK, MUTED = "#E3DFD7", "#9C988F"
BG, PANEL, FOCUS = "#131416", "#202226", "#2B2E33"
BADGE_INK = "#1C1D20"
# 屏上只写大致状态，不写命令原文（命令留在电脑上）。
STATE_WORDS = {"RUN": "运行中", "ASK": "等你批准", "DONE": "已完成", "ERR": "出错了", "IDLE": "空闲"}
STATE_SHORT = {"RUN": "运行", "ASK": "等你", "DONE": "完成", "ERR": "出错", "IDLE": "空闲"}
RISK_WORDS = {"HIGH": "高风险", "LOW": "低风险"}

# 点阵行按最高位在左编码。
ASCII = {
    "A": (14,17,17,31,17,17,17), "C": (14,17,16,16,16,17,14),
    "D": (30,17,17,17,17,17,30), "E": (31,16,16,30,16,16,31),
    "G": (14,17,16,23,17,17,14), "I": (31,4,4,4,4,4,31),
    "K": (17,18,20,24,20,18,17), "L": (16,16,16,16,16,16,31),
    "N": (17,25,21,19,17,17,17), "O": (14,17,17,17,17,17,14),
    "R": (30,17,17,30,20,18,17), "S": (15,16,16,14,1,1,30),
    "U": (17,17,17,17,17,17,14), "X": (17,17,10,4,10,17,17),
    "Y": (17,17,10,4,4,4,4), " ": (0,0,0,0,0,0,0),
    "+": (0,4,4,31,4,4,0), ".": (0,0,0,0,0,0,4),
    "0": (14,17,19,21,25,17,14), "1": (4,12,4,4,4,4,14),
    "2": (14,17,1,2,4,8,31), "3": (30,1,1,14,1,1,30),
    "4": (2,6,10,18,31,2,2), "5": (31,16,16,30,1,1,30),
    "6": (14,16,16,30,17,17,14), "7": (31,1,2,4,8,8,8),
    "8": (14,17,17,14,17,17,14), "9": (14,17,17,15,1,1,14),
}
ICONS = {
    "RUN": (8,12,14,15,14,12,8), "ASK": (4,14,14,4,4,0,4),
    "DONE": (0,1,3,22,28,8,0), "ERR": (17,27,14,4,14,27,17),
    "IDLE": (0,0,0,21,0,0,0),
}


@lru_cache
def font(size, mono=False, bold=False):
    # 宋体 12px 包含单色内嵌点阵，彩屏使用系统微软雅黑。
    family = "simsun.ttc" if mono else "msyhbd.ttc" if bold else "msyh.ttc"
    path = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / family
    return ImageFont.truetype(str(path), size)


class Canvas:
    def __init__(self, variant, background, overflows):
        self.image = Image.new("1" if variant["pixel_color"] else "RGB",
                               (variant["width"], variant["height"]), background)
        self.draw = ImageDraw.Draw(self.image)
        self.overflows = overflows
        self.round = variant["shape"] == "round"

    def check(self, value, bounds, box):
        x0, y0, x1, y1 = bounds
        left, top, right, bottom = box
        width, height = self.image.size
        inside = (max(0, left) <= x0 <= x1 <= min(width, right)
                  and max(0, top) <= y0 <= y1 <= min(height, bottom))
        if inside and self.round:
            radius = width / 2
            inside = all((x - radius) ** 2 + (y - radius) ** 2 <= radius ** 2
                         for x in (x0, x1) for y in (y0, y1))
        if not inside:
            message = f"{value!r} {bounds} 超出文字区域 {box}"
            if self.overflows is not None:
                self.overflows.append(message)
            logging.getLogger(__name__).warning(message)

    def text(self, value, box, color=INK, size=14, *, bold=False, center=False):
        if not value:
            return
        mono = self.image.mode == "1"
        face = font(size, mono, bold)
        left, top, right, _ = box

        def bbox(text):
            return face.getbbox(text, mode="1" if mono else "", anchor="lt")

        def fits(text):
            x0, _, x1, _ = bbox(text)
            return x1 - x0 <= right - left

        value = fit(value, fits)
        if not value:
            return
        x0, y0, x1, y1 = bbox(value)
        x = left + ((right - left - (x1 - x0)) // 2 if center else 0)
        self.check(value, (x, top, x + x1 - x0, top + y1 - y0), box)
        if mono:
            bitmap = face.getmask(value, mode="1", anchor="lt")
            mask = Image.frombytes("L", bitmap.size, bytes(bitmap))
            self.image.paste(color, (x, top), mask)
        else:
            self.draw.text((x - x0, top - y0), value, color, font=face, anchor="lt")

    def wrap(self, value, box, color, size, rows, step):
        x0, y, x1, y1 = box
        mono = self.image.mode == "1"
        face = font(size, mono)

        def fits(line):
            a, _, b, _ = face.getbbox(line, mode="1" if mono else "", anchor="lt")
            return b - a <= x1 - x0

        remaining = value.strip()
        for index in range(rows):
            if not remaining:
                break
            line = remaining
            if index < rows - 1 and not fits(line):
                low, high = 0, len(line)
                while low < high:
                    middle = (low + high + 1) // 2
                    if fits(line[:middle]):
                        low = middle
                    else:
                        high = middle - 1
                end = low
                space = line.rfind(" ", 0, end + 1)
                line = line[:space if space > 0 else end]
            self.text(line, (x0, y, x1, min(y + step, y1)), color, size)
            remaining = remaining[len(line):].lstrip()
            y += step

    def pixels(self, rows, x, y, scale=1, color=255):
        for line, bits in enumerate(rows):
            for column in range(5):
                if bits & (16 >> column):
                    left, top = x + column * scale, y + line * scale
                    self.draw.rectangle((left, top, left + scale - 1, top + scale - 1), fill=color)

    def ascii(self, value, box, color=255):
        x, y, right, _ = box
        value = fit(value, lambda s: len(s) * 6 - 1 <= right - x, "...")
        if value:
            self.check(value, (x, y, x + len(value) * 6 - 1, y + 7), box)
            for character in value:
                self.pixels(ASCII[character], x, y, color=color)
                x += 6


def fit(value, fits, ellipsis="…"):
    value = " ".join(str(value).split())
    if fits(value):
        return value
    if not fits(ellipsis):
        return ""
    left, right = 0, len(value)
    while left < right:
        middle = (left + right + 1) // 2
        if fits(value[:middle] + ellipsis):
            left = middle
        else:
            right = middle - 1
    return value[:left].rstrip() + ellipsis


def ordered(state):
    return sorted(state.sessions, key=lambda s: (PRIORITY[s.status], not s.focused))


def agent(session):
    return AGENT.get(session.agent, AGENT["other"])


def elapsed(session):
    seconds = max(0, int(session.elapsed or 0))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    return f"{seconds // 3600}h"


def doing(session):
    """这一行写的大致状态：运行中的写在干什么（"跑测试""改 auth.py"），其余写状态本身。"""
    if session.status == "RUN":
        return brief(session.tool, session.detail) if session.tool or session.detail else STATE_WORDS["RUN"]
    return short_label(session.detail) or STATE_WORDS[session.status]


def request(pending):
    """待批准请求的大致内容，例如“想强制推送代码”。"""
    return brief_request(pending.command, pending.tool)


def risk_color(pending, t):
    if pending.risk == "HIGH":
        return STATUS["ERR"] if int(t * 2) % 2 == 0 else "#9E655D"
    return STATUS["ASK"]


def idle(canvas, width, y):
    canvas.pixels(ICONS["IDLE"], width // 2 - 10, y - 34, 4,
                  255 if canvas.image.mode == "1" else STATUS["IDLE"])
    if canvas.image.mode == "1":
        canvas.text("Ready", (8, y, width - 8, y + 13), 255, 12, center=True)
        canvas.text("等你开工", (8, y + 14, width - 8, y + 27), 255, 12, center=True)
    else:
        canvas.text("Ready", (28, y, width - 28, y + 29), size=25, bold=True, center=True)
        canvas.text("等你开工", (28, y + 33, width - 28, y + 55), MUTED, 17, center=True)


def waiting_session(state):
    """审批对应的会话；找不到时返回 None。"""
    if not state.pending:
        return None
    return next((s for s in state.sessions if s.id == state.pending.session_id), None)


def approval(canvas, state, t, box, *, full=False):
    pending = state.pending
    x, y, right, bottom = box
    color = risk_color(pending, t)
    who = waiting_session(state)
    badge, brand = agent(who) if who else ("??", AGENT["other"][1])
    canvas.draw.rounded_rectangle((x, y, right - 1, bottom - 1), radius=9,
                                  outline=color, width=2)
    canvas.pixels(ICONS["ASK"], x + 12, y + 12, 2, color)
    risk = RISK_WORDS.get(pending.risk, pending.risk)
    if not full:
        # 竖屏：标题行写明是谁在等，第二行是它想做的事；命令原文留在电脑上。
        canvas.text(f"{badge} 等你批准 · {risk}", (x + 30, y + 12, right - 10, y + 31),
                    color, 15, bold=True)
        canvas.text(request(pending), (x + 12, y + 36, right - 12, y + 56), INK, 16, bold=True)
        canvas.text("去电脑上确认", (x + 12, y + 58, right - 12, bottom - 3), MUTED, 12)
        return
    canvas.text(f"等你批准 · {risk}", (x + 30, y + 12, right - 10, y + 31), color, 15, bold=True)
    # 方屏整屏审批：第二行是 agent 徽标 + 会话标题，让人一眼知道是谁在等。
    canvas.draw.rounded_rectangle((x + 12, y + 42, x + 40, y + 62), radius=4, fill=brand)
    canvas.text(badge, (x + 12, y + 46, x + 41, y + 60), BADGE_INK, 12, bold=True, center=True)
    title = (who.title or who.project) if who else ""
    canvas.text(title, (x + 48, y + 42, right - 12, y + 62), INK, 16, bold=True)
    canvas.text(request(pending), (x + 12, y + 92, right - 12, y + 120), INK, 22, bold=True)
    canvas.text("命令原文在电脑上，去那边确认", (x + 12, y + 132, right - 12, y + 150), MUTED, 13)


def tall(canvas, state, t):
    sessions = ordered(state)
    running = sum(s.status == "RUN" for s in sessions)
    waiting = sum(s.status == "ASK" for s in sessions)
    canvas.text("Cue", (10, 9, 73, 35), size=24, bold=True)
    canvas.text(f"运行 {running}    等待 {waiting}", (82, 13, 231, 35), MUTED, 14)
    canvas.draw.line((9, 38, 230, 38), fill=PANEL)
    y = 43
    if state.pending:
        approval(canvas, state, t, (8, y, 232, y + 76))
        y += 80
    elif not sessions:
        idle(canvas, 240, 139)
        return
    limit = min(6, (315 - y) // 43)
    for session in sessions[:limit]:
        badge, brand = agent(session)
        panel = FOCUS if session.focused else PANEL
        canvas.draw.rounded_rectangle((8, y, 231, y + 39), radius=5, fill=panel)
        canvas.draw.rectangle((8, y + 7, 10, y + 32), fill=STATUS[session.status])
        canvas.draw.rounded_rectangle((15, y + 7, 43, y + 31), radius=4, fill=brand)
        canvas.text(badge, (16, y + 13, 43, y + 29), BADGE_INK, 13, bold=True, center=True)
        canvas.text(session.title or session.project, (49, y + 4, 228, y + 21), size=15,
                    bold=session.focused)
        canvas.text(doing(session), (49, y + 23, 176, y + 38), MUTED, 12)
        canvas.text(elapsed(session), (183, y + 23, 227, y + 38), MUTED, 12, center=True)
        y += 43
    if len(sessions) > limit:
        canvas.text(f"+{len(sessions) - limit}", (202, y, 229, y + 14), MUTED, 11,
                    center=True)


def brighter(color):
    channels = (int(color[index:index + 2], 16) for index in (1, 3, 5))
    return tuple(min(255, round(channel * 1.18 + 8)) for channel in channels)


def square(canvas, state, t, holo):
    if state.pending:
        approval(canvas, state, t, (7, 7, 233, 233), full=True)
        return
    sessions = ordered(state)
    if not sessions:
        idle(canvas, 240, 102)
        return
    for index, session in enumerate(sessions[:4]):
        x, y = 8 + (index % 2) * 114, 8 + (index // 2) * 104
        badge, brand = agent(session)
        status = STATUS[session.status]
        if holo:
            brand, status = brighter(brand), brighter(status)
        canvas.draw.rounded_rectangle((x, y, x + 109, y + 97), radius=7,
                                      fill=None if holo else FOCUS if session.focused else PANEL,
                                      outline=status, width=2 if session.focused else 1)
        canvas.draw.rounded_rectangle((x + 8, y + 8, x + 32, y + 26), radius=3, fill=brand)
        canvas.text(badge, (x + 8, y + 12, x + 33, y + 25), BADGE_INK, 11,
                    bold=True, center=True)
        canvas.text(STATE_SHORT[session.status], (x + 40, y + 11, x + 102, y + 27), status, 12,
                    bold=True)
        canvas.text(session.title or session.project, (x + 8, y + 35, x + 102, y + 54),
                    size=15, bold=session.focused)
        canvas.text(doing(session) if session.status in ("RUN", "ASK", "ERR") else session.project,
                    (x + 8, y + 58, x + 102, y + 74), MUTED, 12)
        canvas.text(elapsed(session), (x + 8, y + 78, x + 102, y + 94), MUTED, 12)
    if len(sessions) > 4:
        canvas.text(f"+{len(sessions) - 4}", (8, 217, 232, 238), INK, 16, bold=True,
                    center=True)


def round_screen(canvas, state, t):
    sessions = ordered(state)
    step = 360 / max(1, len(sessions))
    for index, session in enumerate(sessions or [None]):
        start = -90 + index * step
        color = STATUS[session.status] if session else STATUS["IDLE"]
        canvas.draw.arc((5, 5, 234, 234), start + 3, start + step - 3, fill=color, width=8)
    if not sessions:
        idle(canvas, 240, 102)
        return
    session = next((s for s in sessions if state.pending and s.id == state.pending.session_id),
                   sessions[0])
    badge, brand = agent(session)
    status = risk_color(state.pending, t) if state.pending else STATUS[session.status]
    canvas.pixels(ICONS[session.status], 110, 49, 4, status)
    canvas.text(f"{badge} · {STATE_SHORT[session.status]}", (43, 83, 197, 105), brand, 17,
                bold=True, center=True)
    canvas.text(session.title or session.project, (25, 111, 215, 137), size=20, bold=True,
                center=True)
    if state.pending:
        canvas.text(request(state.pending), (40, 145, 200, 166), INK, 15, center=True)
    else:
        canvas.text(doing(session), (46, 145, 194, 163), MUTED, 14, center=True)
    canvas.text(RISK_WORDS.get(state.pending.risk, "") if state.pending else elapsed(session),
                (66, 177 if not state.pending else 182, 174, 203), status, 13, center=True)


def mono_screen(canvas, state, t):
    # OLED 不做大面积反色：普通 OLED 会烧屏，透明 OLED 会变成一整块蓝板、看不出透明。
    if state.pending:
        who = waiting_session(state)
        badge = agent(who)[0] if who else "??"
        if state.pending.risk != "HIGH" or int(t * 2) % 2 == 0:
            canvas.draw.rectangle((0, 0, 127, 63), outline=255)
        canvas.text(f"{badge} 等你批准 {RISK_WORDS.get(state.pending.risk, '')}", (4, 4, 124, 17), 255, 12)
        canvas.draw.line((4, 19, 123, 19), fill=255)
        canvas.text(request(state.pending), (4, 25, 124, 38), 255, 12)
        canvas.text("去电脑上确认", (4, 43, 124, 56), 255, 12)
        return
    sessions = ordered(state)
    if not sessions:
        idle(canvas, 128, 33)
        return
    canvas.text("Cue", (3, 2, 86, 14), 255, 12)
    canvas.text(f"+{len(sessions) - 3}" if len(sessions) > 3 else str(len(sessions)),
                (102, 2, 125, 14), 255, 12, center=True)
    canvas.draw.line((3, 15, 124, 15), fill=255)
    for index, session in enumerate(sessions[:3]):
        y = 17 + index * 15
        badge, _ = agent(session)
        if session.focused:
            # 焦点行只在最左边画一根竖条。
            canvas.draw.rectangle((0, y + 1, 1, y + 12), fill=255)
        canvas.pixels(ICONS[session.status], 4, y + 3)
        canvas.text(badge, (12, y + 1, 27, y + 14), 255, 12)
        canvas.text(session.title or session.project, (29, y + 1, 125, y + 14), 255, 12)


def nano(canvas, state, t):
    sessions = ordered(state)
    if not sessions:
        canvas.pixels(ICONS["IDLE"], 4, 8, 3)
        canvas.ascii("READY", (26, 16, 70, 24))
        return
    session = next((s for s in sessions if state.pending and s.id == state.pending.session_id),
                   sessions[0])
    t_high = state.pending and state.pending.risk == "HIGH"
    if not t_high or int(t * 2) % 2 == 0:
        canvas.pixels(ICONS[session.status], 4, 7, 3)
    badge, _ = agent(session)
    canvas.ascii(f"{badge} {session.status}", (26, 8, 72, 16))
    canvas.ascii(str(len(sessions)), (26, 23, 70, 31))


def render(state, variant, t, *, overflows=None, scene=None):
    """绘制观察者视角的原生帧，并按需记录文字越界。

    scene: "garden" / "stars" / "tide" / "town" 是氛围画面（cue_scenes），"panel" 是列表式面板；
    不指定时用 cue_scenes.DEFAULT_SCENE。
    """
    import cue_scenes

    scene = scene or cue_scenes.DEFAULT_SCENE
    layout = variant["layout"]
    holo = variant["mirror"]
    background = 0 if variant["pixel_color"] else "#000000" if holo else BG
    canvas = Canvas(variant, background, overflows)
    if scene != "panel":
        if scene not in cue_scenes.scenes_for(variant):
            scene = cue_scenes.DEFAULT_SCENE
        cue_scenes.draw(canvas, state, variant, t, scene)
    elif layout == "sq240":
        square(canvas, state, t, holo)
    else:
        layouts = {"tall240x320": tall, "round240": round_screen, "mono128": mono_screen,
                   "nano": nano}
        layouts[layout](canvas, state, t)
    if canvas.round:
        mask = Image.new("1", canvas.image.size)
        ImageDraw.Draw(mask).ellipse((0, 0, 239, 239), fill=255)
        canvas.image.paste("#000000", (0, 0, 240, 240), ImageChops.invert(mask))
    return canvas.image


def perceived_view(img, variant):
    """人眼看到的样子（RGBA）：单色屏上色；透明屏不亮的地方透明；圆屏外面透明。给网页用。"""
    if img.mode == "1":
        lit = Image.new("RGBA", img.size, variant["pixel_color"])
        off = (0, 0, 0, 0) if variant["transparent"] else (5, 8, 12, 255)
        view = Image.new("RGBA", img.size, off)
        view.paste(lit, mask=img)
        return view
    view = img.convert("RGBA")
    if variant["transparent"]:
        # 棱镜里黑色是透明的：按亮度给透明度，暗边自然变淡，看上去像发光的浮空画面。
        glow = img.convert("RGB").point(lambda value: min(255, value * 2))
        red, green, blue = glow.split()
        view.putalpha(ImageChops.lighter(ImageChops.lighter(red, green), blue))
    elif variant["shape"] == "round":
        mask = Image.new("L", img.size)
        ImageDraw.Draw(mask).ellipse((0, 0, img.width - 1, img.height - 1), fill=255)
        view.putalpha(mask)
    return view


def device_frame(img, variant):
    """应用设备光路需要的变换，保留观察者视角的原帧。"""
    return ImageOps.mirror(img) if variant["mirror"] else img
