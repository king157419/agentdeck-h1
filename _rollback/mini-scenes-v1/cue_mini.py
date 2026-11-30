"""导出比较图、按实物尺寸模拟屏幕，以及校准显示比例。"""

import argparse
import json
import math
import os
import sys
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread
from time import monotonic
from urllib.request import ProxyHandler, Request, build_opener

from PIL import Image, ImageDraw, ImageFont, ImageTk

from cue_render import perceived_view, render
from cue_state import HUB_URL, VARIANTS, from_hub_state
from scenarios import DEMO_SECONDS, SCENARIOS, demo


SIM_DIR = Path(__file__).resolve().parents[1] / "sim"
CALIB_PATH = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "cue-mini" / "calib.json"
TOKEN_PATH = Path.home() / ".agentdeck" / "token"
NEAREST = Image.Resampling.NEAREST
FRAME_MS = 100
EXPORT_MS = 125  # 导出的演示按 8 fps，和场景动画的拍子对齐


def export_demo(variant, path, view_path=None, scene=None):
    frames, durations = [], []
    previous = None
    for ms in range(0, DEMO_SECONDS * 1000, EXPORT_MS):
        seconds = ms / 1000
        image = render(demo(seconds), variant, seconds, scene=scene)
        pixels = image.tobytes()
        if pixels == previous:
            durations[-1] += EXPORT_MS
            continue
        previous = pixels
        frames.append(image)
        durations.append(EXPORT_MS)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, optimize=True)
    if view_path is not None:
        # 网页用：人眼看到的样子，带透明度，无损动画 WebP。
        views = [perceived_view(frame, variant) for frame in frames]
        views[0].save(view_path, save_all=True, append_images=views[1:], duration=durations,
                      loop=0, lossless=True)


def contact_sheet(rows):
    # 每列标出场景，每行标出设备。所有像素图都按整数倍率缩放。
    label_width, column_width, header_height = 192, 276, 60
    row_heights = [max(image.height for image in images) + 28 for _, _, images in rows]
    sheet = Image.new("RGB", (label_width + column_width * len(SCENARIOS),
                              header_height + sum(row_heights) + 8), "#121821")
    draw = ImageDraw.Draw(sheet)
    title, label = ImageFont.load_default(size=23), ImageFont.load_default(size=16)
    draw.text((16, 30), "Cue Mini", font=title, anchor="lm", fill="white")
    for column, scenario in enumerate(SCENARIOS):
        x = label_width + column * column_width + column_width // 2
        draw.text((x, 31), scenario.replace("_", " "), font=label, anchor="mm", fill="#D5E1EF")
    top = header_height
    for (variant, scale, images), row_height in zip(rows, row_heights):
        draw.rectangle((8, top, sheet.width - 9, top + row_height - 4), fill="#202936")
        draw.text((16, top + 18), variant["name"], font=label, fill="white")
        size = f'{variant["width"]} x {variant["height"]}  /  {scale}x'
        draw.text((16, top + 42), size, font=label, fill="#A8B9CE")
        for column, image in enumerate(images):
            left = label_width + column * column_width + (column_width - image.width) // 2
            if image.mode == "1":
                emission = Image.new("RGB", image.size)
                emission.paste(variant["pixel_color"], (0, 0, *image.size), image)
                image = emission
            sheet.paste(image, (left, top + (row_height - image.height) // 2))
        top += row_height
    return sheet


def export_look(variant, scene, folder):
    """导出一种画面风格的全部静态画面和演示动画，返回每个场景的小图。"""
    folder.mkdir(parents=True, exist_ok=True)
    scale = max(1, 256 // variant["width"])
    images = []
    for name, state in SCENARIOS.items():
        image = render(state, variant, 0, scene=scene)
        image.save(folder / f"{name}.png")
        perceived_view(image, variant).save(folder / f"view_{name}.png")
        images.append(image.resize((image.width * scale, image.height * scale), NEAREST))
    export_demo(variant, folder / "demo.gif", folder / "view.webp", scene)
    return scale, images


def export():
    """每块屏每种画面风格一个文件夹：frames/<型号>/<风格>/；默认风格的文件再放一份在 frames/<型号>/。"""
    import shutil
    from cue_scenes import DEFAULT_SCENE, scenes_for

    rows = []
    for variant_id, variant in VARIANTS.items():
        folder = SIM_DIR / "frames" / variant_id
        for scene in scenes_for(variant):
            scale, images = export_look(variant, scene, folder / scene)
            size = sum(path.stat().st_size for path in (folder / scene).iterdir())
            print(f"mini/sim/frames/{variant_id}/{scene}/  {len(images)} 张 + demo ({size:,} bytes)")
            if scene == DEFAULT_SCENE:
                rows.append((variant, scale, images))
                for path in (folder / scene).iterdir():
                    shutil.copyfile(path, folder / path.name)
    sheet = SIM_DIR / "contact_sheet.png"
    contact_sheet(rows).save(sheet)
    print(sheet.relative_to(SIM_DIR.parent.parent).as_posix())
    preview = SIM_DIR / "scenes_preview.png"
    scenes_preview().save(preview)
    print(preview.relative_to(SIM_DIR.parent.parent).as_posix())


def scenes_preview():
    """氛围画面总览：方屏上每种风格 × 每个状态，再加其他屏的版本。像素按整数倍放大。"""
    from cue_scenes import SCENES

    from cue_render import font

    label = font(15)
    names = ("idle", "working", "mixed", "approval", "done_error", "busy")
    gap, head = 8, 26
    square = VARIANTS["square"]
    blocks = []  # (标题, [[图…]…])
    rows = [[render(SCENARIOS[n], square, 0.5, scene=sc) for n in names] for sc in (*SCENES, "panel")]
    blocks.append((f"Square 240x240 · 每行一种风格（盆栽 星图 潮汐 小楼 列表）· 每列一个状态：{' / '.join(names)}", rows, 1))
    others = (("mono", "garden"), ("glass", "garden"), ("nano", "garden"))
    shots = []
    for key, sc in others:
        v = VARIANTS[key]
        shots.append([perceived_view(render(SCENARIOS[n], v, 0.5, scene=sc), v).convert("RGB")
                      for n in ("mixed", "approval", "done_error")])
    blocks.append(("Mono 128x64 / Glass 128x64（透明处显示为暗）/ Nano 72x40 · 3x · mixed approval done_error", shots, 3))
    holo = VARIANTS["holo"]
    blocks.append(("Holo 240x240（黑色 = 透明）· 盆栽 星图 潮汐 小楼", [[render(SCENARIOS["mixed"], holo, 0.5, scene=sc)
                                                              for sc in SCENES]], 1))
    extra = [render(SCENARIOS["mixed"], VARIANTS["round"], 0.5, scene=sc) for sc in SCENES[:2]]
    extra += [render(SCENARIOS["busy"], VARIANTS["plus"], 0.5, scene=sc) for sc in SCENES[:2]]
    blocks.append(("Round 240（盆栽 星图）· Plus 240x320（盆栽 星图，7 个会话只显示 6 个）", [extra], 1))
    width = max(sum(im.width * scale + gap for im in row[:]) for _, rows_, scale in blocks for row in rows_) + gap
    height = sum(head + sum(max(im.height for im in row) * scale + gap for row in rows_)
                 for _, rows_, scale in blocks) + gap
    sheet = Image.new("RGB", (width, height), "#1B1F27")
    draw = ImageDraw.Draw(sheet)
    top = gap
    for title, rows_, scale in blocks:
        draw.text((gap, top + 2), title, font=label, fill="#D5E1EF")
        top += head
        for row in rows_:
            left = gap
            for im in row:
                big = im.resize((im.width * scale, im.height * scale), NEAREST)
                sheet.paste(big, (left, top))
                left += big.width + gap
            top += max(im.height for im in row) * scale + gap
    return sheet


def read_hub(opener):
    # 只读本地中枢令牌，不创建文件，也不通过系统代理转发令牌。
    try:
        token = TOKEN_PATH.read_text(encoding="ascii").strip()
        if not token:
            return None
        request = Request(HUB_URL, headers={"X-AgentDeck-Token": token})
        with opener.open(request, timeout=0.45) as response:
            data = json.load(response)
        if isinstance(data, dict) and "sessions" in data:
            return from_hub_state(data)
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def hub_or_demo():
    """给 run 用的状态源：中枢连得上就用真数据，否则放 demo 时间线。"""
    opener = build_opener(ProxyHandler({}))
    started = monotonic()

    def next_state():
        seconds = monotonic() - started
        hub = read_hub(opener)
        if hub is not None:
            return hub, seconds, "Hub /state"
        return demo(seconds), seconds, "demo"

    return next_state


def demo_at(seconds):
    """给 run --dry-run 用的状态源：固定时刻的 demo 画面，结果可复现。"""
    return demo(seconds), seconds, "demo"


def poll_hub(results, stop):
    opener = build_opener(ProxyHandler({}))
    while not stop.is_set():
        results.put(read_hub(opener))
        stop.wait(0.7)


def positive_float(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError("请输入大于 0 的有限数值")
    return number


def display_scale(root, override):
    if override is not None:
        return override
    try:
        return positive_float(json.loads(CALIB_PATH.read_text(encoding="utf-8"))["px_per_mm"])
    except (OSError, ValueError, KeyError, TypeError):
        return root.winfo_fpixels("1m")


def calibrate():
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Cue Mini · 实物尺寸校准")
    initial = display_scale(root, None)
    largest = max(initial, min(initial * 2, (root.winfo_screenwidth() - 100) / 85.6,
                               (root.winfo_screenheight() - 200) / 54))
    scale = tk.DoubleVar(value=initial)
    message = tk.StringVar(value="把银行卡贴到屏幕上，拖动滑块，使外框与卡片边缘重合。")
    ttk.Label(root, textvariable=message, padding=16).pack()
    canvas = tk.Canvas(root, width=round(85.6 * largest) + 40,
                       height=round(54 * largest) + 40, background="#ECEFF4", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    def draw_card(_=None):
        px = scale.get()
        width, height = 85.6 * px, 54 * px
        canvas.delete("all")
        canvas.create_rectangle(20, 20, 20 + width, 20 + height, fill="#18324A", outline="")
        canvas.create_text(20 + width / 2, 20 + height / 2,
                           text="85.6 × 54 mm", fill="white", font=("Segoe UI", 15))

    def save():
        try:
            CALIB_PATH.parent.mkdir(parents=True, exist_ok=True)
            CALIB_PATH.write_text(json.dumps({"px_per_mm": round(scale.get(), 6)}, indent=2) + "\n",
                                 encoding="utf-8")
        except OSError as error:
            message.set(f"保存失败（{error}）")
        else:
            message.set(f"已保存 {scale.get():.3f} px/mm")

    ttk.Scale(root, variable=scale, from_=initial / 2, to=largest,
              command=draw_card).pack(fill="x", padx=20, pady=12)
    ttk.Button(root, text="保存校准", command=save).pack(pady=(0, 14))
    draw_card()
    root.mainloop()


def preview_photo(image, variant, size):
    # 模拟器按观看方向显示。玻璃未点亮的区域、棱镜的黑色区域均透出背景。
    image = image.resize(size, NEAREST)
    if image.mode == "1":
        off = (255, 255, 255, 0) if variant["transparent"] else "#070D13"
        emission = Image.new("RGBA", size, variant["pixel_color"])
        preview = Image.new("RGBA", size, off)
        preview.paste(emission, mask=image)
    else:
        preview = image.convert("RGBA")
        if variant["mirror"]:
            mask = image.convert("L").point(lambda level: 255 if level else 0)
            preview.putalpha(mask)
        elif variant["shape"] == "round":
            mask = Image.new("L", size)
            ImageDraw.Draw(mask).ellipse((0, 0, size[0] - 1, size[1] - 1), fill=255)
            preview.putalpha(mask)
    return ImageTk.PhotoImage(preview)


def screen_canvas(parent, variant, px_per_mm):
    import tkinter as tk

    area = variant["active_area_mm"]
    width = max(1, round(area["width"] * px_per_mm))
    height = max(1, round(area["height"] * px_per_mm))
    holo = variant["mirror"]
    glass = variant["transparent"] and not holo
    case_size = max(width, round(variant["prism_mm"] * px_per_mm)) if holo else width
    case_height = max(height, case_size) if holo else height
    margin = 10
    depth = max(7, round(case_size * 0.17)) if holo else 0
    canvas = tk.Canvas(parent, width=case_size + margin * 2 + depth,
                       height=case_height + margin * 2 + depth,
                       background="#EBF2F7", highlightthickness=0)
    left, top = margin, margin + depth
    right, bottom = left + case_size, top + case_height
    if holo:
        canvas.create_polygon(left, top, left + depth, top - depth, right + depth, top - depth,
                              right, top, fill="#F9FEFF", outline="#7AABBB")
        canvas.create_polygon(right, top, right + depth, top - depth, right + depth, bottom - depth,
                              right, bottom, fill="#B9D9E4", outline="#7AABBB")
        canvas.create_rectangle(left, top, right, bottom, fill="#D1E8EF", outline="#7AABBB")
        canvas.create_line(left + depth, top, left + depth, bottom - depth,
                           right + depth, bottom - depth, fill="#BDDAE6")
    elif glass:
        canvas.create_rectangle(left - 2, top - 2, right + 2, bottom + 2,
                                fill="#E1F0F3", outline="#7AABBB")
        for x in range(left + 10, right, 10):
            canvas.create_line(x, top, x, bottom, fill="#D1E6E8")
        for y in range(top + 10, bottom, 10):
            canvas.create_line(left, y, right, y, fill="#D1E6E8")
    elif variant["shape"] == "round":
        canvas.create_oval(left - 3, top - 3, right + 3, bottom + 3, fill="#151D28", outline="")
    else:
        canvas.create_rectangle(left - 3, top - 3, right + 3, bottom + 3, fill="#151D28", outline="")
    item = canvas.create_image(left + (case_size - width) // 2, top + (case_height - height) // 2,
                               anchor="nw")
    canvas.pack(padx=6, pady=5)
    return canvas, item, (width, height)


def simulate(variants, requested_scale, exit_after):
    import tkinter as tk

    root = tk.Tk()
    root.title("Cue Mini · 正在连接中枢")
    root.configure(background="#EBF2F7", padx=12, pady=12)
    px_per_mm = display_scale(root, requested_scale)
    screens = []
    for index, variant in enumerate(variants):
        panel = tk.Frame(root, background="#EBF2F7", padx=6, pady=6)
        panel.grid(row=index // 4, column=index % 4, sticky="n")
        tk.Label(panel, text=variant["name"], background="#EBF2F7", foreground="#22374A",
                 font=("Segoe UI", 10, "bold")).pack()
        screens.append((variant, *screen_canvas(panel, variant, px_per_mm)))
    results, stop = SimpleQueue(), Event()
    worker = Thread(target=poll_hub, args=(results, stop), daemon=True)
    worker.start()
    hub_state, source = None, None
    started = monotonic()
    demo_started = started
    photos = []
    callback_error = None

    def update():
        nonlocal hub_state, source, photos, demo_started
        try:
            while True:
                hub_state = results.get_nowait()
                current = "Hub /state" if hub_state is not None else "demo"
                if current != source:
                    if current == "demo" and source is not None:
                        demo_started = monotonic()
                    source = current
                    root.title(f"Cue Mini · {source}")
                    print(f"sim source: {source}", flush=True)
        except Empty:
            pass
        seconds = monotonic() - (started if hub_state is not None else demo_started)
        state = hub_state if hub_state is not None else demo(seconds)
        next_photos = []
        for variant, canvas, item, size in screens:
            photo = preview_photo(render(state, variant, seconds), variant, size)
            canvas.itemconfigure(item, image=photo)
            next_photos.append(photo)
        photos = next_photos
        root.after(FRAME_MS, update)

    def fail_callback(_kind, error, traceback):
        nonlocal callback_error
        callback_error = error.with_traceback(traceback)
        root.destroy()

    root.report_callback_exception = fail_callback
    print(f"sim opened: {len(screens)} screens at {px_per_mm:.3f} px/mm", flush=True)
    if exit_after is not None:
        root.after(round(exit_after * 1000), root.destroy)
    try:
        update()
        root.mainloop()
        if callback_error is not None:
            raise callback_error
    finally:
        stop.set()
        worker.join(timeout=0.6)


def main():
    # 输出被管道转走时 Windows 默认不是 UTF-8，中文会直接报错。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export", help="导出原生分辨率的 PNG、GIF 和比较图")
    commands.add_parser("calibrate", help="用实物银行卡校准显示比例")
    sim = commands.add_parser("sim", help="打开实物尺寸模拟窗口")
    selection = sim.add_mutually_exclusive_group(required=True)
    selection.add_argument("--variant", choices=VARIANTS)
    selection.add_argument("--all", action="store_true")
    sim.add_argument("--px-per-mm", type=positive_float, help="手动指定每毫米的显示像素数")
    sim.add_argument("--exit-after", type=positive_float, help="指定秒数后自动退出")
    run = commands.add_parser("run", help="把画面经 USB 发给真机；--dry-run 只统计字节数")
    run.add_argument("--port", help="设备串口，例如 COM5")
    run.add_argument("--variant", choices=VARIANTS,
                     help="真机默认按握手自动识别；--dry-run 时必须指定")
    run.add_argument("--fps", type=positive_float, default=5, help="每秒推送次数，默认 5")
    run.add_argument("--dry-run", action="store_true", help="不开串口，模拟推送 demo")
    run.add_argument("--seconds", type=positive_float, default=16, help="--dry-run 模拟时长")
    run.add_argument("--out", help="--dry-run 时把所有包写进这个文件")
    args = parser.parse_args()
    if args.command == "export":
        export()
    elif args.command == "calibrate":
        calibrate()
    elif args.command == "run":
        from cue_serial import dry_run, run as run_device

        if args.dry_run:
            if not args.variant:
                parser.error("--dry-run 需要 --variant")
            dry_run(args.variant, demo_at, seconds=args.seconds, fps=args.fps, out=args.out)
        else:
            if not args.port:
                parser.error("真机模式需要 --port，例如 --port COM5")
            run_device(args.port, hub_or_demo(), fps=args.fps, override=args.variant)
    else:
        variants = VARIANTS.values() if args.all else [VARIANTS[args.variant]]
        simulate(variants, args.px_per_mm, args.exit_after)


if __name__ == "__main__":
    main()
