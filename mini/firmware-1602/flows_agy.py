# 待机动画：agy（Gemini 4 Carbon）设计的五款，接口和原理同 flows.py。
# 单独成一个文件，板子导入时分开编译，省内存。简报见 research/briefs/2026-11-25-flow-agy.md 和 -agy-2.md；
# Claude 只改过两处：Pulse 的缓存改成用到时才算；Roar 的下半行按 agy 第三轮评审改成大水泡。
from flows import *


class Surge(Style):
    """洪峰水墙：一堵横跨两行的白花花潮头从左往右席卷整屏。墙前上排留空、下排是贴底疾驰的浅滩白沫；圆弧泡沫潮头携飞溅水珠逐像素推进，卷过处整屏化作翻涌的白色洪流，潮尾斜坡退去后下一波洪峰又从左端涌入。"""
    NAME = "SURGE"
    SLOTS = 7
    LM = (0, 16, 24, 28, 30, 31)
    RM = (0, 1, 3, 7, 15, 31)

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = [bytearray(16), bytearray(16)]
        rng = self.rng
        self.eddy = [dashes(10, rng, (2, 3), (4, 7)) for _ in range(2)]
        self.bub = [dashes(10, rng, (2, 3), (4, 7)) for _ in range(2)]
        self.glyphs(now)

    def glyphs(self, now):
        t = self.age(now)
        pos = (t * 22 // 1000) % 100
        tail = (pos - 53) % 100
        oc = 16 * t // 1000
        of0, of1 = 25 * t // 1000, 19 * t // 1000
        ob0, ob1 = 29 * t // 1000, 21 * t // 1000
        e0, e1 = rot(self.eddy[0], of0, 10, 1023), rot(self.eddy[1], of1, 10, 1023)
        e0s, e1s = rot(self.eddy[0], of0 + 1, 10, 1023), rot(self.eddy[1], of1 + 1, 10, 1023)
        b0, b1 = rot(self.bub[0], ob0, 10, 1023), rot(self.bub[1], ob1, 10, 1023)
        top10 = [
            rot(0x3DC, oc, 10, 1023),
            1023,
            1023 & ~e0,
            1023 & ~e0s,
            1023,
            1023 & ~e1,
            1023 & ~e1s,
            1023,
        ]
        bot10 = [1023, 1023 & ~b0, 1023 & ~b0, 1023, 1023, 1023 & ~b1, 1023 & ~b1, 1023]
        tc = cut(top10, 10)
        bc = cut(bot10, 10)
        low = bytes((0, 0, rot(28, 19 * t // 1000, 5, 31), 31, 31,
                     31 & ~rot(12, 27 * t // 1000, 5, 31), 31, 31))
        cn = pos // 5 if pos < 80 else -1
        ct = tail // 5 if tail < 80 else -1
        if cn >= 0:
            w = (pos % 5) + 1
            base = tc[cn & 1]
            sp = (16 >> (w + 1)) if w <= 3 else 0
            nose = bytes((
                base[0] & self.LM[w - 2 if w > 2 else 0],
                base[1] & self.LM[w - 1],
                base[2] & self.LM[w],
                (base[3] & self.LM[w]) | sp,
                base[4] & self.LM[w],
                (base[5] & self.LM[w]) | sp,
                base[6] & self.LM[w],
                base[7] & self.LM[w],
            ))
        else:
            nose = b"\x00" * 8
        if ct >= 0:
            k = 5 - (tail % 5)
            base = tc[ct & 1]
            wake = bytes((
                base[0] & self.RM[k - 3 if k > 3 else 0],
                base[1] & self.RM[k - 2 if k > 2 else 0],
                base[2] & self.RM[k - 1],
                base[3] & self.RM[k - 1],
                base[4] & self.RM[k],
                base[5] & self.RM[k],
                base[6] & self.RM[k],
                base[7] & self.RM[k],
            ))
        else:
            wake = b"\x00" * 8
        r0, r1 = self.layout[0], self.layout[1]
        for c in range(16):
            r0[c] = 5 if c == cn else 6 if c == ct else (c & 1) if (pos - 5 * c) % 100 < 54 else 32
            r1[c] = (2 + (c & 1)) if (pos + 5 - 5 * c) % 100 < 59 else 4
        return tc + bc + [low, nose, wake]


class Curl(Style):
    """北斋卷浪：横跨两行的厚重白浪一边向右推进，一边历经陡起、探出白色浪爪、卷出中空蓝管到拍落炸开白沫的八拍循环；浪腹与深水层还有更快的成团气泡向右疾冲，卷唇边缘保持利落不碎。"""
    NAME = "CURL"
    SLOTS = 6
    CACHE = []
    FRAMES = (
        (
            ".....####......",
            "....#######....",
            "...########....",
            "...#########...",
            "..##########...",
            "..##########...",
            ".###########...",
            ".##########....",
            "###########....",
            "############..#",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            ".....#####.....",
            "....########...",
            "...##########..",
            "..###########..",
            "..###########..",
            ".#########.##..",
            ".#########.....",
            ".########......",
            "#########......",
            "##########....#",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            ".....######....",
            "....#########..",
            "...###########.",
            "..############.",
            "..#######..###.",
            ".#######....##.",
            ".#######.....#.",
            "########.......",
            "#########......",
            "##########....#",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            "......#####....",
            "....#########..",
            "...###########.",
            "..############.",
            "..######...###.",
            ".######.....###",
            ".######.....##.",
            "#######......#.",
            "########....##.",
            "#########..####",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            "......#####....",
            "....#########..",
            "...###########.",
            "..############.",
            ".#######....###",
            ".######.....###",
            "#######.....###",
            "########...####",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            "...............",
            ".....######....",
            "...##########..",
            "..############.",
            ".########..####",
            "########...####",
            "########..#####",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            "...............",
            ".....####..#...",
            "....#######....",
            "...#########.#.",
            "..############.",
            ".#############.",
            ".###########.##",
            "############...",
            "#############..",
            "##############.",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
        (
            "......##.......",
            "....######.....",
            "...########....",
            "...#########...",
            "..##########...",
            "..###########..",
            ".###########...",
            ".###########...",
            "############...",
            "#############.#",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
            "###############",
        ),
    )

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(3, 3)
        if not Curl.CACHE:
            for art in Curl.FRAMES:
                body = [bits(15, lambda x, r=art[y]: r[x] == "#") for y in range(16)]
                core = [body[y] & body[y - 1 if y > 0 else 0] & body[y + 1 if y < 15 else 15]
                        & rot(body[y], 1, 15, F15) & rot(body[y], 14, 15, F15) for y in range(16)]
                Curl.CACHE.append((body, core))
        rng = self.rng
        self.foam = [dashes(15, rng, (1, 2), (6, 11)) for _ in range(10)]
        self.bub = [dashes(15, rng, (2, 3), (4, 8)) for _ in range(2)]

    def glyphs(self, now):
        t = self.age(now)
        body, core = Curl.CACHE[(t // 260) & 7]
        off = 11 * t // 1000
        of = 18 * t // 1000
        b0 = rot(self.bub[0], 23 * t // 1000, 15, F15)
        b1 = rot(self.bub[1], 17 * t // 1000, 15, F15)
        out = []
        for y in range(16):
            row = rot(body[y], off, 15, F15)
            if 2 <= y < 10:
                row &= ~(rot(core[y], off, 15, F15) & rot(self.foam[y], of, 15, F15))
            elif y in (11, 12):
                row &= ~b0
            elif y in (14, 15):
                row &= ~b1
            out.append(row & F15)
        return cut(out[:8], 15) + cut(out[8:], 15)


class Braid(Style):
    """交织洪流：两股粗壮的白色数据浪带横跨两行上下穿梭，以不同流速向右奔涌并周期性开合缠绕；前股以清晰暗影切过后股上方，每股内部都有顺着弯曲浪道疾驰的脉冲水纹，外缘溅起浪花。"""
    NAME = "BRAID"
    SLOTS = 6
    CACHE = []

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(3, 3)
        if not Braid.CACHE:
            ya = [6.2 - 4.2 * math.sin(2.0 * math.pi * x / 15.0) for x in range(15)]
            yb = [9.0 + 4.2 * math.sin(2.0 * math.pi * x / 15.0) for x in range(15)]
            for y in range(16):
                Braid.CACHE.append((
                    bits(15, lambda x, y=y: abs(y - ya[x]) <= 3.9),
                    bits(15, lambda x, y=y: abs(y - ya[x]) <= 0.65),
                    bits(15, lambda x, y=y: 3.9 < abs(y - ya[x]) <= 5.2),
                    bits(15, lambda x, y=y: 3.9 < abs(y - ya[x]) <= 5.5 and (y < 2 or y >= 14)),
                    bits(15, lambda x, y=y: abs(y - yb[x]) <= 3.9),
                    bits(15, lambda x, y=y: abs(y - yb[x]) <= 0.65),
                ))
        rng = self.rng
        self.pa = dashes(15, rng, (2, 4), (3, 6))
        self.pb = dashes(15, rng, (2, 4), (3, 6))
        self.spray = [dashes(15, rng, (1, 2), (3, 7)) for _ in range(4)]

    def glyphs(self, now):
        t = self.age(now)
        oa, ob = 16 * t // 1000, 9 * t // 1000
        ma = rot(self.pa, 26 * t // 1000, 15, F15)
        mb = rot(self.pb, 19 * t // 1000, 15, F15)
        ps = 12 * t // 1000
        out = []
        for y in range(16):
            ca, ga, sa, fa, cb, gb = Braid.CACHE[y]
            ra = rot(ca, oa, 15, F15) & ~(rot(ga, oa, 15, F15) & ma)
            rb = rot(cb, ob, 15, F15) & ~(rot(gb, ob, 15, F15) & mb) & ~rot(sa, oa, 15, F15)
            sp = (rot(fa, oa, 15, F15) & rot(self.spray[y if y < 2 else y - 12], ps, 15, F15)) if (y < 2 or y >= 14) else 0
            out.append((ra | rb | sp) & F15)
        return cut(out[:8], 15) + cut(out[8:], 15)


class Pulse(Style):
    """惊涛脉动：横跨两行的海面按四秒半一呼一吸蓄力扑岸——低谷时圆缓涌浪沉入下排微移蓄势，随即整片海面猛然拔起并加速成陡峭白壁直扑顶行，拍落瞬间灌满浪谷化作漫屏白沫奔涌向前，水体内部嵌三层前倾大暗涡在慢屏上依然分明，退吸减速后再起下一拍。"""
    NAME = "PULSE"
    SLOTS = 6
    BEAT = 4500
    STEPS = (
        (6.2, 3.1, 0.68, 0), (4.6, 3.7, 0.75, 0), (3.3, 3.5, 0.82, 1), (2.3, 2.5, 0.84, 1),
        (1.9, 1.5, 0.78, 1), (2.4, 1.7, 0.72, 1), (3.2, 2.2, 0.66, 0), (4.3, 2.5, 0.60, 0),
        (5.4, 2.6, 0.56, 0), (6.5, 2.6, 0.53, 0), (7.4, 2.5, 0.50, 0), (8.0, 2.4, 0.50, 0),
        (8.1, 2.4, 0.52, 0), (7.8, 2.6, 0.55, 0), (7.3, 2.8, 0.60, 0), (6.8, 3.0, 0.64, 0),
    )
    CACHE = {}             # 每一拍的浪形第一次用到时才算（Claude 改：一次算 16 档在板上要卡近 1 秒）

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(3, 3)
        rng = self.rng
        self.v0 = rot(15, rng.next() % 15, 15, F15)
        self.v1 = rot(15, rng.next() % 15, 15, F15)
        self.v2 = rot(15, rng.next() % 15, 15, F15)
        self.sp = [dashes(15, rng, (2, 2), (5, 8)) for _ in range(6)]

    def masks(self, k):
        m = Pulse.CACHE.get(k)
        if m is None:
            center, amp, rise, sp = Pulse.STEPS[k]
            s = profile(15, center, amp, rise)
            crest = min(s)
            cap = [bits(15, lambda x, y=y, s=s: s[x] <= y < s[x] + 2.2) for y in range(16)]
            body = [bits(15, lambda x, y=y, s=s: y >= s[x] + 2.2) for y in range(16)]
            zone = [bits(15, lambda x, y=y, s=s, c=crest, a=amp, sp=sp:
                         sp and s[x] - 2.6 <= y < s[x] and s[x] < c + a * 0.65)
                    for y in range(16)]
            m = Pulse.CACHE[k] = (cap, body, zone)
        return m

    def glyphs(self, now):
        t = self.age(now)
        u = (t + 2250) % self.BEAT
        ph = u * 1024 // self.BEAT
        i, f = ph >> 4, ph & 15
        c = SIN[(i + 16) & 63] + (SIN[(i + 17) & 63] - SIN[(i + 16) & 63]) * f // 16
        off = 15 * t // 1000 + 9 * (64 - c) // 64
        cap, body, zone = self.masks(u * 16 // self.BEAT)
        k0 = (off * 3 // 2) % 15
        k1 = (off + 7 * t // 1000) % 15
        k2 = (9 * t // 1000) % 15
        e0a, e0b = rot(self.v0, k0 + 1, 15, F15), rot(self.v0, k0, 15, F15)
        e1a, e1b = rot(self.v1, k1 + 1, 15, F15), rot(self.v1, k1, 15, F15)
        e2a, e2b = rot(self.v2, k2 + 1, 15, F15), rot(self.v2, k2, 15, F15)
        os = (off * 2) % 15
        out = []
        for y in range(16):
            hole = (e0a if y == 4 else e0b if y == 5 else
                    e1a if y == 8 else e1b if y == 9 else
                    e2a if y == 12 else e2b if y == 13 else 0)
            sp = (rot(zone[y], off, 15, F15) & rot(self.sp[y], os, 15, F15)) if y < 6 else 0
            row = rot(cap[y], off, 15, F15) | (rot(body[y], off, 15, F15) & ~hole) | sp
            out.append(row & F15)
        return cut(out[:8], 15) + cut(out[8:], 15)


class Roar(Style):
    """千层怒涛：整屏近八成化作翻滚推进的白色浪海，按远慢近快的三层透视叠浪奔涌——顶行远景白浪破出窄蓝天际与飞沫，中景快浪不断超车并以弧形深蓝浪谷切过远浪前胸，底行前景急流裹挟深水暗涡呼啸掠过，在慢液晶上既有压倒性白浪量感又层次分明。"""
    NAME = "ROAR"
    SLOTS = 7
    CACHE = []

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 3)
        if not Roar.CACHE:
            steps = []
            for step in range(5):
                s1 = profile(20, 1.9 - 0.08 * step, 2.0 + 0.06 * step, 0.72)
                rim1 = [bits(20, lambda x, y=y, s=s1: s[x] <= y < s[x] + 1.8) for y in range(8)]
                body1 = [bits(20, lambda x, y=y, s=s1: y >= s[x]) for y in range(8)]
                sp1 = [bits(20, lambda x, y=y, s=s1: s[x] - 2.2 <= y < s[x] and s[x] < 0.9)
                       for y in range(8)]
                steps.append((rim1, body1, sp1))
            s2 = profile(20, 4.9, 1.7, 0.74)
            crest2 = [bits(20, lambda x, y=y, s=s2: y >= s[x]) for y in range(8)]
            shad2 = [bits(20, lambda x, y=y, s=s2: s[x] - 2.2 <= y < s[x] and s[x] > 4.5)
                     for y in range(8)]
            Roar.CACHE.extend((steps, crest2, shad2))
        rng = self.rng
        self.sp = [dashes(20, rng, (2, 2), (7, 10)) for _ in range(3)]
        # 下半行（Claude 按 agy 第三轮评审改）：原来两排飞快的暗纹拖影后像横条，改成深水那种
        # 上下错落的大水泡，一快一慢两层。
        self.near = blobs(15, rng, 3)
        self.far = blobs(15, rng, 2)

    def glyphs(self, now):
        t = self.age(now)
        steps, crest2, shad2 = Roar.CACHE
        rim1, body1, sp1 = steps[level(t, 7500)]
        o1, o2 = 10 * t // 1000, 17 * t // 1000
        os = 15 * t // 1000
        a, b = 18 * t // 1000, 11 * t // 1000
        top = []
        for y in range(8):
            r1 = rot(rim1[y], o1, 20, F20)
            b1 = rot(body1[y], o1, 20, F20)
            c2 = rot(crest2[y], o2, 20, F20)
            d2 = rot(shad2[y], o2, 20, F20)
            sp = (rot(sp1[y], o1, 20, F20) & rot(self.sp[y], os, 20, F20)) if y < 3 else 0
            top.append((r1 | (b1 & ~d2) | c2 | sp) & F20)
        bot = [F15 & ~(rot(self.near[y], a, 15, F15) | rot(self.far[y], b, 15, F15)) for y in range(8)]
        return cut(top, 20) + cut(bot, 15)


STYLES = [Surge, Curl, Braid, Pulse, Roar]
