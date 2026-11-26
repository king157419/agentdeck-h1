# Cue Mini

只看 agent 状态的小屏。画面在电脑上画好，经 USB 发给 ESP32 推到屏上；同一份画面代码也驱动电脑上的仿真窗口，所以仿真看到的就是真机会显示的。

7 款屏的方案（像素、透明与否、造型各不相同），数据都在 [variants.json](variants.json)：

| id | 屏 | 分辨率 | 造型 |
|---|---|---|---|
| nano | 0.42" OLED（板载） | 72×40 | 躺着的小斜块 |
| mono | 1.3" OLED | 128×64 | 小显示器 |
| glass | 1.51" 透明 OLED | 128×64 | 底座 + 竖立的透明玻璃 |
| square | 1.54" IPS | 240×240 | 小显示器 |
| plus | 2.0" IPS | 240×320 | 小显示器（竖） |
| holo | 1.3" IPS + 分光棱镜 | 240×240 | 画面浮在透明立方体里 |
| round | 1.28" 圆形 IPS | 240×240 | 圆形仪表盘 |

## 文件夹

- `pc/`：电脑端。渲染画面、仿真窗口、导出图、USB 发送（`cue_mini.py export / sim / calibrate / run`）。
- `sim/`：导出的画面（每款 6 个场景 + 演示动画）和对比网页 `page.html`。
- `firmware-cue/`：7 款共用的固件（PlatformIO），协议见 `PROTOCOL.md`。
- `hw/<id>/`：每款的外壳模型（STL/STEP）、接线图、装配说明 `BUILD.md`；生成脚本 `case.py`、`wiring.py`、`docs.py`。
  尺寸按卖家尺寸图（来源见 `research/history/2026-11-25-module-dims.md` 和 `-dims-2.md`），到货先量。
  `check_fit.py` 做干涉检查（零件两两求交、内部零件不许露出外壳），`case.py` 出图前自动跑，有穿模就停。
  `drawings.py` 出尺寸图：`hw/<id>/drawing_display`、`drawing_case`、`hw/drawings/supermini`（DXF + SVG），橙色 ≈ 是估计值。
- `render/`：Blender 照片级效果图。`render.py` 在 Blender 里摆好外壳、屏幕真实画面、桌面和硬币，用 Cycles 渲染；
  网页用的 WebP 在 `render/web/`；`--glb` 导出网页 3D（Google model-viewer）用的 `render/glb/<id>.glb`。
  Blender 4.5 LTS 装在 `D:\desk\hardware\.blender`。
- 屏上只写大致状态：`pc/cue_brief.py` 把 hook 给的命令原文归类成“跑测试”“改 auth.py”这样的短句，命令不上屏。
- `wokwi/<id>/`：Wokwi 仿真工程，在 VS Code 里跑真固件，电脑端经 `rfc2217://localhost:4000` 发画面。见 `wokwi/README.md`。
- `firmware-1602/`：上一代 1602 字符屏固件（MicroPython）。
- `firmware-color/`：早期 Wokwi 彩屏仿真草稿。
- `sim-web/`：早期网页画面原型。
- `experiments/esp32/`：早期 ESP32 实验。

## 常用命令

```powershell
D:\conda\miniconda3\python.exe mini\pc\cue_mini.py sim --all          # 7 款按实物大小一起模拟，有中枢就用真数据
D:\conda\miniconda3\python.exe mini\pc\cue_mini.py export             # 重新导出画面
D:\conda\miniconda3\python.exe mini\pc\cue_mini.py run --port COM5    # 推到真机
D:\conda\envs\cad\python.exe mini\hw\case.py --all                    # 重新生成外壳（先过干涉检查）
D:\conda\envs\cad\python.exe mini\hw\drawings.py                      # 重新出尺寸图
D:\desk\hardware\.blender\blender-4.5.15-windows-x64\blender.exe -b --factory-startup -P mini\render\render.py -- --all   # 重新渲染效果图
D:\conda\miniconda3\python.exe mini\render\webp.py                   # 效果图转成网页用的 WebP
```

共用电脑端（hook、会话状态）目前在根目录 `pc/`。
