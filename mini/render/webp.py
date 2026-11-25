r"""把 Blender 渲染出的 PNG（mini/render/out/，不进 git）转成网页用的 WebP（mini/render/web/，进 git），
顺便把每款的主图缩小成 mini/hw/<款>/preview.png（装配说明 BUILD.md 和网页 3D 预览的占位图都用它）。

运行：D:\conda\miniconda3\python.exe mini/render/webp.py
"""

from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
HW = HERE.parent / "hw"


def main():
    out = HERE / "web"
    out.mkdir(exist_ok=True)
    for png in sorted((HERE / "out").glob("*.png")):
        if png.stem.endswith("_fast") or "check" in png.stem:
            continue
        image = Image.open(png).convert("RGB")
        target = out / f"{png.stem}.webp"
        image.save(target, "WEBP", quality=84, method=6)
        print(f"{target.name}  {target.stat().st_size // 1024} KB")
        key, _, rest = png.stem.partition("_")
        if rest == "hero_busy" and (HW / key).is_dir():
            image.resize((900, 600), Image.LANCZOS).save(HW / key / "preview.png", optimize=True)


if __name__ == "__main__":
    main()
