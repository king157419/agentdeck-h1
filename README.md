# Cue

- **Cue Mini**：只看 agent 状态的小屏，固件和预览在 `mini/`。
- **Cue Pro**：能看又能管的按键台（原 AgentDeck），专属固件在 `pro/`。

`pc/` 目前是两者共用的电脑端：Mini 使用 `agent_lcd.py`、`daemon.py`、`dsh_watch.py`，Pro 在此之上增加 `hub*.py` 等；以后再拆出 `core/`。产品文档仍在 `agentdeck/`。

提交信息使用 `[mini]` / `[pro]` / `[core]`（共用部分）前缀；版本标签使用 `mini-v0.x` / `pro-v0.x`。

以后需要独立的 `cue-mini` 仓库时：`git subtree split -P mini -b cue-mini`；需先把共用层拆到 `core/` 才完整。

`dist/` 和本地文件夹名 `h1` 不能挪：全局 Claude hook 写死了 `D:/desk/hardware/h1/dist/AgentDeck/AgentDeck-relay.exe`。
