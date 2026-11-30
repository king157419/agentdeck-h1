# 待机动画的各款效果。纯逻辑，CPython 和 MicroPython 都能跑。
#
# 原理：1602 只有 8 个自定义字符。每帧重画它们的点阵，屏上所有用到同一个字符的格子一起变，
# 所以图案只要按 2 格（10 像素）、3 格（15 像素）或 4 格（20 像素）为一周期重复，就能整屏逐像素平滑移动。
# 液晶反应慢（约 0.1–0.2 秒），细碎、乱闪的纹理会糊成一片灰，所以这里都用大块明暗、整体一起动。
#
# 每款提供：
#   NAME       轮播时显示的名字（ASCII，最多 6 个字母）
#   SLOTS      用几个自定义字符；不超过 7 时，7 号字符留给右下角的对勾
#   glyphs(now) → 各个字符的点阵（每个 8 字节，每字节低 5 位有效）
#   rows(now)   → 两行各 16 格的字符码（自定义字符 0..SLOTS-1，或字库字符如空格 0x20）
# 每帧的计算只用整数；用到浮点的形状在第一次使用时算好、按类缓存。
import math

SIN = [int(round(64 * math.sin(math.pi * i / 32))) for i in range(64)]   # 一周 64 份，幅度 ±64
WRAP_MS = 1800000          # 时间每 30 分钟回绕一次，板上整数不超过 30 位
F10, F15, F20 = (1 << 10) - 1, (1 << 15) - 1, (1 << 20) - 1


def rot(v, k, p, full):
    """p 位宽的一行循环右移 k 位，也就是画面往右挪 k 像素。最高位是最左边的像素。
    先截下要绕回左边的低 k 位再左移，中间结果不超过 p 位，板上不会变成大整数。"""
    k %= p
    return (v >> k) | ((v & ((1 << k) - 1)) << (p - k))


def bits(p, lit):
    """lit(x) 为真的列点亮，生成 p 位宽的一行。"""
    v = 0
    for x in range(p):
        if lit(x):
            v |= 1 << (p - 1 - x)
    return v


def cut(rows8, p):
    """一条带（8 行，每行 p 位）从左到右切成 p//5 个字符点阵。"""
    return [bytes((r >> s) & 31 for r in rows8) for s in range(p - 5, -1, -5)]


def lay(top, bottom):
    """第一行依次用 0..top-1 号字符，第二行接着用后面的 bottom 个。"""
    return [bytearray(c % top for c in range(16)), bytearray(top + c % bottom for c in range(16))]


class Rng:
    """16 位 xorshift：不依赖 random 模块，测试可重复。"""

    def __init__(self, seed):
        self.x = (seed & 0xFFFF) or 0xACE1

    def next(self):
        x = self.x
        x ^= (x << 7) & 0xFFFF
        x ^= x >> 9
        x ^= (x << 8) & 0xFFFF
        self.x = x
        return x

    def mask(self, p):
        """p 位随机数（p ≤ 20）。"""
        return ((self.next() << 4) ^ self.next()) & ((1 << p) - 1)

    def sparse(self, p):
        """p 位里大约八分之一是 1：浪尖的水花用它一闪一闪。"""
        return self.mask(p) & self.mask(p) & self.mask(p)

    def rare(self, p):
        """p 位里大约三十二分之一是 1：泡沫偶尔冒一下，不至于糊成灰。"""
        return self.sparse(p) & self.mask(p) & self.mask(p)


def dashes(p, rng, on, gap):
    """一行随机虚线：亮段长 on、暗段长 gap（各为 (最短, 最长)），首尾相接。"""
    v, x = 0, 0
    while x < p:
        n = on[0] + rng.next() % (on[1] - on[0] + 1)
        for i in range(x, min(p, x + n)):
            v |= 1 << (p - 1 - i)
        x += n + gap[0] + rng.next() % (gap[1] - gap[0] + 1)
    return rot(v, rng.next() % p, p, (1 << p) - 1)


def blobs(p, rng, count, height=8):
    """在 p 像素一周期、height 行高的带里随机放 count 个 2×2 或 3×2 的块，返回每行的掩码。"""
    out = [0] * height
    for _ in range(count):
        x, y, w = rng.next() % p, rng.next() % (height - 1), 2 + rng.next() % 2
        for dy in (0, 1):
            for dx in range(w):
                out[y + dy] |= 1 << (p - 1 - (x + dx) % p)
    return out


def level(t, period_ms, phase=0):
    """随时间在 0..4 之间来回的档位，一个来回 period_ms 毫秒。"""
    return (SIN[(t * 64 // period_ms + phase) & 63] + 64) * 4 // 128


def profile(p, center, amp, rise=0.68):
    """一个波长内每列的水面高度（像素，0 在上）：前 rise 的长度慢慢涨到浪尖，后面陡陡落下。
    浪往右走，陡的一面朝右，静止的画面也看得出方向。"""
    out = []
    for x in range(p):
        u = x / p
        if u < rise:
            v = 0.5 - 0.5 * math.cos(math.pi * u / rise)
        else:
            v = 0.5 + 0.5 * math.cos(math.pi * (u - rise) / (1 - rise))
        out.append(center + amp - 2 * amp * v)
    return out


def foam_masks(p, rows, center, a):
    """一道浪的三层位图（每层是 rows 里每一行的 p 位掩码）：
    浪线（实白，约 2 像素厚）、浪线下的水体（之后挖出流动的暗泡，成为泡沫）、浪尖上方溅水花的范围。"""
    s = profile(p, center, a)
    crest = min(s)
    return ([bits(p, lambda x: s[x] <= y < s[x] + 1.7) for y in rows],
            [bits(p, lambda x: y >= s[x] + 1.7) for y in rows],
            [bits(p, lambda x: s[x] - 3.2 <= y < s[x] and s[x] < crest + a * 0.7) for y in rows])


def foam_band(p, rows, center, amp):
    """5 档浪高下的三层位图，浪高随时间慢慢起伏时按档取用。"""
    return [foam_masks(p, rows, center, amp * (0.75 + 0.125 * step)) for step in range(5)]


def foam_rows(masks, holes, spray, offs, rng, p, full):
    """一帧的若干行：浪线 | 水体挖掉流动的暗泡 | 浪尖上方的水花。offs = (浪, 泡沫, 水花) 的位移。"""
    line, body, zone = masks
    off, off2, off3 = offs
    out = []
    for i in range(len(line)):
        churn = rot(holes[i], off2, p, full) ^ rng.rare(p)
        drops = rot(spray[i], off3, p, full) | rng.sparse(p)
        out.append((rot(line[i], off, p, full) | rot(body[i], off, p, full) & ~churn
                    | rot(zone[i], off, p, full) & drops) & full)
    return out


class Style:
    NAME = ""
    SLOTS = 7

    def __init__(self, now):
        self.start = now
        self.rng = Rng(now * 31 + len(self.NAME))

    def age(self, now):
        return (now - self.start) % WRAP_MS

    def rows(self, now):
        return self.layout


class Swell(Style):
    """巨浪：一道横跨两行的大浪，前陡后缓；浪线下面整片翻滚的白色泡沫，浪尖前方溅水花。"""
    NAME = "SWELL"
    SLOTS = 8
    SPEED = 14
    CACHE = []

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 4)
        if not Swell.CACHE:
            Swell.CACHE.extend(foam_band(20, range(16), 6.3, 5.0))
        rng = self.rng
        self.holes = blobs(20, rng, 9, 16)          # 浪下的暗泡用成块的，拖影后还看得清
        self.spray = [dashes(20, rng, (1, 1), (3, 8)) for _ in range(16)]

    def glyphs(self, now):
        t = self.age(now)
        offs = (self.SPEED * t // 1000, 21 * t // 1000, 11 * t // 1000)
        out = foam_rows(Swell.CACHE[level(t, 9000)], self.holes, self.spray, offs, self.rng, 20, F20)
        return cut(out[:8], 20) + cut(out[8:], 20)


class Tide(Style):
    """潮汐：整屏水位约 12 秒涨落一次。退潮时下半屏仍是满满的白水，涨潮时几乎整屏白花花；
    水面一直往右流，浪下是翻滚的泡沫，浪尖溅水花。"""
    NAME = "TIDE"
    SLOTS = 8
    SPEED = 13
    LEVELS = 10            # 水位 10 档，每档 1 像素；最低也有下半屏的水（agy 评审：退得太低就空了）
    CACHE = {}             # 每档水位第一次用到时才算，免得一次卡太久

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 4)
        rng = self.rng
        self.holes = blobs(20, rng, 9, 16)          # 浪下的暗泡用成块的，拖影后还看得清
        self.spray = [dashes(20, rng, (1, 1), (3, 8)) for _ in range(16)]

    def glyphs(self, now):
        t = self.age(now)
        k = (SIN[(t * 64 // 12000 + 48) & 63] + 64) * (self.LEVELS - 1) // 128    # 从低潮开始涨
        masks = Tide.CACHE.get(k)
        if masks is None:
            masks = Tide.CACHE[k] = foam_masks(20, range(16), 10.5 - k, 2.4)
        offs = (self.SPEED * t // 1000, 20 * t // 1000, 10 * t // 1000)
        out = foam_rows(masks, self.holes, self.spray, offs, self.rng, 20, F20)
        return cut(out[:8], 20) + cut(out[8:], 20)


class Deep(Style):
    """深水：第一行是一排浪头（浪线、泡沫、水花），第二行整行白花花的深水，两层暗色水泡一快一慢往右流。"""
    NAME = "DEEP"
    SLOTS = 7
    SPEED = 12
    CACHE = []

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(4, 3)
        if not Deep.CACHE:
            Deep.CACHE.extend(foam_band(20, range(8), 4.3, 2.4))
        rng = self.rng
        self.holes = blobs(20, rng, 4, 8)
        self.spray = [dashes(20, rng, (1, 1), (3, 8)) for _ in range(8)]
        self.near = blobs(15, rng, 3)
        self.far = blobs(15, rng, 2)

    def glyphs(self, now):
        t, rng = self.age(now), self.rng
        offs = (self.SPEED * t // 1000, 19 * t // 1000, 10 * t // 1000)
        top = foam_rows(Deep.CACHE[level(t, 8000)], self.holes, self.spray, offs, rng, 20, F20)
        a, b = 19 * t // 1000, 11 * t // 1000
        bottom = [F15 & ~(rot(self.near[y], a, 15, F15) | rot(self.far[y], b, 15, F15) | rng.rare(15))
                  for y in range(8)]
        return cut(top, 20) + cut(bottom, 15)


STYLES = [Swell, Deep, Tide]   # 本文件的几款；轮播顺序在 ui.py 里排
