"""检查实验中的效果类是否满足上板约束（和 pc/test_ui.py 的 test_styles 同一套标准）。

  python research/flow-lab/check.py research/flow-lab/agy/agy_styles.py
"""
import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mini" / "firmware-1602"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import flows
import lab

LIMIT = 1 << 30


def load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def watch_rot():
    """把 flows.rot 换成会检查输入输出大小的版本，抓出板上会变成大整数的地方。"""
    real = flows.rot
    seen = {"max": 0}

    def checked(v, k, p, full):
        assert 0 <= v <= full, ("rot input wider than p bits", v, p)
        out = real(v, k, p, full)
        seen["max"] = max(seen["max"], v, out)
        return out
    return checked, seen


def check(cls):
    problems = []
    if not (cls.NAME.isupper() and 1 <= len(cls.NAME) <= 6):
        problems.append("NAME 要大写、最多 6 个字母")
    if not 1 <= cls.SLOTS <= 8:
        problems.append("SLOTS 要在 1..8")
    a, b = cls(0), cls(0)
    seen, used, t0 = set(), set(), time.perf_counter()
    for now in range(0, 60000, 53):
        g = a.glyphs(now)
        rows = a.rows(now)
        if len(g) != cls.SLOTS or any(len(x) != 8 or max(x) >= 32 for x in g):
            problems.append("glyphs 个数或字节不对 @%d" % now)
            break
        if len(rows) != 2 or any(len(r) != 16 for r in rows) or \
                any(not (c < cls.SLOTS or c >= 0x20) for r in rows for c in r):
            problems.append("rows 不对 @%d" % now)
            break
        if g != b.glyphs(now) or [bytes(r) for r in rows] != [bytes(r) for r in b.rows(now)]:
            problems.append("同一时刻画面不一样（不确定）@%d" % now)
            break
        used |= {c for r in rows for c in r if c < 8}
        seen.add((tuple(g), tuple(bytes(r) for r in rows)))
    per_frame = (time.perf_counter() - t0) / 1133 / 2 * 1000
    if per_frame > 1.0:
        problems.append("太慢：每帧 %.2f ms" % per_frame)
    if len(seen) < 300:
        problems.append("几乎不动：只有 %d 种画面" % len(seen))
    for now in (flows.WRAP_MS - 50, flows.WRAP_MS, 10 * flows.WRAP_MS + 7):
        a.glyphs(now)
    white = lab.stats(cls)[0]
    return problems, per_frame, white, len(seen), used


def main():
    mod = load(sys.argv[1])
    checked, seen = watch_rot()
    for name in dir(mod):
        if getattr(mod, name) is flows.rot:
            setattr(mod, name, checked)
    for cls in mod.STYLES:
        try:
            problems, per_frame, white, distinct, used = check(cls)
        except Exception as error:      # 报出来，接着查下一款
            problems, per_frame, white, distinct, used = ["运行出错：%r" % error], 0, 0, 0, set()
        print("%-6s 槽 %d  亮 %3d%%  每帧 %.2f ms  画面 %4d 种  %s" % (
            cls.NAME, cls.SLOTS, round(white * 100), per_frame, distinct, "；".join(problems) or "通过"))
    print("rot 见过的最大值：%d（要小于 2^30 = %d）" % (seen["max"], LIMIT))


if __name__ == "__main__":
    main()
