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


STYLES = [Surge, Curl, Braid]
