"""待机动画实验台：在电脑上跑 flows.py 里的各款效果（或实验中的新款），模拟 1602 出图。

  python research/flow-lab/lab.py stats              每款的亮像素比例、每帧耗时、往右流的速度
  python research/flow-lab/lab.py gif <名字|all>     单款带液晶拖影的 GIF → research/flow-lab/out/
  python research/flow-lab/lab.py compare            所有候选分成两张同步播放的对比 GIF
  加 --retired                                       改看撤下的几款（research/flow-lab/retired.py）

效果类的接口见 mini/firmware-1602/flows.py 开头的说明。不碰串口。
"""
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "mini" / "firmware-1602"))
sys.path.insert(0, str(ROOT / "pc"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFont
import flows
import ui
from preview import load_font, PX, GAP, CELL_GAP, PAD, BG, OFF, ON

OUT = Path(__file__).resolve().parent / "out"
FONT = load_font()
STEP = 50                      # 每帧 50 毫秒
RISE, FALL = 70.0, 140.0       # 液晶像素点亮 / 熄灭的时间常数（毫秒），只用于预览
LEVELS = 16
CW, CH = 5 * (PX + GAP), 8 * (PX + GAP)
W, H = PAD * 2 + 16 * CW + 15 * CELL_GAP, PAD * 2 + 2 * CH + CELL_GAP
TICK = 0xDA                    # 用满 8 个自定义字符的款式，对勾改用字库里的“ﾚ”
CN = {"WAVE": ("细浪", "上一版·对照"), "SWELL": ("巨浪", ""), "FLOOD": ("洪峰", ""),
      "SURGE": ("潮头", "agy 设计"), "CURL": ("卷浪", "agy 设计"), "DEEP": ("深水", ""),
      "TWIN": ("双层浪", ""), "BRAID": ("交织浪", "agy 设计"), "RAPIDS": ("激流", ""),
      "BITS": ("比特洪流", ""), "TIDE": ("潮汐", ""), "PULSE": ("脉动", "agy 设计"),
      "ROAR": ("怒涛", "agy 设计")}
FONT[TICK] = tuple(bytes.fromhex("0010101112141800"))   # 预览字库缺这个字形，按 A00 补上


def label_font(size=18):
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def pixels(rows, glyphs):
    """2×16 格、每格 8×5 像素，按格依次展平成 0/1 列表。"""
    out = []
    for r in range(2):
        for c in range(16):
            code = rows[r][c]
            bits = glyphs[code] if code < 8 else FONT.get(code, FONT[63])
            out.extend((bits[y] >> (4 - x)) & 1 for y in range(8) for x in range(5))
    return out


def screen(style, now, done=False):
    """某一时刻屏上的两行字符码和 8 个字符点阵（含右下角对勾）。"""
    glyphs = [bytes(8)] * 8
    for i, g in enumerate(style.glyphs(now)):
        glyphs[i] = g
    rows = [bytearray(r) for r in style.rows(now)]
    if done:
        if style.SLOTS <= 7:
            glyphs[7] = b"\x00\x01\x03\x16\x1c\x08\x00\x00"
            rows[1][15] = 7
        else:
            rows[1][15] = TICK
    return rows, glyphs


def draw(level):
    img = Image.new("P", (W, H), 0)
    palette = list(BG)
    for i in range(LEVELS):
        palette += [round(o + (n - o) * i / (LEVELS - 1)) for o, n in zip(OFF, ON)]
    img.putpalette(palette)
    d = ImageDraw.Draw(img)
    i = 0
    for r in range(2):
        for c in range(16):
            x0, y0 = PAD + c * (CW + CELL_GAP), PAD + r * (CH + CELL_GAP)
            for y in range(8):
                for x in range(5):
                    left, top = x0 + x * (PX + GAP), y0 + y * (PX + GAP)
                    d.rectangle([left, top, left + PX - 1, top + PX - 1], fill=1 + round(level[i] * (LEVELS - 1)))
                    i += 1
    return img


def ghost_frames(style, ms, start=0, done=False):
    """带液晶拖影的逐帧亮度。"""
    k_on, k_off = 1 - math.exp(-STEP / RISE), 1 - math.exp(-STEP / FALL)
    level = None
    for now in range(start, start + ms, STEP):
        target = pixels(*screen(style, now, done))
        level = [float(t) for t in target] if level is None else \
            [v + (t - v) * (k_on if t > v else k_off) for v, t in zip(level, target)]
        yield level


def gif(cls, path, ms=10000, done=False):
    frames = [draw(level) for level in ghost_frames(cls(0), ms, done=done)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=STEP, loop=0)
    return path


def best_shift(a, b, p):
    """b 相对 a 往右挪了几个像素（按整屏 80 列的亮点比对，只在一个周期内找）。"""
    def cols(px):
        return [sum(px[(r * 16 + x // 5) * 40 + y * 5 + x % 5] << (r * 8 + y) for r in range(2) for y in range(8))
                for x in range(80)]
    ca, cb = cols(a), cols(b)
    score = lambda d: sum(bin(cb[x] ^ ca[(x - d) % 80]).count("1") for x in range(p, 80 - p))
    return min(range(-p // 2, p), key=score)


def stats(cls, ms=20000):
    style = cls(0)
    lit, frames, t0 = 0, set(), time.perf_counter()
    count = 0
    for now in range(0, ms, STEP):
        rows, glyphs = screen(style, now)
        px = pixels(rows, glyphs)
        lit += sum(px)
        frames.add(bytes(px))
        count += 1
    per_frame = (time.perf_counter() - t0) / count * 1000
    shifts = []
    for now in range(3000, 15000, 1500):
        a = pixels(*screen(cls(0), now))
        b = pixels(*screen(cls(0), now + 200))
        shifts.append(best_shift(a, b, 20))
    return lit / (count * 1280), len(frames), per_frame, shifts


def compare(classes, path, ms=8000, first=1, px=3):
    """几款上下排成一列，同步播放；左边标编号（和板上轮播的编号一致）、中文名和英文名。
    直接按小尺寸画像素、用固定的少量颜色，GIF 才小，手机上好看。"""
    big, small = label_font(22), label_font(13)
    unit, cell_gap, pad, label_w = px + 1, px, 8, 150
    cw, ch = 5 * unit, 8 * unit
    lw, lh = pad * 2 + 16 * cw + 15 * cell_gap, pad * 2 + 2 * ch + cell_gap
    palette = [18, 18, 22, 240, 240, 245, 150, 162, 185] + list(BG)
    for i in range(LEVELS):
        palette += [round(o + (n - o) * i / (LEVELS - 1)) for o, n in zip(OFF, ON)]
    streams = [ghost_frames(cls(0), ms) for cls in classes]
    out = []
    for levels in zip(*streams):
        page = Image.new("P", (label_w + lw + 8, (lh + 8) * len(classes) + 8), 0)
        page.putpalette(palette)
        d = ImageDraw.Draw(page)
        for n, (level, cls) in enumerate(zip(levels, classes)):
            top = 8 + n * (lh + 8)
            cn, note = CN.get(cls.NAME, (cls.NAME, ""))
            d.text((10, top + lh // 2 - 26), "%d %s" % (first + n, cn), fill=1, font=big)
            d.text((12, top + lh // 2 + 6), cls.NAME + ("  " + note if note else ""), fill=2, font=small)
            d.rectangle([label_w, top, label_w + lw - 1, top + lh - 1], fill=3)
            i = 0
            for r in range(2):
                for c in range(16):
                    x0, y0 = label_w + pad + c * (cw + cell_gap), top + pad + r * (ch + cell_gap)
                    for y in range(8):
                        for x in range(5):
                            left, upper = x0 + x * unit, y0 + y * unit
                            d.rectangle([left, upper, left + px - 1, upper + px - 1],
                                        fill=4 + round(level[i] * (LEVELS - 1)))
                            i += 1
        out.append(page)
    out[0].save(path, save_all=True, append_images=out[1:], duration=STEP, loop=0, optimize=True)
    return path


def main():
    OUT.mkdir(exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    pick = sys.argv[2] if len(sys.argv) > 2 else "all"
    pool = ui.STYLES
    if "--retired" in sys.argv:                  # 撤下的几款，留底对照用
        import retired
        pool = retired.STYLES
    classes = [c for c in pool if pick in ("all", c.NAME, c.NAME.lower())]
    if cmd == "stats":
        for cls in classes:
            white, distinct, per_frame, shifts = stats(cls)
            print("%-7s 亮 %3d%%  不同帧 %4d  每帧 %.2f ms(CPython)  0.2 秒右移 %s" % (
                cls.NAME, round(white * 100), distinct, per_frame, shifts))
    elif cmd == "gif":
        for cls in classes:
            print(gif(cls, OUT / ("%s.gif" % cls.NAME.lower())))
    elif cmd == "compare":
        half = (len(classes) + 1) // 2 if len(classes) > 5 else len(classes)
        for n, k in enumerate(range(0, len(classes), half)):
            path = compare(classes[k:k + half], OUT / ("compare-%d.gif" % (n + 1)), first=k + 1)
            print(path, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
