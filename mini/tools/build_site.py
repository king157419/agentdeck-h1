"""把 mini/sim/page.html 和它用到的文件拷成一个独立网站文件夹（mini/web-dist/），给 Vercel 之类的静态托管用。

用法：python mini/tools/build_site.py   然后   vercel deploy mini/web-dist --prod
"""
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")  # Windows 控制台默认 cp1252，打印中文会报错

MINI = Path(__file__).resolve().parents[1]
OUT = MINI / "web-dist"
KEYS = ["nano", "mono", "glass", "square", "plus", "holo", "round"]
HEAD = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
"""


def copy(src, rel):
    dst = OUT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def main():
    keep = OUT / ".vercel"
    if OUT.exists():
        for child in OUT.iterdir():
            if child != keep:
                shutil.rmtree(child) if child.is_dir() else child.unlink()
    OUT.mkdir(exist_ok=True)
    page = (MINI / "sim" / "page.html").read_text(encoding="utf-8")
    title_end = page.index("</title>") + len("</title>")
    # 页面本来是给 Artifact 用的片段：前面补上文档头，<title>/<link>/<style> 放进 <head>
    body_start = page.index("<body") if "<body" in page else None
    if body_start is None:
        style_end = page.index("</style>") + len("</style>")
        html = HEAD + page[:style_end] + "\n</head>\n<body>\n" + page[style_end:] + "\n</body>\n</html>\n"
    else:
        html = HEAD + page
    (OUT / "index.html").write_text(html, encoding="utf-8")
    copy(MINI / "variants.json", "variants.json")
    for f in sorted((MINI / "sim" / "frames").rglob("*")):
        if f.is_file():
            copy(f, Path("frames") / f.relative_to(MINI / "sim" / "frames"))
    for f in sorted((MINI / "render" / "web").glob("*.webp")):
        copy(f, Path("render") / f.name)
    for f in sorted((MINI / "render" / "glb").glob("*.glb.json")):
        copy(f, Path("glb") / f.name)
    copy(MINI / "hw" / "drawings" / "supermini.svg", "hw/drawings/supermini.svg")
    for key in KEYS:
        for name in ["case.json", "preview.png", "wiring.svg", "drawing_display.svg", "drawing_case.svg"]:
            copy(MINI / "hw" / key / name, f"hw/{key}/{name}")
    files = [p for p in OUT.rglob("*") if p.is_file() and ".vercel" not in p.parts]
    print(f"{OUT}  {len(files)} 个文件，{sum(p.stat().st_size for p in files) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
