# Cue Mini 电脑端渲染与仿真

从仓库根目录使用 Python 3.13 运行。

```powershell
& D:/conda/miniconda3/python.exe mini/pc/cue_mini.py export
& D:/conda/miniconda3/python.exe mini/pc/cue_mini.py sim --all
& D:/conda/miniconda3/python.exe mini/pc/cue_mini.py sim --variant holo --px-per-mm 3.78
& D:/conda/miniconda3/python.exe mini/pc/cue_mini.py calibrate
& D:/conda/miniconda3/python.exe mini/pc/test_render.py
```

七款屏的规格集中在 `mini/variants.json`。对照图位于
`mini/sim/contact_sheet.png`，原生 PNG 和演示 GIF 位于 `mini/sim/frames/`。
把银行卡贴到显示器上再拖动校准滑块，结果保存在
`%APPDATA%/cue-mini/calib.json`。换显示器或系统缩放后重新校准。

仿真只读连接本机中枢 `http://127.0.0.1:47800/state`，沿用
`~/.agentdeck/token`。中枢无法访问时播放 20 秒循环演示。

## 氛围画面（cue_scenes.py）

`render(state, variant, t, scene=...)`：scene 取 `shore`（默认，一幅画）/`panel`（列表式）。
所有会话合成一幅海边小画：盆栽每一枝 = 一个干活的会话（出错的发黄、头顶下雨），漂流瓶 = 等你确认，
新土里开花 = 做完、埋着种子 = 歇着；只有一只小螃蟹（Clawd，素材在已 gitignore 的 `assets/_private/clawd/`，
缺失时用内置格子）跑去最要紧的地方。哪个会话属于哪个 agent 只用颜色暗示（花苞、瓶塞、花心）。
导出按 `frames/<型号>/<风格>/` 分文件夹，默认风格再放一份在 `frames/<型号>/`；总览图 `sim/scenes_preview.png`。
mono / glass / nano 画同一幅画的 1 位线稿；黑底是 OLED 不发光的物理事实，holo 黑色即透明。
网站版：`python mini/tools/build_site.py` 生成 `mini/web-dist/`（已 gitignore），再 `vercel deploy mini/web-dist --prod`。
线上地址 https://web-dist-mu-one.vercel.app （项目 web-dist）。本机 Node 22.18 走 7897 代理会 TLS 断开，
部署时先清掉 `HTTPS_PROXY`/`HTTP_PROXY` 再跑 vercel（开着 Clash TUN 时直连能通）。
测试：`test_scenes.py`。
实时审批显示中枢公开的命令摘要，最多 240 个字符，源命令较长时可能不完整。
实时会话时长从最后一次中枢更新估算。

Nano 使用内置 ASCII 点阵，Mono 和 Glass 使用 Windows 宋体
`simsun.ttc` 的 12 像素单色点阵。彩屏使用 Windows 微软雅黑
`msyh.ttc`，**量产前换成可商用开源字体**。
Holo 导出图和仿真呈现观看方向，设备发送方调用
`device_frame(image, variant)` 获取水平镜像帧。
