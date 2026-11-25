# Cue Mini 固件（7 款屏共用）

画面由电脑画好，经 USB 发过来；固件只回应握手、收包、推屏。改界面不用重刷固件。
协议见 [PROTOCOL.md](PROTOCOL.md)。

| env | 屏 | 主控 | 显示库 |
|---|---|---|---|
| `nano` | 0.42" OLED 72×40（板载） | ESP32-C3 0.42 OLED 一体板 | U8g2 |
| `mono` | 1.3" OLED SH1106 128×64，I2C | ESP32-S3 SuperMini | U8g2 |
| `glass` | 1.51" 透明 OLED SSD1309 128×64，SPI | ESP32-S3 SuperMini | U8g2 |
| `square` | 1.54" IPS ST7789 240×240 | ESP32-S3 SuperMini | LovyanGFX |
| `plus` | 2.0" IPS ST7789 240×320 | ESP32-S3 SuperMini | LovyanGFX |
| `holo` | 1.3" IPS ST7789 240×240 + 分光棱镜 | ESP32-S3 SuperMini | LovyanGFX |
| `round` | 1.28" 圆形 IPS GC9A01 240×240 | ESP32-S3 SuperMini | LovyanGFX |

## 编译和刷写

本机已经有 PlatformIO（`D:\desk\hardware\.pio-venv`，工具链在 `D:\desk\hardware\.platformio`，和 firmware-color 共用）。
2026-11-25 起 7 款都能编译通过（espressif32 8.0.0 + LovyanGFX 1.2.36 / U8g2 2.35）。

```powershell
cd D:\desk\hardware\h1\mini\firmware-cue
D:\desk\hardware\.pio-venv\Scripts\pio.exe run -e plus
D:\desk\hardware\.pio-venv\Scripts\pio.exe run -e plus -t upload --upload-port COM5
```

`plus` 换成你买的那款。刷不进去时：按住板子上的 BOOT 键，再插 USB，松开后重刷。

## 不买硬件先仿真（Wokwi）

每款还有一个 `<款>_sim` 环境，给 Wokwi 用：Wokwi 没有我们这几种屏，彩屏用同样 240 宽的 ILI9341 代替，
单色屏用 SSD1306 128×64 代替，画面摆在替身屏正中；握手、协议、USB 串口和真机一模一样。
工程和步骤见 [../wokwi/README.md](../wokwi/README.md)。

## 跑起来

```powershell
D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\pc\cue_mini.py run --port COM5
```

电脑握手后自动认出是哪款屏。中枢（AgentDeck）开着就显示真实会话，没开就放演示动画。

## 上板对照（标【上板确认】的参数都在 `include/panel_config.h`）

| 现象 | 改什么 |
|---|---|
| 背光亮但全黑 / 全白 | 先查 RES、DC、CS 接线；7 针没 CS 的屏要 `CUE_HAS_CS 0` + `CUE_SPI_MODE 3` |
| 颜色像负片（底色发白） | `CUE_INVERT` 改成 `false` |
| 红蓝互换 | `CUE_RGB_ORDER` 改成 `true` |
| 方屏画面整体偏了 80 行 | `CUE_OFFSET_Y` 改成 `80` |
| 花屏、偶尔错位 | 杜邦线太长：`display_color.h` 里 `freq_write` 降到 `20000000` |
| 单色屏不亮 | mono 的 I2C 地址一般是 0x3C，U8g2 默认就是；检查 SCL/SDA 是否接反 |
| holo 画面左右反了 | 电脑端已经做了镜像；如果棱镜放法不同，改 `mini/variants.json` 里 holo 的 `mirror` |

## 本机验证（不用硬件）

```powershell
D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\firmware-cue\test\run_native.py
```

用本机 g++ 编译 `include/cue_proto.h`，把 7 款屏 16 秒演示的每一帧编码、解码，逐像素比对。
