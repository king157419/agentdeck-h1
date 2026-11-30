from flows import *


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
    CACHE = []

    def __init__(self, now):
        Style.__init__(self, now)
        self.layout = lay(3, 3)
        if not Pulse.CACHE:
            for center, amp, rise, sp in Pulse.STEPS:
                s = profile(15, center, amp, rise)
                crest = min(s)
                cap = [bits(15, lambda x, y=y, s=s: s[x] <= y < s[x] + 2.2) for y in range(16)]
                body = [bits(15, lambda x, y=y, s=s: y >= s[x] + 2.2) for y in range(16)]
                zone = [bits(15, lambda x, y=y, s=s, c=crest, a=amp, sp=sp:
                             sp and s[x] - 2.6 <= y < s[x] and s[x] < c + a * 0.65)
                        for y in range(16)]
                Pulse.CACHE.append((cap, body, zone))
        rng = self.rng
        self.v0 = rot(15, rng.next() % 15, 15, F15)
        self.v1 = rot(15, rng.next() % 15, 15, F15)
        self.v2 = rot(15, rng.next() % 15, 15, F15)
        self.sp = [dashes(15, rng, (2, 2), (5, 8)) for _ in range(6)]

    def glyphs(self, now):
        t = self.age(now)
        u = (t + 2250) % self.BEAT
        ph = u * 1024 // self.BEAT
        i, f = ph >> 4, ph & 15
        c = SIN[(i + 16) & 63] + (SIN[(i + 17) & 63] - SIN[(i + 16) & 63]) * f // 16
        off = 15 * t // 1000 + 9 * (64 - c) // 64
        cap, body, zone = Pulse.CACHE[u * 16 // self.BEAT]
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
            s3 = profile(15, 2.7, 1.5, 0.75)
            shad3 = [bits(15, lambda x, y=y, s=s3: s[x] - 2.2 <= y < s[x] and s[x] > 2.4)
                     for y in range(8)]
            Roar.CACHE.extend((steps, crest2, shad2, shad3))
        rng = self.rng
        self.sp = [dashes(20, rng, (2, 2), (7, 10)) for _ in range(3)]
        self.eddy = rot(15, rng.next() % 15, 15, F15)

    def glyphs(self, now):
        t = self.age(now)
        steps, crest2, shad2, shad3 = Roar.CACHE
        rim1, body1, sp1 = steps[level(t, 7500)]
        o1, o2 = 10 * t // 1000, 17 * t // 1000
        os = 15 * t // 1000
        o3, o4 = 25 * t // 1000, 14 * t // 1000
        ea = rot(self.eddy, o4 + 1, 15, F15)
        eb = rot(self.eddy, o4, 15, F15)
        top = []
        for y in range(8):
            r1 = rot(rim1[y], o1, 20, F20)
            b1 = rot(body1[y], o1, 20, F20)
            c2 = rot(crest2[y], o2, 20, F20)
            d2 = rot(shad2[y], o2, 20, F20)
            sp = (rot(sp1[y], o1, 20, F20) & rot(self.sp[y], os, 20, F20)) if y < 3 else 0
            top.append((r1 | (b1 & ~d2) | c2 | sp) & F20)
        bot = []
        for yl in range(8):
            d3 = rot(shad3[yl], o3, 15, F15)
            hole = ea if yl == 5 else eb if yl == 6 else 0
            bot.append(F15 & ~(d3 | hole))
        return cut(top, 20) + cut(bot, 15)


STYLES = [Pulse, Roar]
