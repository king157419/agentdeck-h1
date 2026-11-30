"""离线纯断言测试：不导入硬件模块、不访问串口或用户配置。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mini" / "firmware-1602"))
from ui import UI, ART, FRAMES, DANCE, DANCE_FRAMES, TTL, clean, shift, to_glyphs, marquee
import time
import flows
from ui import SAVER_MS, FILL_MS, CYCLE_MS, LABEL_MS, TICK, STYLES, I_DONE


class FakeLCD:
    def __init__(self):
        self.rows = [b" " * 16, b" " * 16]
        self.glyphs = [None] * 8
        self.writes = []

    def show(self, row, data):
        assert len(data) == 16
        self.rows[row] = bytes(data)

    def glyph(self, idx, rows):
        assert 0 <= idx < 8 and len(rows) == 8 and max(rows) < 32
        self.glyphs[idx] = bytes(rows)
        self.writes.append((idx, bytes(rows)))


def make_ui():
    lcd, lights = FakeLCD(), []
    return UI(lcd, lights.append), lcd, lights


def test_layout_states():
    for tool, label in (("cc", b"Claude"), ("cx", b"Codex"), ("ds", b"DSK"), ("zz", b"Agent")):
        for state, word in (("idle", b"READY"), ("think", b"THINK\x07"),
                            ("tool", b"TOOL>"), ("wait", b"WAIT!"),
                            ("done", b"DONE"), ("error", b"ERROR")):
            ui, lcd, lights = make_ui()
            assert ui.handle("set %s-a %s app" % (tool, state), 0).startswith("ok set ")
            ui.render(0)
            assert lcd.rows[0] == (b"\x00\x01 " + label + b" " + word).ljust(16)
            assert lcd.rows[1].startswith(b"\x02\x03 app")
            assert lcd.rows[1].endswith(b"0s" if state != "idle" else b"  ")
            ui.render(400 if state == "wait" else 500 if state == "error" else 3000)
            if state == "wait":
                assert b">YOU<" in lcd.rows[0] and tuple(lcd.glyphs[:4]) == FRAMES.get(tool, FRAMES["robot"])[0]
            if state == "done":
                assert b"DONE\x05" in lcd.rows[0]
            if state == "error":
                assert tuple(lcd.glyphs[:4]) == FRAMES.get(tool, FRAMES["robot"])[0]
    ui, lcd, _ = make_ui()
    ui.render(0)
    assert lcd.rows == [b"\x00\x01 Agent Monitor", b"\x02\x03 ready to work"]
    assert tuple(lcd.glyphs[:4]) == FRAMES["sleep"][0]
    for now, word in ((12000, b"12s"), (300000, b"5m"), (7200000, b"2h")):
        ui.handle("set cc-a think app", 0)
        ui.render(now)
        assert lcd.rows[1].endswith(word)


def test_marquee():
    name = b"abcdefghijklmnopqrstuvwx"
    assert len(clean(name.decode() + "ignored")) == 24
    assert clean("a\\b\x00") == b"a/b?"
    assert marquee(name, 10, 0) == name[:10]
    assert marquee(name, 10, 1999) == name[:10]
    assert marquee(name, 10, 2000) == name[1:11]
    assert marquee(name, 10, 2400) == name[2:12]
    assert marquee(name, 10, 7200) == name[-10:]
    assert marquee(name, 10, 9199) == name[-10:]
    assert marquee(name, 10, 9200) == name[13:23]
    assert marquee(name, 10, 14400) == name[:10]
    assert marquee(b"abcdef", 5, 1999) == b"abcde"
    assert marquee(b"abcdef", 5, 2000) == b"bcdef"
    assert marquee(b"abcdef", 5, 3999) == b"bcdef"
    assert marquee(b"abcdef", 5, 4000) == b"abcde"
    ui, lcd, _ = make_ui()
    ui.handle("set cc-a idle " + name.decode(), 0)
    ui.render(0)
    ui.render(2400)
    assert lcd.rows[1][3:] == name[2:15]


def test_focus():
    ui, lcd, lights = make_ui()
    ui.handle("set cc-w wait urgent", 0)
    ui.handle("set cx-a think app", 0)
    assert ui.choose(0) == "cc-w"
    assert ui.handle("focus cx-a", 100) == "ok focus cx-a"
    assert ui.choose(200) == "cx-a"
    ui.render(400)
    assert b"Codex THINK" in lcd.rows[0] and lights[-1] == 1
    assert lcd.rows[1][-2:] == b" \x07"
    ui.render(800)
    assert lcd.rows[1][-2:] == b"\x04\x07" and lights[-1] == 0
    ui.handle("focus cx-a", 20100)
    assert ui.choose(80099) == "cx-a"
    assert ui.choose(80100) == "cc-w"
    ui.handle("focus cx", 81000)
    ui.handle("set cx-b idle second", 81000)
    assert ui.choose(81000) == "cx-b"
    ui.handle("set cx-a tool app", 81000)
    assert ui.choose(81000) == "cx-a"
    ui.handle("focus ds", 82000)
    ui.render(82000)
    assert lcd.rows[0].startswith(b"\x00\x01 DSK READY")
    assert tuple(lcd.glyphs[:4]) == DANCE_FRAMES["ds"][(82000 // 450) % 4]
    assert ui.handle("focus -", 83000) == "ok focus -"
    assert ui.choose(83000) == "cc-w"
    ui.handle("focus cx-missing", 84000)
    ui.render(84000)
    assert b"Codex READY" in lcd.rows[0]
    ui.handle("clear", 85000)
    ui.handle("focus ds", 85000)
    ui.render(85000)
    assert lcd.rows[1] == b"\x02\x03 ready to work"


def test_compatibility():
    ui, _, _ = make_ui()
    assert ui.handle("set cc-a idle project", 0) == "ok set cc-a idle"
    assert ui.handle("set cc-a idle", 100) == "ok set cc-a idle"
    assert ui.sess["cc-a"][3] == 0
    ui.handle("set cx-b wait web", 100)
    assert ui.handle("list", 100) == "ok list n=2\n  cc-a idle project\n  cx-b wait web"
    assert ui.handle("clear", 100) == "ok clear 2"
    for i in range(8):
        ui.handle("set cc-%d idle p" % i, i)
    ui.handle("set cc-0 idle", 9)
    assert ui.handle("set cx-new think p", 10) == "ok set cx-new think"
    assert "cc-1" not in ui.sess and len(ui.order) == 8
    ui.handle("clear", 10)
    for i in range(8):
        ui.handle("set cc-%d think p" % i, 10)
    assert ui.handle("set cx-full think p", 10) == "err set: full (8 sessions)"
    for state, ttl in TTL.items():
        ui.handle("clear", 100)
        ui.handle("set cc-exp %s p" % state, 100)
        ui.expire(100 + ttl * 1000)
        assert "cc-exp" in ui.sess
        ui.expire(101 + ttl * 1000)
        assert not ui.sess


def test_priority_rotation():
    ui, _, _ = make_ui()
    for i, state in enumerate(("idle", "done", "think", "tool", "error", "wait")):
        ui.handle("set cc-%d %s p" % (i, state), 0)
    assert ui.choose(100) == "cc-5"
    ui.drop("cc-5")
    assert ui.choose(100) == "cc-4"
    ui.drop("cc-4")
    assert ui.choose(4999) == "cc-1"
    assert ui.choose(5000) == "cc-3"
    ui.handle("clear", 0)
    ui.handle("set cc-a think a", 0)
    ui.handle("set cx-b think b", 0)
    assert ui.choose(0) == "cc-a" and ui.choose(3000) == "cx-b"
    assert ui.choose(6000) == "cc-a"


def test_bad_commands_glyphs():
    ui, lcd, _ = make_ui()
    for line in (None, 3, b"\xff", "set", "set cc-a bogus", "end", "end missing",
                 "focus", "focus cc extra", "wat", "clear extra"):
        assert ui.handle(line, 0).startswith("err")
    assert ui.handle(" \t\n", 0) is None
    assert ui.handle("ping", 0) == "ok pong agent-lcd 0.4 sessions=0"
    ui.render(0)
    first = len(lcd.writes)
    ui.render(0)
    assert len(lcd.writes) == first
    ui.glyph(0, bytes(bytearray(lcd.glyphs[0])))
    assert len(lcd.writes) == first
    ui.invalidate()
    ui.render(0)
    assert len(lcd.writes) == first + 8
    reply = ui.handle("dump", 0).split()
    assert len(reply) == 12 and len(reply[2]) == 32 and len(reply[3]) == 32
    for key, art in ART.items():
        assert len(art) == 16 and all(len(row) == 10 and set(row) <= set("#.") for row in art)
        assert len(to_glyphs(art)) == 4
        assert shift(art, dy=-1)[-1] == "." * 10
        assert shift(art, dy=1)[0] == "." * 10
        assert all(row[0] == "." for row in shift(art, dx=1))
        assert all(row[-1] == "." for row in shift(art, dx=-1))
    for state, boundary in (("think", 600), ("tool", 200), ("wait", 400), ("error", 500), ("done", 3000)):
        ui, lcd, _ = make_ui()
        ui.handle("set cc-a %s app" % state, 0)
        ui.render(0)
        before = tuple(lcd.glyphs[:4])
        ui.render(boundary)
        assert tuple(lcd.glyphs[:4]) != before


def test_dance():
    for tool in ("cc", "cx", "ds"):
        assert len(DANCE[tool]) == 4
        for art in DANCE[tool]:
            assert len(art) == 16 and all(len(row) == 10 and set(row) <= set("#.") for row in art)
        assert tuple(DANCE_FRAMES[tool]) == tuple(to_glyphs(a) for a in DANCE[tool])
    assert len(DANCE_FRAMES["robot"]) == 4
    for tool in ("cc", "cx", "ds", "zz"):
        for setup in (["set %s-a idle app" % tool], ["focus %s" % tool]):
            if tool == "zz" and setup[0].startswith("focus"):
                continue
            ui, lcd, _ = make_ui()
            for line in setup:
                assert ui.handle(line, 0).startswith("ok ")
            shots = []
            for now in (0, 450, 900, 1350, 1800):
                ui.render(now)
                shots.append(tuple(lcd.glyphs[:4]))
            for i in range(4):
                assert shots[i] != shots[(i + 1) % 4], (tool, setup, i)
            assert shots[4] == shots[0]
            frames = DANCE_FRAMES.get(tool, DANCE_FRAMES["robot"])
            assert shots[:4] == list(frames)
    for tool in ("cc", "cx", "ds"):
        for i in range(4):
            a, b = DANCE[tool][i], DANCE[tool][(i + 1) % 4]
            assert sum(x != y for ra, rb in zip(a, b) for x, y in zip(ra, rb)) >= 8, (tool, i)


WATER_ROWS = [bytes(c % 4 for c in range(16)), bytes(4 + c % 3 for c in range(16))]   # 深水 DEEP 的格子排法


def num(name):
    """某一款在轮播里的编号（从 1 数）。"""
    return [c.NAME for c in STYLES].index(name) + 1


def test_saver_trigger():
    ui, lcd, lights = make_ui()
    assert ui.handle("saver style deep", 0).startswith("ok saver style %d DEEP;" % num("DEEP"))
    ui.render(0)
    ui.render(SAVER_MS - 1)
    assert lcd.rows == [b"\x00\x01 Agent Monitor", b"\x02\x03 ready to work"] and ui.flow is None
    ui.render(SAVER_MS)
    # 第一帧：新画面刚铺到第一格，原来的字还在原处，小人的格子清空
    assert lcd.rows == [b"\x00  Agent Monitor", b"\x04  ready to work"] and lights[-1] == 0
    ui.render(SAVER_MS + 7 * FILL_MS)
    assert lcd.rows[0] == WATER_ROWS[0][:8] + b" Monitor"           # 铺到一半，后半截还是原来的字
    ui.render(SAVER_MS + 16 * FILL_MS)
    assert lcd.rows == WATER_ROWS
    assert all(any(g) for g in lcd.glyphs[:7])
    # 状态变化立刻退出，吉祥物字形恢复
    t = SAVER_MS + 2400
    assert ui.handle("set cc-a think app", t) == "ok set cc-a think"
    ui.render(t)
    assert lcd.rows[0] == b"\x00\x01 Claude THINK\x07".ljust(16) and ui.flow is None
    assert tuple(lcd.glyphs[:4]) == FRAMES["cc"][1]
    ui.render(t + 30 * SAVER_MS)
    assert lcd.rows[0].startswith(b"\x00\x01 Claude THINK")     # 忙的时候多久都不进入
    # 转为 done 后从那一刻重新计时；右下角留对勾
    t = t + 30 * SAVER_MS
    ui.handle("set cc-a done app", t)
    ui.render(t + SAVER_MS - 1)
    assert lcd.rows[0].startswith(b"\x00\x01 Claude DONE")
    t += SAVER_MS
    ui.render(t)
    ui.render(t + 1000)
    assert lcd.rows[0] == WATER_ROWS[0] and lcd.rows[1][:15] == WATER_ROWS[1][:15]
    assert lcd.rows[1][15] == 7 and lcd.glyphs[7] == I_DONE
    # 同状态续期不唤醒；焦点变化唤醒，之后同一焦点的心跳不唤醒
    ui.handle("set cc-a done app", t + 1500)
    ui.render(t + 1500)
    assert ui.flow is not None
    t += 2000
    ui.handle("focus cc", t)
    ui.render(t)
    assert lcd.rows[0].startswith(b"\x00\x01 Claude DONE")
    for beat in (20000, 40000):
        ui.handle("focus cc", t + beat)
        ui.render(t + beat)
        assert ui.flow is None
    ui.render(t + SAVER_MS)
    assert ui.flow is not None
    # end 不算动静；没有已完成的会话后对勾消失
    t += SAVER_MS
    ui.handle("end cc-a", t + 1000)
    ui.render(t + 1000)
    assert ui.flow is not None and lcd.rows == WATER_ROWS
    # 等你立刻打断：焦点还在 Claude 上，所以标题照旧显示 Claude，LED 闪；解除焦点后显示 Codex WAIT!
    ui.handle("set cx-b wait webapp", t + 1100)
    ui.render(t + 1100)
    assert ui.flow is None and lcd.rows[0].startswith(b"\x00\x01 Claude READY")
    ui.handle("focus -", t + 1200)
    ui.render(t + 1200)                         # 等待 100 毫秒：处在 WAIT! 那一拍
    assert b"Codex WAIT!" in lcd.rows[0]
    ui.render(t + 1600)
    assert 1 in lights[-3:]


def test_saver_commands():
    ui, lcd, _ = make_ui()
    assert ui.handle("saver", 0) == "ok saver 60s"
    assert ui.handle("saver off", 0) == "ok saver off"
    t = 10 * SAVER_MS
    ui.render(t)
    assert lcd.rows[0] == b"\x00\x01 Agent Monitor".ljust(16) and ui.flow is None
    assert ui.handle("saver now", t) == "ok saver off now"
    ui.render(t)
    assert ui.flow is not None
    t += 100
    assert ui.handle("clear", t) == "ok clear 0"
    ui.render(t)
    assert ui.flow is None              # 一次性预览：任何动静都结束
    assert ui.handle("saver 5", t) == "ok saver 5s"
    ui.render(t + 4999)
    assert ui.flow is None
    ui.render(t + 5000)
    assert ui.flow is not None
    assert ui.handle("SAVER ON", t) == "ok saver 60s"
    for bad in ("saver 4", "saver 3601", "saver x", "saver 1 2", "saver -5", "saver 0",
                "saver style 0 1", "saver style 99", "saver style nope"):
        assert ui.handle(bad, 0).startswith("err saver"), bad
    names = " ".join("%d=%s" % (i + 1, c.NAME) for i, c in enumerate(STYLES))
    reply = ui.handle("saver style", 0)                       # 正在播放时，回复里带上是哪一款
    assert reply == "ok saver style all (now %d %s); " % (ui.turn + 1, ui.flow.NAME) + names, reply
    assert ui.handle("saver style SWELL", 0) == "ok saver style %d SWELL; " % num("SWELL") + names
    assert ui.handle("saver style %d" % num("TIDE"), 0) == "ok saver style %d TIDE; " % num("TIDE") + names
    assert ui.handle("saver style all", 0) == "ok saver style all; " + names
    ui.handle("set cc-a tool app", t)
    assert ui.handle("saver now", t) == "ok saver 60s now (busy)"
    ui.render(t + 9 * SAVER_MS)
    assert ui.flow is None
    assert "saver" in ui.handle("wat", 0)


def test_saver_carousel():
    ui, lcd, _ = make_ui()
    assert ui.handle("saver style", 0).startswith("ok saver style all;")     # 挑选期间默认轮播
    ui.render(0)
    for i in range(len(STYLES) + 2):
        cls = STYLES[i % len(STYLES)]
        start = SAVER_MS + i * CYCLE_MS
        ui.render(start)
        assert type(ui.flow) is cls
        label = ("%d %s " % (i % len(STYLES) + 1, cls.NAME)).encode()
        assert lcd.rows[0][:len(label)] == label                            # 开头显示编号和名字
        ui.render(start + LABEL_MS)
        assert lcd.rows == [bytes(r) for r in ui.flow.rows(start + LABEL_MS)]   # 名字消失，整屏都是动画
        ui.render(start + CYCLE_MS - 1)
        assert type(ui.flow) is cls
    # 选定一款后不再轮播，也不显示名字；改选立刻生效
    n = num("ROAR")
    assert ui.handle("saver style roar", 0).startswith("ok saver style %d ROAR;" % n)
    t = SAVER_MS + 20 * CYCLE_MS
    ui.render(t)
    assert type(ui.flow).NAME == "ROAR" and lcd.rows[0][:2] != b"%d " % n
    ui.render(t + 5 * CYCLE_MS)
    assert type(ui.flow).NAME == "ROAR"


def test_saver_subset():
    ui, lcd, _ = make_ui()
    names = " ".join("%d=%s" % (i + 1, c.NAME) for i, c in enumerate(STYLES))
    swell = num("SWELL")
    assert ui.handle("saver style 5,swell,3", 0) == "ok saver style 5,%d,3; " % swell + names
    for bad in ("saver style 2,99", "saver style 2,all", "saver style ,", "saver style 2,nope"):
        assert ui.handle(bad, 0).startswith("err saver"), bad
    ui.render(0)
    shown = []
    for i in range(7):
        start = SAVER_MS + i * CYCLE_MS
        ui.render(start)
        n = STYLES.index(type(ui.flow)) + 1
        shown.append(n)
        label = ("%d %s " % (n, STYLES[n - 1].NAME)).encode()
        assert lcd.rows[0][:len(label)] == label
    pool = sorted({5, swell, 3})
    assert shown == (pool * 3)[:7]                           # 按编号顺序在圈定的几款之间轮换
    last = STYLES[shown[-1] - 1].NAME
    assert ui.handle("saver style", 0).startswith(
        "ok saver style 5,%d,3 (now %d %s); " % (swell, shown[-1], last))   # 报出正在播哪一款
    assert ui.handle("saver style 4,", 0).startswith("ok saver style 4; ")   # 只剩一款：不轮换、不显示名字
    t = SAVER_MS + 10 * CYCLE_MS
    ui.render(t)
    ui.render(t + 3 * CYCLE_MS)
    assert STYLES.index(type(ui.flow)) == 3 and lcd.rows[0][:2] != b"4 "


def test_saver_tick():
    for i, cls in enumerate(STYLES):
        ui, lcd, _ = make_ui()
        ui.handle("set cc-a done app", 0)
        ui.handle("saver style %d" % (i + 1), 0)
        ui.render(SAVER_MS)
        ui.render(SAVER_MS + 1000)
        if cls.SLOTS <= 7:
            assert lcd.rows[1][15] == 7 and lcd.glyphs[7] == I_DONE, cls.NAME
        else:
            assert lcd.rows[1][15] == TICK, cls.NAME
        assert lcd.rows[1][:15] == bytes(ui.flow.rows(SAVER_MS + 1000)[1][:15])


def test_styles():
    for p in (15, 20):                                       # 循环位移：结果和中间值都不超过 p 位
        full = (1 << p) - 1
        for v in (0, 1, full, 0b1011 << (p - 4), 12345 & full):
            for k in range(3 * p):
                want = ((v >> (k % p)) | (v << (p - k % p))) & full
                assert flows.rot(v, k, p, full) == want <= full
    names = set()
    for cls in STYLES:
        assert cls.NAME.isupper() and 1 <= len(cls.NAME) <= 6 and cls.NAME not in names
        names.add(cls.NAME)
        assert 1 <= cls.SLOTS <= 8
        a, b = cls(0), cls(0)
        seen, used, t0 = set(), set(), time.perf_counter()
        for now in range(0, 60000, 53):
            g = a.glyphs(now)                                    # 和界面一样：先算点阵，再取两行字符码
            rows = a.rows(now)
            assert len(rows) == 2 and all(len(r) == 16 for r in rows), cls.NAME
            assert all(c < cls.SLOTS or c >= 0x20 for r in rows for c in r), cls.NAME
            used |= {c for r in rows for c in r if c < 8}
            assert len(g) == cls.SLOTS and all(len(x) == 8 and max(x) < 32 for x in g), cls.NAME
            assert g == b.glyphs(now), cls.NAME                 # 同样的时刻、同样的起点，画面一样
            seen.add(tuple(g))
        per_frame = (time.perf_counter() - t0) / 1133 / 2 * 1000
        assert per_frame < 1.0, (cls.NAME, per_frame)            # 板上大约慢 30 倍
        assert len(seen) > 300, (cls.NAME, len(seen))            # 一直在动
        assert used == set(range(cls.SLOTS)), (cls.NAME, used)  # 每个自定义字符都上了屏
        for now in (flows.WRAP_MS - 50, flows.WRAP_MS, 10 * flows.WRAP_MS + 7):
            assert len(a.glyphs(now)) == cls.SLOTS


def test_saver_long_run():
    ui, lcd, _ = make_ui()
    assert ui.handle("saver now", 0) == "ok saver 60s now"
    shown = set()
    for now in range(0, len(STYLES) * CYCLE_MS + 5000, 45):
        before = len(lcd.writes)
        ui.render(now)
        assert len(lcd.writes) - before <= 8
        assert len(lcd.rows[0]) == 16 and len(lcd.rows[1]) == 16
        shown.add(type(ui.flow).NAME)
    assert shown == {c.NAME for c in STYLES}
    ui.render(len(STYLES) * CYCLE_MS + 3600 * 1000)                    # 卡顿一小时也照常
    assert ui.flow is not None


def main():
    tests = [test_layout_states, test_marquee, test_focus, test_compatibility,
             test_priority_rotation, test_bad_commands_glyphs, test_dance,
             test_saver_trigger, test_saver_commands, test_saver_carousel,
             test_saver_subset, test_saver_tick, test_styles, test_saver_long_run]
    for test in tests:
        test()
        print(test.__name__ + ": PASS")
    print("UI: %d groups passed" % len(tests))


if __name__ == "__main__":
    main()
