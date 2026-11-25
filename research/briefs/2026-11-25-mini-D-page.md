# 简报 D：Cue Mini 样机对比页

## 背景
简报 A–C 已生成：`mini/variants.json`（7 款数据、价格、时间、接线）、`mini/sim/frames/<id>/<scenario>.png` 和 `demo.gif`、`mini/hw/<id>/`（`assembly.glb`、`wiring.svg`、`views.svg`、`print.json`、`BUILD.md`）。
本简报做一个网页，让用户比较 7 款屏、决定买哪块。这个页面会发布成 claude.ai 上的 Artifact，所以必须遵守下面的页面规则。

## 页面规则（硬性）
- 文件 `mini/sim/page.html`：**不要写** `<!doctype>`、`<html>`、`<head>`、`<body>` 标签，直接从 `<title>` 和 `<style>` 开始写（发布时会自动套上外壳）。`<title>Cue Mini 样机</title>`，旁边放 `<meta name="claude:viewport-fit-sides" content="cover">`。
- 资源一律用相对路径，发布时目录结构是：`page.html` 旁边有 `variants.json`、`frames/<id>/*.png|gif`、`hw/<id>/assembly.glb|wiring.svg|views.svg|print.json`。数据用 `fetch('variants.json')` 读。
- 外部脚本只能来自 `cdn.jsdelivr.net/npm/`（或 cdnjs），版本写死。3D 用 three.js：importmap 指向 `https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js` 和 `https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/`（GLTFLoader、OrbitControls）。字体只能从 Google Fonts 加载（中文用 Noto Sans SC，数字可用 JetBrains Mono），都要有系统字体兜底。
- 不能有下载链接（查看器会拦截）：要拿文件的地方显示仓库里的路径文字，旁边放“复制”按钮（`navigator.clipboard.writeText`，失败就选中文字）。不要用 alert/confirm/prompt、不要 window.print。
- 颜色全部写成 `:root` 变量；深色模式用 `@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {...} }` 再加一份 `:root[data-theme="dark"] {...}`，`body` 要有明确背景色。状态色（运行/等你/完成/出错）和强调色分开。
- 手机宽度（约 400px）也要能用：不横向滚动，左右留白写 `padding-left: max(16px, env(safe-area-inset-left, 0px))`（右边同理），宽表格放在自己的 `overflow-x: auto` 容器里。
- 屏幕画面一律 `image-rendering: pixelated`；`localStorage` 读写都包 try/catch，读不到也要正常显示。尊重 `prefers-reduced-motion`。
- 设计：不要套模板，不要满屏圆角卡片阴影，不要 emoji 当标题图标，不要紫蓝渐变。主题是“桌面硬件选型台”：主角是 7 块屏本身。

## 页面内容（按顺序）
1. **开头：7 块屏并排**，按真实物理大小的相对比例摆（同一个 mm→px 比例），都在播 `demo.gif`。每块下面写名称、分辨率、PPI、尺寸、单色/彩色/透明、物料合计价格区间。两个开关：“实物大小”（用校准值；页面里提供校准：画一张 85.6mm 宽的银行卡，用户拖滑块对齐，存 localStorage）和“放大看像素”（整数倍放大）。
2. **场景切换**：6 个场景的标签（空闲 / 都在干活 / 等你批准 / 完成和出错 / 7 个会话 / 长标题），切换后 7 块屏同时换成该场景的 PNG。
3. **单款详情**（点哪块屏就展开哪款）：
   - 3D 外壳预览（GLB；把当前场景的画面贴到名为 `screen` 的零件上；glass 款玻璃半透明、画面发光叠加；holo 款棱镜半透明、画面浮在立方体中间；可拖动旋转；加载失败时显示 `views.svg`）。
   - 接线图 `wiring.svg` + 接线表。
   - 物料表（名称、关键词、价格、来源；估价标“估”）和合计；时间成本（快递、打印、焊接、组装、刷固件）；难度和主要风险。
   - 打印零件清单（来自 `print.json`：朝向、克数、时长）；`BUILD.md` 的路径（可复制）。
4. **对比总表**：7 行：屏、分辨率、PPI、尺寸、颜色/透明、物料价、打印时长、焊接时长、难度、适合谁（一句话）。
5. **软件怎么跑起来**：一张流程图（内联 SVG）：Claude Code / Codex 的 hook → 中枢 `/state` → `cue_mini.py` 渲染 → USB 帧协议 → ESP32 推屏 → 屏幕；同一份渲染也驱动仿真窗口。下面列命令（可复制）：`python mini/pc/cue_mini.py sim --all`、`... run --port COM5`、`... export`、固件编译刷写命令。
6. **已验证 / 未验证**：已验证＝渲染测试、协议本机逐像素比对、外壳模型能生成；未验证＝真屏参数（颜色反转、偏移）、固件编译（等装工具链）、实物尺寸、打印实测时长、价格以下单时为准。数据日期：2026-11。

## 本地预览
写 `mini/sim/serve.py`：把 `page.html` 套上 `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>…</body></html>` 外壳，并按上面的相对路径结构（映射到 `mini/variants.json`、`mini/sim/frames/`、`mini/hw/`）在 `http://127.0.0.1:8765/` 提供服务。只用标准库。

## 不要做
- 不装包、不下载；不改 `pc/`、`dist/`；不 commit。

## 做完的标准
- `serve.py` 能起，页面在本地打开无脚本报错（用一个简单的 Python 检查：请求页面和所有引用到的相对路径都返回 200，列出结果）。
- 列出页面引用的所有相对路径，方便发布时逐个映射。
