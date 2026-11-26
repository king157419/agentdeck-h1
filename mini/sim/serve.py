"""本地打开 Cue Mini 对比页：把 page.html 套上外壳，并按发布时的目录结构提供文件。

运行：D:\\conda\\miniconda3\\python.exe mini/sim/serve.py   然后打开 http://127.0.0.1:8766/
"""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import sys

MINI = Path(__file__).resolve().parents[1]
PORT = int(os.environ.get("PORT") or (sys.argv[1] if len(sys.argv) > 1 else 8766))
# 发布后的路径 → 仓库里的位置
ROUTES = {"variants.json": MINI / "variants.json", "frames/": MINI / "sim" / "frames", "hw/": MINI / "hw",
          "render/": MINI / "render" / "web", "glb/": MINI / "render" / "glb"}
SHELL = ('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
         '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
         '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
         'body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>'
         '</head><body>{page}</body></html>')


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".webp": "image/webp",
                      ".stl": "model/stl", ".json": "application/json", ".svg": "image/svg+xml", ".glb": "model/gltf-binary"}

    def do_GET(self):
        path = self.path.split("?", 1)[0].lstrip("/")
        if path in ("", "index.html"):
            body = SHELL.replace("{page}", (MINI / "sim" / "page.html").read_text(encoding="utf-8")).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def translate_path(self, path):
        clean = path.split("?", 1)[0].lstrip("/")
        for prefix, target in ROUTES.items():
            if clean == prefix or (prefix.endswith("/") and clean.startswith(prefix)):
                rest = clean[len(prefix):]
                resolved = (target / rest).resolve() if rest else target
                if MINI in resolved.parents or resolved == target:
                    return str(resolved)
        return str(MINI / "sim" / "__not_found__")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), partial(Handler, directory=str(MINI)))
    print(f"Cue Mini 对比页：http://127.0.0.1:{PORT}/", flush=True)
    server.serve_forever()
