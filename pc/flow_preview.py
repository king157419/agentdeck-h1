"""离线生成待机动画的整套流程 GIF：不碰串口，只跑纯 UI。

按 1602 液晶的慢响应加了拖影（点亮快、熄灭慢），让预览接近实物观感。
  python pc/flow_preview.py            输出 mini/firmware-1602/preview-flow.gif
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mini" / "firmware-1602"))
from PIL import Image, ImageDraw
from ui import UI
from sim import FakeLCD
from preview import load_font, PX, GAP, CELL_GAP, PAD, BG, OFF, ON

STEP = 50                     # 每帧 50 毫秒，和板子主循环的节奏接近
RISE, FALL = 70.0, 140.0      # 液晶像素点亮 / 熄灭的时间常数（毫秒），只用于预览
LEVELS = 16                   # 像素亮度分级，调色板 = 背景 + 16 级
SCRIPT = [                    # (时刻毫秒, 串口命令)：先看 1 秒原画面，再进待机动画（巨浪），最后被"等你"打断
    (0, "set cc-a done h1-firmware"),
    (0, "saver style swell"),
    (1000, "saver now"),
    (11000, "set cc-a wait h1-firmware"),
]
END = 12500


def pixels(rows, glyphs, font):
    """整屏 2×16 格、每格 8×5 像素，按格依次展平成 0/1 列表。"""
    out = []
    for r in range(2):
        for c in range(16):
            code = rows[r][c]
            bits = glyphs[code] if code < 8 else font.get(code, font[63])
            out.extend((bits[y] >> (4 - x)) & 1 for y in range(8) for x in range(5))
    return out


def draw(level):
    cw, chh = 5 * (PX + GAP), 8 * (PX + GAP)
    img = Image.new("P", (PAD * 2 + 16 * cw + 15 * CELL_GAP, PAD * 2 + 2 * chh + CELL_GAP), 0)
    palette = list(BG)
    for i in range(LEVELS):
        palette += [round(o + (n - o) * i / (LEVELS - 1)) for o, n in zip(OFF, ON)]
    img.putpalette(palette)
    d = ImageDraw.Draw(img)
    i = 0
    for r in range(2):
        for c in range(16):
            x0, y0 = PAD + c * (cw + CELL_GAP), PAD + r * (chh + CELL_GAP)
            for y in range(8):
                for x in range(5):
                    left, top = x0 + x * (PX + GAP), y0 + y * (PX + GAP)
                    d.rectangle([left, top, left + PX - 1, top + PX - 1],
                                fill=1 + round(level[i] * (LEVELS - 1)))
                    i += 1
    return img


def main():
    font = load_font()
    lcd = FakeLCD()
    ui = UI(lcd, lambda value: None)
    k_on, k_off = 1 - math.exp(-STEP / RISE), 1 - math.exp(-STEP / FALL)
    pending, frames, level = list(SCRIPT), [], None
    for now in range(0, END, STEP):
        while pending and pending[0][0] <= now:
            reply = ui.handle(pending.pop(0)[1], now)
            assert reply and reply.startswith("ok "), reply
        ui.render(now)
        target = pixels(lcd.rows, lcd.glyphs, font)
        level = [float(t) for t in target] if level is None else \
            [v + (t - v) * (k_on if t > v else k_off) for v, t in zip(level, target)]
        frames.append(draw(level))
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "mini" / "firmware-1602" / "preview-flow.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=STEP, loop=0)
    print("Wrote %d frames (%.1f s) -> %s, %d KB" % (len(frames), END / 1000, out, out.stat().st_size // 1024))


if __name__ == "__main__":
    main()
