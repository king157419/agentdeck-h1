# 简报 A：Cue Mini 渲染器 + 仿真（7 款屏）

## 目标
用户在纠结 Cue Mini 用什么像素的屏。先在仿真里把 7 款都做出来让他比。
架构定为**电脑端渲染**：所有画面由电脑上的 Python（PIL）画好，USB 把像素发给 ESP32，ESP32 只负责把像素推到屏上。
所以仿真看到的画面 = 真机会显示的画面（同一份渲染代码）。本简报只做电脑端渲染、仿真窗口、导出图；固件、外壳、网页是后续简报。

## 7 款（写进 `mini/variants.json`，作为后续所有简报的唯一数据源）
| id | 名称 | 屏 | 驱动/接口 | 分辨率 | 尺寸 | 颜色 | 主控 |
|---|---|---|---|---|---|---|---|
| nano | Cue Mini Nano | 0.42" OLED（板载） | SSD1306 72×40 I2C（SDA=5, SCL=6） | 72×40 | 0.42" 对角 | 单色白 | ESP32-C3 0.42 OLED 一体板 |
| mono | Cue Mini Mono | 1.3" OLED | SH1106 I2C 4 针 | 128×64 | 1.3" 对角 | 单色白 | ESP32-S3 SuperMini |
| glass | Cue Mini Glass | 1.51" 透明 OLED（带转接板） | SSD1309 SPI | 128×64 | 1.51" 对角 | 单色淡蓝，透明 | ESP32-S3 SuperMini |
| square | Cue Mini Square | 1.54" IPS | ST7789 SPI | 240×240 | 1.54" 对角 | 彩色 | ESP32-S3 SuperMini |
| plus | Cue Mini Plus | 2.0" IPS | ST7789 SPI | 240×320 竖屏 | 2.0" 对角 | 彩色 | ESP32-S3 SuperMini |
| holo | Cue Mini Holo | 1.3" IPS + 25.4mm 分光棱镜 | ST7789 SPI | 240×240 | 1.3" 对角 | 彩色，画面浮在透明立方体里，黑色=透明，发给设备的帧要水平镜像 | ESP32-S3 SuperMini |
| round | Cue Mini Round | 1.28" 圆形 IPS | GC9A01 SPI | 240×240（圆形可视区） | 圆直径 1.28" | 彩色 | ESP32-S3 SuperMini |

variants.json 每款还要有：`ppi`、`active_area_mm`（按对角线和长宽比算；round 用直径）、`transparent`、`shape`(rect/round)、`mirror`、`pixel_color`（单色屏的发光颜色）、`layout`（nano / mono128 / sq240 / tall240x320 / round240）。
价格、时间、接线、外壳尺寸字段先留空对象，后续简报填。

## 要做的事
1. `mini/pc/` 新建（全部中文注释、Python 3.13、只用 PIL + 标准库 + 已装的 pyserial，**不要安装或下载任何东西**）：
   - `cue_state.py`：状态模型 `Session`（agent: claude/codex/deepseek/other，title，project，status: RUN/ASK/DONE/ERR/IDLE，tool，detail，elapsed 秒，focused）+ `Pending`（审批：哪个会话、命令全文、风险 LOW/HIGH）。
     另写 `from_hub_state(json)`：把现有中枢 `pc/hub.py` 的 `/state` 返回转成这个模型（先 Grep `/state` 和端口常量 `PORT` 看实际字段，不要通读 hub.py）。
   - `scenarios.py`：6 个静态场景 `idle`（没有会话，显示“Ready / 等你开工”）、`working`（Claude 运行中改 auth.py、Codex 思考中、DeepSeek 空闲）、`approval`（Codex 等批准 `git push --force origin main`，HIGH）、`done_error`（Claude 完成、Codex 出错、DeepSeek 运行）、`busy`（7 个会话，测溢出）、`long_title`（很长的中文标题和路径）；外加约 16 秒的 `demo` 时间线把前几个串起来。
   - `cue_render.py`：`render(state, variant, t) -> PIL.Image`，原生分辨率；彩屏 RGB，单色屏 mode "1"。按 `layout` 分 5 套布局：
     - `tall240x320`：顶栏（Cue 标、在跑/在等计数）+ 最多 6 行会话（agent 色块徽标、标题、工具/状态、时长、状态色条，焦点行高亮）；有审批时顶部出现审批卡（命令 2–3 行、风险色）。
     - `sq240`：2×2 会话卡 + “+N”溢出；有审批时整屏变审批卡。holo 也用它，但背景必须纯黑、颜色更亮。
     - `round240`：外圈按会话数分段的状态色环，中间显示最需要你的那个会话；内容不能出圆。
     - `mono128`：12px 中文点阵字（先试 Windows 的 simsun.ttc 12px 内嵌点阵，用 `getmask(mode="1")`，糊了就换别的方案并说明），3–4 行会话；审批时反色全屏提示。
     - `nano`：只用 ASCII 5×7 点阵字（自己内置字形表），大图标显示最紧急的状态 + 数量，比如等批准时 “CX ASK”。
     状态色：运行 #22C55E、等你 #F59E0B、完成 #3B82F6、出错 #EF4444、空闲 #6B7280；高风险审批红色闪烁。agent 品牌色：Claude #D97757、Codex #10A37F、DeepSeek #4D6BFE。图标自己画简单原创像素图，不要照搬官方 logo。
     彩屏中文用 `msyh.ttc`（README 里注明：量产前换成可商用开源字体）。文字超出就截断加“…”，渲染器记录越界，测试要能抓到。
   - `cue_mini.py` 命令行：
     - `export`：每款每个场景导出原生分辨率 PNG 到 `mini/sim/frames/<id>/<scenario>.png`，每款导出 `demo.gif`（相同帧合并、按帧设时长、尽量小）；另出一张 `mini/sim/contact_sheet.png`（7 款 × 6 场景，最近邻放大，带标注），给我审图用。
     - `sim --variant <id>` / `sim --all`：Tk 窗口按**实物大小**显示屏幕（带简单边框；glass 要像透明玻璃叠在浅色背景上、holo 像透明立方体里的浮空画面）。数据源：中枢 `/state` 连得上就用真数据，连不上自动放 demo 时间线；窗口标题写当前数据源。实物大小靠 `--px-per-mm` 参数，加一个 `calibrate` 子命令（屏上画一张银行卡 85.6×54mm，用户拖滑块对齐，结果存到 `%APPDATA%/cue-mini/calib.json`）。
2. `mini/pc/test_render.py`：7 款 × 6 场景 + demo 若干帧全部能渲染；尺寸、模式正确；单色图只有两种值；没有文字越界；holo 发给设备的帧是镜像的（提供 `device_frame(img, variant)`）。

## 不要做
- 不动 `pc/`、`dist/`、`mini/firmware-1602/`、`mini/firmware-color/`；不打开串口；不 commit、不 push；不装包、不下载。

## 做完的标准
- `D:\conda\miniconda3\python.exe mini/pc/test_render.py` 全过，贴输出尾部。
- `D:\conda\miniconda3\python.exe mini/pc/cue_mini.py export` 跑通，列出生成的文件和 GIF 大小。
- `sim --all` 能启动（用 3 秒后自动退出的参数自测即可），说明它用的是真数据还是 demo。
- 列出新增文件清单，并说明 simsun 点阵字是否成功。
