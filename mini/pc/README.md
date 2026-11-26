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

`render(state, variant, t, scene=...)`：scene 取 `garden`（默认）/`stars`/`tide`/`town`/`panel`（列表式）。
每个会话是一个角色（Claude 用 Clawd 小螃蟹，素材在已 gitignore 的 `assets/_private/clawd/`，缺失时用内置格子）加它的“东西”。
导出按 `frames/<型号>/<风格>/` 分文件夹，默认风格再放一份在 `frames/<型号>/`；总览图 `sim/scenes_preview.png`。
mono / glass / nano 只做了盆栽的 1 位版；黑底是 OLED 不发光的物理事实，holo 黑色即透明。
测试：`test_scenes.py`。
实时审批显示中枢公开的命令摘要，最多 240 个字符，源命令较长时可能不完整。
实时会话时长从最后一次中枢更新估算。

Nano 使用内置 ASCII 点阵，Mono 和 Glass 使用 Windows 宋体
`simsun.ttc` 的 12 像素单色点阵。彩屏使用 Windows 微软雅黑
`msyh.ttc`，**量产前换成可商用开源字体**。
Holo 导出图和仿真呈现观看方向，设备发送方调用
`device_frame(image, variant)` 获取水平镜像帧。
