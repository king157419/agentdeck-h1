"""撤下的待机动画（2026-11-25 第二轮评审后）：细浪 WAVE、洪峰 FLOOD、双层浪 TWIN、激流 RAPIDS、比特洪流 BITS。
不上板，只留底；实验台可以照样画它们：python research/flow-lab/lab.py gif all --retired
撤下原因见 research/flow-lab/agy/raw-2.md 的评审（细、糊、像花屏，或画面中间裂开）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mini" / "firmware-1602"))
from flows import *


class Wave(Style):
    """细浪：两行各一道往右流的细浪线，浪下有更快的小水珠。上一版的效果，留作对照。"""
    NAME = "WAVE"
    SLOTS = 7
    BANDS = ((20, 12), (15, 8))     # (波长像素, 流速 像素/秒)
    CALM_MS = 1500

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 3)

    def heights(self, lane, now):
        period, speed = self.BANDS[lane]
        age = now - self.start
        ms = age % WRAP_MS
        calm = min(age, self.CALM_MS)
        amp = (35 + 10 * SIN[(ms * 64 // 7000 + 32 * lane) & 63] // 64) * calm // self.CALM_MS
        harm = 13 * calm // self.CALM_MS
        off = speed * ms * 16 // 1000
        off2 = speed * ms * 27 // 1000
        ys = []
        for x in range(period):
            i = ((x * 16 - off) * 4 // period) & 63
            j = ((x * 16 - off2) * 8 // period) & 63
            ys.append(min(7, max(0, (64 + amp * SIN[i] // 64 + harm * SIN[j] // 64) // 16)))
        return ys

    def glyphs(self, now):
        out = []
        ms = self.age(now)
        for lane in (0, 1):
            period, speed = self.BANDS[lane]
            ys = self.heights(lane, now)
            cells = [bytearray(8) for _ in range(period // 5)]
            for x in range(period):
                a, b = ys[x], ys[(x + 1) % period]
                cells[x // 5][a] |= 16 >> (x % 5)
                step = 1 if b > a else -1
                for y in range(a + step, b, step):      # 陡的地方竖着补齐，线不断开
                    nx = x if abs(y - a) <= abs(y - b) else (x + 1) % period
                    cells[nx // 5][y] |= 16 >> (nx % 5)
            drift = speed * ms * 22 // 10000
            for x in range(period):
                u = (x - drift) % period
                for y in range(ys[x] + 2, 8):
                    if (u * 3 + y * 7) % 13 == 0:
                        cells[x // 5][y] |= 16 >> (x % 5)
            out.extend(bytes(c) for c in cells)
        return out


class Flood(Style):
    """洪峰：一堵白花花的水墙从左往右冲过整屏，水里的泡沫一路往右流；铺满一会儿后，水从左边退去，
    一波接一波。上半截水墙冲在前面，像往前扑的浪头。"""
    NAME = "FLOOD"
    SLOTS = 8
    CYCLE = 7600        # 一波多长（毫秒）
    RUSH = 32           # 水墙推进、退水的速度（像素/秒）
    DRAIN = 4300        # 一波开始后多久开始退水
    LEAN = 4            # 上半截比下半截超前几像素

    STREAKS = (0, 24, 0, 17, 0, 21, 0, 14)      # 水里隔行一条暗色水纹，各自的流速

    def __init__(self, now):
        Style.__init__(self, now)
        rng = self.rng
        self.foam = [[dashes(10, rng, (2, 3), (7, 8)) if v else 0 for v in self.STREAKS] for _ in (0, 1)]

    def edges(self, now):
        """两行各自的水墙位置和退水边位置（像素，从屏幕最左边算起）。"""
        t = self.age(now) % self.CYCLE
        front = t * self.RUSH // 1000
        tail = (t - self.DRAIN) * self.RUSH // 1000 if t >= self.DRAIN else -100
        return ((front + self.LEAN, tail + self.LEAN), (front, tail))

    def glyphs(self, now):
        t, rng, out = self.age(now), self.rng, []
        for lane in (0, 1):
            front, tail = self.edges(now)[lane]
            water = [F10 & ~(rot(self.foam[lane][y], self.STREAKS[y] * t // 1000, 10, F10) ^ rng.rare(10))
                     for y in range(8)]
            body = cut(water, 10)
            fc, fs = front // 5, front % 5
            tc, ts = tail // 5, tail % 5
            face = (31 << (5 - fs)) & 31                 # 水墙已经推进到这一格的左边 fs 列
            lip = 16 >> fs if fs < 5 else 0              # 墙头前面一列溅起的水花
            front_glyph = bytes((body[fc % 2][y] & face) | ((16 >> (fs - 1)) if fs else 0)
                                | (lip if rng.next() & 3 == 0 else 0) for y in range(8))
            keep = 31 >> ts                               # 退水边右边还有水的列
            tail_glyph = bytes(body[tc % 2][y] & keep for y in range(8))
            out += [body[0], body[1], front_glyph, tail_glyph]
        return out

    def rows(self, now):
        out = []
        for lane in (0, 1):
            front, tail = self.edges(now)[lane]
            fc, tc, base = front // 5, tail // 5 if tail >= 0 else -1, 4 * lane
            row = bytearray(32 for _ in range(16))
            for c in range(16):
                if tc < c < fc:
                    row[c] = base + c % 2
                elif c == fc and c > tc:
                    row[c] = base + 2
                elif c == tc and c < fc:
                    row[c] = base + 3
            out.append(row)
        return out


class Twin(Style):
    """双层浪：两行各一排前陡后缓的浪，浪线下是泡沫，浪尖溅水花；第一行快、第二行慢，像远近两层。"""
    NAME = "TWIN"
    SLOTS = 7
    BANDS = ((20, 14, 21), (15, 9, 14))     # (周期, 浪速, 泡沫速度)
    CACHE = {}

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 3)
        for band in self.BANDS:
            p = band[0]
            if p not in Twin.CACHE:
                Twin.CACHE[p] = foam_band(p, range(8), 3.8, 2.3)
        rng = self.rng
        self.holes = [[dashes(b[0], rng, (1, 2), (2, 5)) for _ in range(8)] for b in self.BANDS]
        self.spray = [[dashes(b[0], rng, (1, 1), (3, 8)) for _ in range(8)] for b in self.BANDS]

    def glyphs(self, now):
        t, out = self.age(now), []
        for lane in (0, 1):
            p, speed, foam = self.BANDS[lane]
            full = F20 if p == 20 else F15
            offs = (speed * t // 1000, foam * t // 1000, speed * t // 1400)
            masks = Twin.CACHE[p][level(t, 8000, 32 * lane)]
            out += cut(foam_rows(masks, self.holes[lane], self.spray[lane], offs, self.rng, p, full), p)
        return out


class Rapids(Style):
    """激流：白花花的急流，四条 2 像素粗的暗色水流线顺着弯曲的河道往右冲，快慢不一，河道本身也在慢慢漂。"""
    NAME = "RAPIDS"
    SLOTS = 7
    # 每条线：(所在行 0/1, 中线, 弯曲幅度, 相位, 线段流速, 河道漂移速度)
    LINES = ((0, 1.8, 1.2, 0.0, 26, 4), (0, 5.3, 1.0, 2.4, 16, 3),
             (1, 2.2, 1.1, 1.1, 20, 3), (1, 5.4, 0.9, 3.7, 12, 2))
    CACHE = []

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 3)
        if not Rapids.CACHE:
            for lane, mid, amp, phase, speed, drift in self.LINES:
                p = 20 if lane == 0 else 15
                ys = [int(round(mid + amp * math.sin(2 * math.pi * x / p + phase))) for x in range(p)]
                Rapids.CACHE.append([bits(p, lambda x: ys[x] <= y <= ys[x] + 1 or ys[x - 1] < y < ys[x]
                                          or ys[x] < y < ys[x - 1]) for y in range(8)])
        rng = self.rng
        self.dash = [dashes(20 if line[0] == 0 else 15, rng, (3, 6), (2, 4)) for line in self.LINES]

    def glyphs(self, now):
        t = self.age(now)
        dark = [[0] * 8, [0] * 8]
        for i, (lane, mid, amp, phase, speed, drift) in enumerate(self.LINES):
            p, full = (20, F20) if lane == 0 else (15, F15)
            moving = rot(self.dash[i], speed * t // 1000, p, full)
            path = Rapids.CACHE[i]
            for y in range(8):
                if path[y]:
                    dark[lane][y] |= rot(path[y], drift * t // 1000, p, full) & moving
        return cut([F20 & ~d for d in dark[0]], 20) + cut([F15 & ~d for d in dark[1]], 15)


DIGITS = ((7, 5, 5, 5, 7), (2, 6, 2, 2, 7))     # 3×5 的 0 和 1，每行低 3 位，左边是高位


class Bits(Style):
    """比特洪流：白底上大号的暗色 0 和 1 往右流，上行快、下行慢，数字时不时翻转。"""
    NAME = "BITS"
    SLOTS = 7
    BANDS = ((20, 1, 9), (15, 2, 6))     # (周期, 数字顶行, 流速)
    FLIP_MS = 900

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 3)
        rng = self.rng
        self.digits = [[rng.next() & 1 for _ in range(b[0] // 5)] for b in self.BANDS]
        self.flip_at = now

    def glyphs(self, now):
        t, rng = self.age(now), self.rng
        if now - self.flip_at > 10 * self.FLIP_MS:       # 很久没画（比如时间跳了），别补翻一大堆
            self.flip_at = now
        while now - self.flip_at >= self.FLIP_MS:
            self.flip_at += self.FLIP_MS
            lane = rng.next() & 1
            k = rng.next() % len(self.digits[lane])
            self.digits[lane][k] ^= 1
        out = []
        for lane in (0, 1):
            p, top, speed = self.BANDS[lane]
            full = F20 if p == 20 else F15
            rows8 = []
            for y in range(8):
                v = 0
                if top <= y < top + 5:
                    for k, d in enumerate(self.digits[lane]):
                        v |= DIGITS[d][y - top] << (p - 4 - 5 * k)
                rows8.append(full & ~rot(v, speed * t // 1000, p, full))
            out += cut(rows8, p)
        return out


STYLES = [Wave, Flood, Twin, Rapids, Bits]
