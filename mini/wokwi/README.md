# Cue Mini · Wokwi 仿真

不买硬件，在 VS Code 里跑真固件：仿真出来的 ESP32 收电脑发来的画面，显示在虚拟屏上。
电脑端程序、通信协议、固件都和真机是同一份，只有屏换成了 Wokwi 有的替身：

| 款 | 真机的屏 | 仿真里的替身 | 画面位置 |
|---|---|---|---|
| nano | 0.42" OLED 72×40 | SSD1306 128×64 | 正中 |
| mono / glass | 1.3" SH1106 / 1.51" 透明 SSD1309，128×64 | SSD1306 128×64 | 铺满 |
| plus | 2.0" ST7789 240×320 | ILI9341 240×320 | 铺满 |
| square / holo / round | 240×240 的 ST7789 / GC9A01 | ILI9341 240×320 | 上下各空 40 行 |

替身屏大小、清晰度和真机不一样，**看外观请看对比页的效果图**；这里看的是“软件怎么跑起来”。

## 跑起来（以 square 为例）

1. 编译仿真固件（第一次约 1 分钟）：

   ```powershell
   cd D:\desk\hardware\h1\mini\firmware-cue
   D:\desk\hardware\.pio-venv\Scripts\pio.exe run -e square_sim
   ```

2. VS Code 打开文件夹 `D:\desk\hardware\h1\mini\wokwi\square`，按 `F1` → **Wokwi: Start Simulator**。
   第一次要先 `F1` → **Wokwi: Request a new License**，在浏览器里登录 Wokwi 领一个免费许可证（30 天续一次）。
   仿真窗口要保持在前台，切走了仿真会暂停。
3. 屏上出现 `Waiting for PC` 后，另开一个终端：

   ```powershell
   D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\pc\cue_mini.py run --port rfc2217://localhost:4000
   ```

   中枢（AgentDeck）开着就显示真实会话，没开就放演示动画。

## 文件

- `<款>/diagram.json`：接线，和真机一样（SCL→4、SDA→5、RES→6、DC→7、CS→8、BLK→9；nano 是一体板，不用接）。
- `<款>/wokwi.toml`：固件位置，加上 `rfc2217ServerPort = 4000`，把仿真里的 USB 串口转发到本机 4000 端口。
- `make.py`：按 `mini/variants.json` 重新生成上面两个文件。
