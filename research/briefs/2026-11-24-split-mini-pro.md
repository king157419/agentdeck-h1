# 简报：仓库按两条产品线整理（第一步）

## 背景（一句话）
产品拆成两条线：**Cue Mini**（只看 agent 状态的小屏）和 **Cue Pro**（能看又能管的按键台，原 AgentDeck）。
仓库保持一个，按文件夹分。本步只搬 Mini / Pro 各自专属的固件文件夹，`pc/` 先不动。

## 要做的事
1. 用 `git mv` 搬文件夹（被 .gitignore 忽略的本地文件，比如 `wokwi/.pio/`，也要一起挪到新位置，别留在旧目录）：
   - `lcd1602/`        → `mini/firmware-1602/`
   - `wokwi/`          → `mini/firmware-color/`
   - `sim/`            → `mini/sim-web/`
   - `esp32/`          → `mini/experiments/esp32/`
   - `firmware/strip349/` → `pro/firmware-strip349/`（搬完删掉空的 `firmware/`）
2. 修好所有引用旧路径的地方：`pc/` 里的 `sim.py`、`dance_preview.py`、`preview.py`、`upload.py`、`test_pc.py`、`test_ui.py`；
   `CLAUDE.md`、`AGENTS.md`、`docs/TASK-v0.1.md`、`agentdeck/00-目录.md`、`agentdeck/07-技术方案.md`、
   被搬文件夹自己的 README 里的相对路径。`.gitignore` 里的 `.pio/` 规则照常生效即可。
   **不要改**：`_rollback/`、`research/`、`backup/`、`agentdeck/devlog/devlog.md`（历史记录保持原样）。
3. 根目录新建 `README.md`（中文，短）：
   - 两条产品线各一句话 + 各自文件夹；`pc/` 目前是两者共用的电脑端（Mini 用 `agent_lcd.py`/`daemon.py`/`dsh_watch.py`，Pro 在此之上加 `hub*.py` 等），以后再拆出 `core/`。
   - 提交信息前缀约定：`[mini]` / `[pro]` / `[core]`（共用部分）；版本标签约定：`mini-v0.x` / `pro-v0.x`。
   - 以后需要单独的 `cue-mini` 仓库时：`git subtree split -P mini -b cue-mini`（先把共用层拆到 `core/` 才完整）。
   - 注明：`dist/` 和本地文件夹名 `h1` 不能挪，全局 Claude hook 写死了 `D:/desk/hardware/h1/dist/AgentDeck/AgentDeck-relay.exe`。
4. 新建 `mini/README.md`、`pro/README.md`，各几行：产品是什么、子文件夹分别是什么。

## 不要做
- 不动 `pc/` 里的文件位置，不动 `dist/`、`build/`、`*.bat`、`agentdeck.spec`、`agentdeck/` 文件夹位置。
- 不改任何程序里 "AgentDeck" 字样（改名是下一步）。
- 不打开串口、不上板、不 push、不 commit。

## 做完的标准
- `git status` 里旧文件夹显示为 rename，没有残留的空旧目录（`wokwi/.pio` 也已挪走）。
- `git grep -n -E "(^|[^/])(lcd1602|wokwi)/|firmware/strip349|\bsim/index|\besp32/"` 排除 `_rollback`、`research`、`backup`、`agentdeck/research`、`agentdeck/devlog` 后没有指向旧路径的结果。
- 这三条全部通过，贴出输出尾部：
  `D:\conda\miniconda3\python.exe pc/test_ui.py`、`pc/test_daemon.py`、`pc/test_pc.py`；
  另外 `D:\conda\miniconda3\python.exe pc/sim.py` 能生成预览图（图片输出到新路径）。
- 最后列出改动文件清单。
