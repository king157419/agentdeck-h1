"""从 mini/variants.json 生成每款的接线图 mini/hw/<id>/wiring.svg（只用标准库）。

运行：D:\\conda\\miniconda3\\python.exe mini/hw/wiring.py
"""

import json
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
VARIANTS = json.loads((HERE.parent / "variants.json").read_text(encoding="utf-8"))
FONT = "'Noto Sans SC','Microsoft YaHei',system-ui,sans-serif"
MONO = "'JetBrains Mono',Consolas,monospace"
INK, MUTED, LINE, CARD = "#1C232C", "#5C6773", "#D5DBE1", "#FFFFFF"
ROW = 34


def text(x, y, value, size=13, color=INK, anchor="start", weight=400, family=FONT):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(value)}</text>')


def wiring_svg(variant):
    pins = variant["wiring"]["pins"]
    controller = variant["controller"]
    if not pins:
        width, height = 640, 190
        body = [
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{CARD}" stroke="{LINE}"/>',
            text(28, 46, f"{variant['name']} · 接线", 17, weight=700),
            f'<rect x="28" y="70" width="190" height="88" rx="8" fill="#EEF3F7" stroke="#9AA8B5"/>',
            f'<rect x="74" y="88" width="98" height="36" rx="3" fill="#0B0F14"/>',
            text(123, 111, "0.42\" OLED", 11, "#9BDFFF", "middle", family=MONO),
            text(123, 146, controller, 11, MUTED, "middle"),
            text(250, 98, "免接线", 22, weight=700),
            text(250, 126, "屏幕焊在板子上，USB-C 线插电脑就能用。", 13, MUTED),
            text(250, 148, "外壳从后面滑进去即可。", 13, MUTED),
        ]
        return _wrap(width, height, body)

    top = 96
    rows = len(pins)
    block_h = rows * ROW + 24
    width, height = 680, top + block_h + 64 + rows * 0 + 40
    board_x, board_w = 40, 190
    screen_x, screen_w = 450, 190
    body = [
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{CARD}" stroke="{LINE}"/>',
        text(28, 42, f"{variant['name']} · 接线", 17, weight=700),
        text(28, 66, "同名的脚连同名的口；线的颜色只是建议，方便你核对。", 12, MUTED),
        f'<rect x="{board_x}" y="{top - 12}" width="{board_w}" height="{block_h}" rx="8" fill="#EEF3F7" stroke="#9AA8B5"/>',
        text(board_x + 14, top + block_h + 8, controller, 12, MUTED),
        f'<rect x="{screen_x}" y="{top - 12}" width="{screen_w}" height="{block_h}" rx="8" fill="#10161D" stroke="#10161D"/>',
        text(screen_x + 14, top + block_h + 8, variant["display"], 12, MUTED),
    ]
    for index, pin in enumerate(pins):
        y = top + 8 + index * ROW
        bx, sx = board_x + board_w, screen_x
        body.append(text(bx - 16, y + 5, pin["board"], 13, INK, "end", 600, MONO))
        body.append(f'<circle cx="{bx - 6}" cy="{y}" r="4.5" fill="#C9A227" stroke="#7A6418"/>')
        body.append(text(sx + 16, y + 5, pin["screen"], 13, "#E8EDF2", "start", 600, MONO))
        body.append(f'<circle cx="{sx + 6}" cy="{y}" r="4.5" fill="#C9A227" stroke="#7A6418"/>')
        path = f"M{bx - 6},{y} C{bx + 80},{y} {sx - 80},{y} {sx + 6},{y}"
        body.append(f'<path d="{path}" fill="none" stroke="#1C232C" stroke-width="5.5" stroke-linecap="round" opacity="0.18"/>')
        body.append(f'<path d="{path}" fill="none" stroke="{pin["color"]}" stroke-width="3.5" stroke-linecap="round"/>')
    note = variant["wiring"]["note"]
    body.append(text(28, height - 20, note if len(note) < 58 else note[:57] + "…", 12, MUTED))
    return _wrap(width, height, body)


def _wrap(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img">\n  ' + "\n  ".join(body) + "\n</svg>\n")


def main():
    for key, variant in VARIANTS.items():
        folder = HERE / key
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "wiring.svg").write_text(wiring_svg(variant), encoding="utf-8")
        print(f"mini/hw/{key}/wiring.svg  {len(variant['wiring']['pins'])} 根线")


if __name__ == "__main__":
    main()
