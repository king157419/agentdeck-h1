# Agent 状态屏 v0.4：纯逻辑，不依赖硬件、系统时钟或 MicroPython 专有模块。
import flows
import flows_agy

VERSION = "0.4"
STATES = ("idle", "think", "tool", "wait", "done", "error")
PRIO = {"wait": 6, "error": 5, "tool": 3, "think": 2, "done": 1, "idle": 0}
WORD = {"idle": b"READY", "think": b"THINK", "tool": b"TOOL",
        "wait": b"WAIT!", "done": b"DONE", "error": b"ERROR"}
AGENT = {"cc": b"Claude", "cx": b"Codex", "ds": b"DSK"}
MAXSESS = 8
NAME_LIMIT = 24
FOCUS_MS = 60000
REINIT_MS = 5 * 60 * 1000
TTL = {"idle": 15 * 60, "done": 15 * 60, "think": 3 * 3600,
       "tool": 3 * 3600, "wait": 12 * 3600, "error": 3600}

# 每张图为 10×16；第 5/6 列和第 8/9 行之间有字符格的物理间隙。
ART = {
    "cc": (
        # 小螃蟹：方块身体、两只深色眼睛、两侧伸出的钳子、四条腿
        "..........", "..........", "..######..", ".########.",
        ".########.", ".#.####.#.", ".#.####.#.", "##########",
        "##########", ".########.", ".########.", ".########.",
        ".#.#..#.#.", ".#.#..#.#.", ".#.#..#.#.", ".........."),
    "cx": (
        # 终端小人：粗标题栏的窗口，里面是 > 和 _，下面两只脚
        "..........", ".########.", ".########.", ".#......#.",
        ".#......#.", ".#.#....#.", ".#..#...#.", ".#...#..#.",
        ".#..#...#.", ".#.#.##.#.", ".#......#.", ".########.",
        "..##..##..", "..##..##..", ".###..###.", ".........."),
    "ds": (
        # 鲸鱼：头朝右，头顶喷水，左边翘起的尾巴，右边一只深色眼睛
        "..........", ".....#.#..", "......#...", "......#...",
        "#.#.......", ".#..####..", ".#.######.", ".########.",
        ".######.##", ".#########", "..#######.", "...#####..",
        "..........", "..........", "..........", ".........."),
    "robot": (
        ".########.", "##########", "#..####..#", "#..####..#",
        "##########", "###....###", ".########.", "...####...",
        "..######..", ".########.", "#.######.#", "#.######.#",
        "..######..", "..##..##..", "..##..##..", ".###..###."),
    "sleep": (
        ".########.", "##########", "##########", "#..####..#",
        "##########", "###....###", ".########.", "...####...",
        "..######..", ".########.", "#.######.#", "#.######.#",
        "..######..", "..##..##..", "..##..##..", ".###..###."),
    "wait": (
        "..........", "...####...", "...####...", "...####...",
        "...####...", "...####...", "...####...", "...####...",
        "...####...", "....##....", "..........", "..........",
        "...####...", "...####...", "..........", ".........."),
    "done": (
        "..........", "..........", "........##", ".......###",
        ".......###", "......###.", "......###.", ".....###..",
        "##...###..", "###.###...", ".######...", "..####....",
        "...##.....", "..........", "..........", ".........."),
    "error": (
        "..........", "##......##", "###....###", ".###..###.",
        "..######..", "...####...", "...####...", "....##....",
        "...####...", "..######..", ".###..###.", "###....###",
        "##......##", "..........", "..........", ".........."),
}


# 待机舞蹈：每个角色 4 帧，每帧 450 毫秒；只动四肢和附件，身体基本不动。
DANCE = {
    # 小螃蟹：左钳举起 / 平放 / 右钳举起 / 平放，腿轮流抬起
    "cc": (
        ("#.#.......", "###.......", ".#######..", ".########.",
         ".########.", ".#.####.#.", ".#.####.#.", ".#########",
         ".#########", ".########.", ".########.", ".########.",
         ".#.#..#.#.", ".#.#..#.#.", "......#.#.", ".........."),
        ("..........", "..........", "..######..", ".########.",
         ".########.", ".#.####.#.", ".#.####.#.", "##########",
         "##########", ".########.", ".########.", ".########.",
         ".#.#..#.#.", ".#.#..#.#.", ".#.#..#.#.", ".........."),
        (".......#.#", ".......###", "..#######.", ".########.",
         ".########.", ".#.####.#.", ".#.####.#.", "#########.",
         "#########.", ".########.", ".########.", ".########.",
         ".#.#..#.#.", ".#.#..#.#.", ".#.#......", ".........."),
        ("..........", "..........", "..######..", ".########.",
         ".########.", ".#.####.#.", ".#.####.#.", "##########",
         "##########", ".########.", ".########.", ".########.",
         ".#.#..#.#.", ".#.#..#.#.", ".#.#..#.#.", ".........."),
    ),
    # 终端小人：窗口左倾 / 站直 / 右倾 / 站直，脚轮流抬起，_ 光标闪烁
    "cx": (
        ("..........", "########..", "########..", "#......#..",
         "#......#..", "#.#....#..", "#..#...#..", "#...#..#..",
         "#..#...#..", "#.#.##.#..", "#......#..", "########..",
         "..##..##..", "......##..", "......###.", ".........."),
        ("..........", ".########.", ".########.", ".#......#.",
         ".#......#.", ".#.#....#.", ".#..#...#.", ".#...#..#.",
         ".#..#...#.", ".#.#.##.#.", ".#......#.", ".########.",
         "..##..##..", "..##..##..", ".###..###.", ".........."),
        ("..........", "..########", "..########", "..#......#",
         "..#......#", "..#.#....#", "..#..#...#", "..#...#..#",
         "..#..#...#", "..#.#....#", "..#......#", "..########",
         "..##..##..", "..##......", ".###......", ".........."),
        ("..........", ".########.", ".########.", ".#......#.",
         ".#......#.", ".#.#....#.", ".#..#...#.", ".#...#..#.",
         ".#..#...#.", ".#.#....#.", ".#......#.", ".########.",
         "..##..##..", "..##..##..", ".###..###.", ".........."),
    ),
    # 鲸鱼：尾巴上摆 / 平 / 下摆，喷水 小 -> 高 -> 分叉 -> 小
    "ds": (
        ("..........", "..........", "#.#.......", ".#........",
         ".#....#...", ".#..####..", ".#.######.", ".########.",
         ".######.##", ".#########", "..#######.", "...#####..",
         "..........", "..........", "..........", ".........."),
        ("......#...", "......#...", "......#...", "......#...",
         "#.#...#...", ".#..####..", ".#.######.", ".########.",
         ".######.##", ".#########", "..#######.", "...#####..",
         "..........", "..........", "..........", ".........."),
        (".....#.#..", "......#...", "......#...", "......#...",
         "......#...", "#.#.####..", ".#.######.", ".########.",
         ".######.##", ".#########", "..#######.", "...#####..",
         "..........", "..........", "..........", ".........."),
        ("..........", "..........", "......#...", "......#...",
         "#.#...#...", ".#..####..", ".#.######.", ".########.",
         ".######.##", ".#########", "..#######.", "...#####..",
         "..........", "..........", "..........", ".........."),
    ),
}


def shift(bitmap, dx=0, dy=0):
    """平移点阵，超出边界的像素丢弃，空位补暗；四个方向共用此函数。"""
    return tuple("".join(bitmap[y - dy][x - dx]
                         if 0 <= y - dy < 16 and 0 <= x - dx < 10 else "."
                         for x in range(10)) for y in range(16))


def to_glyphs(bitmap):
    """依次返回左上、右上、左下、右下四个字符。"""
    return tuple(bytes(sum((1 << (4 - x)) if bitmap[y + row][x + col] == "#" else 0
                           for x in range(5)) for y in range(8))
                 for row, col in ((0, 0), (0, 5), (8, 0), (8, 5)))


# 开机一次性转换；动画期间只选择已有字节串。
FRAMES = {}
for _key, _art in ART.items():
    FRAMES[_key] = (to_glyphs(_art), to_glyphs(shift(_art, dy=-1)),
                    to_glyphs(shift(_art, dy=1)), to_glyphs(shift(_art, dx=-1)),
                    to_glyphs(shift(_art, dx=1)))

# 待机舞蹈帧；未知工具（机器人）用平移帧凑成四帧。
DANCE_FRAMES = {_key: tuple(to_glyphs(_f) for _f in _frames) for _key, _frames in DANCE.items()}
DANCE_FRAMES["robot"] = tuple(to_glyphs(shift(ART["robot"], dx=_dx)) for _dx in (0, -1, 0, 1))

I_WAIT = (b"\x04\x0e\x0e\x0e\x04\x00\x04\x00",
          b"\x1f\x11\x15\x15\x11\x15\x1f\x00")
I_DONE = b"\x00\x01\x03\x16\x1c\x08\x00\x00"
I_ERR = b"\x00\x1b\x0e\x04\x0e\x1b\x00\x00"
I_SPIN = (b"\x00\x04\x04\x04\x04\x04\x00\x00",
          b"\x00\x10\x08\x04\x02\x01\x00\x00",
          b"\x00\x00\x00\x1f\x00\x00\x00\x00",
          b"\x00\x01\x02\x04\x08\x10\x00\x00")

# 待机动画：没有会话在忙、也没有新动静一段时间后进入。各款效果和原理在 flows.py。
SAVER_MS = 60000                  # 安静多久后进入；串口命令 saver on|off|now|<秒> 可改
BUSY = ("think", "tool", "wait", "error")
# 轮播顺序按 agy 第三轮评审的排名，前三款是推荐的。flows_agy 里的是 agy 设计的。
STYLES = [flows.Deep, flows.Swell, flows_agy.Roar, flows_agy.Pulse, flows_agy.Curl,
          flows.Tide, flows_agy.Surge, flows_agy.Braid]
SAVER_STYLE = 0                   # 默认款式：0 = 全部轮播（挑选期间），n = 固定第 n 款，(a, b, …) = 只轮播这几款；
                                  # 串口命令 saver style 可临时改
CYCLE_MS = 20000                  # 轮播时每款播放多久
LABEL_MS = 2500                   # 轮播时每款开头在左上角显示编号和名字多久
FILL_MS = 50                      # 新画面从左往右铺过来，每格 50 毫秒
TICK = 0xDA                       # 用满 8 个自定义字符的款式，右下角对勾改用字库里像对勾的“ﾚ”


def clean(text, limit=NAME_LIMIT):
    return bytes(47 if ord(c) == 92 else ord(c) if 32 <= ord(c) < 126 else 63
                 for c in text)[:limit]


def marquee(name, width, elapsed):
    """往返滚动：两端各停两秒，中间每四百毫秒一格。"""
    distance = len(name) - width
    if distance <= 0:
        return name
    # 第一格在暂停结束时移动，最后一格抵达后立即开始另一端的两秒暂停。
    travel = (distance - 1) * 400
    phase = elapsed % (4000 + 2 * travel)
    if phase < 2000:
        offset = 0
    elif phase < 2000 + travel:
        offset = min(distance, 1 + (phase - 2000) // 400)
    elif phase < 4000 + travel:
        offset = distance
    else:
        offset = max(0, distance - 1 - (phase - 4000 - travel) // 400)
    return name[offset:offset + width]


class UI:
    def __init__(self, lcd, led):
        self.lcd, self.led = lcd, led
        self.sess, self.order = {}, []
        self.focus_target, self.focus_at = None, 0
        self.sequence = 0
        self.rows = [b" " * 16, b" " * 16]
        self.glyphs = [None] * 8
        self.scroll_context, self.scroll_at = None, 0
        self.saver_ms, self.saver_now = SAVER_MS, False
        self.active_at, self.flow = 0, None
        self.style, self.turn = SAVER_STYLE, -1      # turn：当前（轮播中）是第几款，从 0 数
        self.flow_at, self.flow_old = 0, None

    def pick(self, word):
        """saver style 的参数：all 或 0、编号、名字（不分大小写），或用逗号隔开的几款，如 2,4,swell。"""
        if "," in word:
            picks = tuple(self.pick(w) for w in word.split(",") if w)
            return picks if picks and all(isinstance(n, int) and n > 0 for n in picks) else None
        if word in ("all", "0"):
            return 0
        if word.isdigit() and 1 <= int(word) <= len(STYLES):
            return int(word)
        for i, cls in enumerate(STYLES):
            if cls.NAME.lower() == word:
                return i + 1
        return None

    def pool(self):
        """这次要轮播的几款（从 0 数）。"""
        if self.style == 0:
            return list(range(len(STYLES)))
        if isinstance(self.style, int):
            return [self.style - 1]
        return sorted(set(n - 1 for n in self.style))

    def style_name(self):
        if self.style == 0:
            return "all"
        if isinstance(self.style, int):
            return "%d %s" % (self.style, STYLES[self.style - 1].NAME)
        return ",".join(str(n) for n in self.style)

    def start_flow(self, now):
        # 新的一款从左往右铺过来，盖住屏上原有的字；自定义字符马上改作他用，原来用它们的格子先清空。
        pool = self.pool()
        later = [i for i in pool if i > self.turn]
        self.turn = later[0] if later else pool[0]
        self.flow, self.flow_at = STYLES[self.turn](now), now
        self.flow_old = [bytes(c if c >= 8 else 32 for c in row) for row in self.rows]

    def wake(self, now):
        # 新会话、状态变化、焦点变化、clear 才算有动静；同状态续期和焦点心跳不算。
        self.active_at, self.saver_now = now, False

    def saver_due(self, now):
        if any(self.sess[k][1] in BUSY for k in self.order):
            return False
        return self.saver_now or (self.saver_ms is not None and now - self.active_at >= self.saver_ms)

    def invalidate(self):
        # 屏幕重新初始化后，CGRAM 和两行内容都必须恢复。
        self.glyphs = [None] * 8

    def glyph(self, idx, rows):
        if self.glyphs[idx] != rows:
            self.lcd.glyph(idx, rows)
            self.glyphs[idx] = rows

    def show(self, row, data):
        self.rows[row] = (bytes(data) + b" " * 16)[:16]
        self.lcd.show(row, self.rows[row])

    def drop(self, key):
        self.sess.pop(key, None)
        if key in self.order:
            self.order.remove(key)

    def handle(self, line, now):
        # 串口可能收到任意坏行；协议错误只回 err，不能打断主循环。
        try:
            return self._handle(line, now)
        except Exception:
            return "err bad command"

    def _handle(self, line, now):
        parts = line.strip().split()
        if not parts:
            return None
        cmd = parts[0].lower()
        if cmd == "set":
            if len(parts) < 3:
                return "err set: usage: set <key> <state> [name]"
            key, state = parts[1], parts[2].lower()
            if state not in PRIO:
                return "err set: bad state '%s' (%s)" % (state, "|".join(STATES))
            old = self.sess.get(key)
            if old is None:
                if len(self.order) >= MAXSESS:
                    candidates = [k for k in self.order if self.sess[k][1] in ("idle", "done")]
                    if not candidates:
                        return "err set: full (%d sessions)" % MAXSESS
                    self.drop(min(candidates, key=lambda k: self.sess[k][2]))
                self.order.append(key)
            name = clean(" ".join(parts[3:])) if len(parts) > 3 else (old[0] if old else clean(key))
            since = old[3] if old and old[1] == state else now
            self.sequence += 1
            self.sess[key] = [name, state, now, since, self.sequence]
            if old is None or old[1] != state:
                self.wake(now)
            return "ok set %s %s" % (key, state)
        if cmd == "focus":
            if len(parts) != 2:
                return "err focus: usage: focus <key|cc|cx|ds|->"
            target = None if parts[1] == "-" else parts[1]
            if target != self.focus_target:
                self.wake(now)
            self.focus_target = target
            self.focus_at = now
            return "ok focus %s" % parts[1]
        if cmd == "saver":
            words = [w.lower() for w in parts[1:]]
            if words[:1] == ["style"] and len(words) <= 2:
                if len(words) == 2:
                    pick = self.pick(words[1])
                    if pick is None:
                        return "err saver: style must be all, 1-%d, a name, or several like 2,4,6" % len(STYLES)
                    self.style, self.flow = pick, None
                playing = " (now %d %s)" % (self.turn + 1, self.flow.NAME) if self.flow is not None else ""
                return "ok saver style %s%s; %s" % (
                    self.style_name(), playing, " ".join("%d=%s" % (i + 1, c.NAME) for i, c in enumerate(STYLES)))
            arg = words[0] if len(words) == 1 else "" if not words else None
            if arg == "now":
                self.saver_now = True
            elif arg == "off":
                self.saver_ms, self.saver_now = None, False
            elif arg == "on":
                self.saver_ms = SAVER_MS
            elif arg and arg.isdigit() and 5 <= int(arg) <= 3600:
                self.saver_ms = int(arg) * 1000
            elif arg != "":
                return "err saver: usage: saver [on|off|now|<5-3600 seconds>|style [all|<n>|<name>]]"
            busy = any(self.sess[k][1] in BUSY for k in self.order)
            return "ok saver %s%s%s" % ("off" if self.saver_ms is None else "%ds" % (self.saver_ms // 1000),
                                        " now" if self.saver_now else "", " (busy)" if busy else "")
        if cmd == "end":
            if len(parts) != 2:
                return "err end: usage: end <key>"
            if parts[1] not in self.sess:
                return "err end: no such session '%s'" % parts[1]
            self.drop(parts[1])
            return "ok end %s" % parts[1]
        if cmd in ("clear", "list", "ping", "dump") and len(parts) != 1:
            return "err %s: unexpected arguments" % cmd
        if cmd == "clear":
            count = len(self.order)
            self.sess.clear()
            del self.order[:]
            self.wake(now)
            return "ok clear %d" % count
        if cmd == "list":
            return "\n".join(["ok list n=%d" % len(self.order)] +
                             ["  %s %s %s" % (k, self.sess[k][1], self.sess[k][0].decode())
                              for k in self.order])
        if cmd == "ping":
            return "ok pong agent-lcd %s sessions=%d" % (VERSION, len(self.order))
        if cmd == "dump":
            h = lambda data: "".join("%02x" % c for c in data)
            return "ok dump %s %s %s" % (h(self.rows[0]), h(self.rows[1]),
                    " ".join(h(g) if g is not None else "-" for g in self.glyphs))
        return "err unknown command '%s' (set|end|clear|list|ping|dump|focus|saver)" % cmd

    def expire(self, now):
        for key in list(self.order):
            if now - self.sess[key][2] > TTL[self.sess[key][1]] * 1000:
                self.drop(key)
        if self.focus_target is not None and now - self.focus_at >= FOCUS_MS:
            self.focus_target = None

    def rank(self, key, now):
        session = self.sess[key]
        return 4 if session[1] == "done" and now - session[3] < 5000 else PRIO[session[1]]

    def choose(self, now):
        self.expire(now)
        if self.focus_target is not None:
            if self.focus_target in AGENT:
                keys = [k for k in self.order if k[:2] == self.focus_target]
                return max(keys, key=lambda k: (self.sess[k][2], self.sess[k][4])) if keys else None
            return self.focus_target if self.focus_target in self.sess else None
        if not self.order:
            return None
        top = max(self.rank(k, now) for k in self.order)
        keys = [k for k in self.order if self.rank(k, now) == top]
        return keys[(now // 3000) % len(keys)]

    def ribbon(self, now):
        if len(self.order) < 2:
            return b""
        icons = {"idle": 46, "think": 7, "tool": 62 if (now // 200) % 2 else 126,
                 "wait": 4 if (now // 400) % 2 == 0 else 32, "done": 5, "error": 6}
        return bytes(icons[self.sess[k][1]] for k in self.order)

    def draw_flow(self, now):
        flow = self.flow
        for idx, rows in enumerate(flow.glyphs(now)):
            self.glyph(idx, rows)
        shown = (now - self.flow_at) // FILL_MS + 1      # 新画面已经铺到第几格
        frame = flow.rows(now)
        rows = [bytearray(code if c < shown else self.flow_old[r][c]
                          for c, code in enumerate(frame[r])) for r in (0, 1)]
        if len(self.pool()) > 1 and now - self.flow_at < LABEL_MS:
            label = ("%d %s " % (self.turn + 1, flow.NAME)).encode()
            for i in range(len(label)):
                rows[0][i] = label[i]
        if any(self.sess[k][1] == "done" for k in self.order):
            if flow.SLOTS <= 7:                          # 有会话已完成：右下角留一个对勾
                self.glyph(7, I_DONE)
                rows[1][15] = 7
            else:
                rows[1][15] = TICK
        self.show(0, rows[0])
        self.show(1, rows[1])
        self.led(0)

    def render(self, now):
        key = self.choose(now)
        if self.saver_due(now):
            if self.flow is None or (now - self.flow_at >= CYCLE_MS and len(self.pool()) > 1):
                self.start_flow(now)
            self.draw_flow(now)
            return
        self.flow = None
        self.glyph(4, I_WAIT[(now // 400) % 2])
        self.glyph(5, I_DONE)
        self.glyph(6, I_ERR)
        self.glyph(7, I_SPIN[(now // 250) % 4])
        focused = self.focus_target is not None
        prefix = key[:2] if key else self.focus_target[:2] if focused else "robot"
        mascot = prefix if prefix in AGENT else "robot"
        name, state, age = b"ready to work", "idle", 0
        if key is not None:
            name, state, updated, since, seq = self.sess[key]
            age = max(0, now - since)
        frame = FRAMES[mascot][0]
        word = WORD[state]
        suffix = b""
        if key is None and not focused:
            frame = FRAMES["sleep"][0]
            heading = b"Agent Monitor"
        else:
            if state == "idle":
                frame = DANCE_FRAMES[mascot][(now // 450) % 4]
            elif state == "think":
                frame = FRAMES[mascot][1 + (age // 600) % 2]
                suffix = b"\x07"
            elif state == "tool":
                frame = FRAMES[mascot][3 + (age // 200) % 2]
                suffix = b">" if (age // 200) % 2 == 0 else b"\x7e"
            elif state == "wait":
                if (age // 400) % 2 == 0:
                    frame = FRAMES["wait"][0]
                else:
                    word = b">YOU<"
            elif state == "done":
                if age < 3000:
                    frame = FRAMES["done"][0]
                else:
                    suffix = b"\x05"
            elif state == "error" and (age // 500) % 2 == 0:
                frame = FRAMES["error"][0]
            heading = AGENT.get(prefix, b"Agent") + b" " + word + suffix
        for idx in range(4):
            self.glyph(idx, frame[idx])
        self.show(0, b"\x00\x01 " + heading)
        tail = self.ribbon(now)
        if not tail and key is not None and state != "idle":
            seconds = age // 1000
            tail = ("%ds" % seconds if seconds < 60 else "%dm" % (seconds // 60)
                    if seconds < 3600 else "%dh" % (seconds // 3600)).encode()
        width = 13 - len(tail) - (1 if tail else 0)
        context = (key, name, width)
        if context != self.scroll_context:
            self.scroll_context, self.scroll_at = context, now
        text = marquee(name, width, now - self.scroll_at)
        self.show(1, b"\x02\x03 " + text + b" " * (13 - len(text) - len(tail)) + tail)
        alert = state in ("wait", "error") or any(self.sess[k][1] == "wait" for k in self.order)
        self.led((now // 400) % 2 if alert else 0)
