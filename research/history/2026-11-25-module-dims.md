# 模块实测尺寸（来自尺寸图/规格书），2026-11-25

坐标约定：dx、dy 是玻璃/有效区中心相对 PCB 外形中心的偏移，+y 指向远离排针的那条边（图纸上排针在顶边，所以有效区比玻璃更靠近排针时 dy 为负）。单位 mm。
可信度：图纸 = 读自带尺寸的图；文字 = 文字规格；推算 = 估算。机器可读版见同名 .json。

## 1. 带图纸的四块 IPS 屏（lcdwiki / 中景园）

| 项 | 1.54" 8脚 | 2.0" 8脚 | 1.3" 7脚 | 1.28" 圆 |
|---|---|---|---|---|
| PCB | 32.00x43.72 | 36.48x61.12 | 27.78x39.22 | Φ38.03 圆 + 尾巴 23 宽，总长 45.80 |
| 玻璃 | 31.52x35.10 | 36.00x51.80 | 约 26.1(推算)x29.22 | Φ35.60，加绑定区共 38.10 |
| 有效区 | 27.72x27.72 | 30.60x40.80 | 23.40x23.40 | Φ32.40 |
| 玻璃偏移 | (0, 0) | (0, 0) | (0, 0) | 与 PCB 圆同心 |
| 有效区偏移 | (0, -1.55) | (0, -2.70) | (0, -1.58) | 与 PCB 圆同心 |
| 安装孔 | 4 个，孔径 2.0，距边 2.5，间距 27.0x38.72 | 4 个，孔径 2.0，距边 2.5，间距 31.48x56.12 | 4 个，孔径 2.0，距边 2.5，间距 22.78x34.22 | 2 个，孔径 2.0，间距 19.40，距底边 5.82 |
| 排针 | 顶边 8 脚，2.54 间距，第一脚距左 7.1，距顶 1.5 | 顶边 8 脚，第一脚距左 9.35，距顶 1.5 | 顶边 7 脚，距左右各 6.27 | 尾部 7-8 脚，跨度 17.78，距底 1.47 |
| 厚度 | 图上无 | 图上无 | 图上无 | LCD 1.5 + 胶 0.3 + PCB 1.6 + 元件最高 1.1，叠层约 4.5 |
| 可信度 | 图纸 | 图纸 | 图纸（玻璃宽度推算） | 图纸 |

圆屏的圆心离 PCB 上缘 19.015，相对 PCB 包围盒中心偏 +3.885（远离排针）。方屏厚度没有图纸，暂按约 3.5 推算。

来源：
- 1.54"：http://www.lcdwiki.com/1.54inch_IPS_Module ，图 https://www.lcdwiki.com/images/b/b5/MSP1541-size.png
- 2.0"：http://www.lcdwiki.com/2.0inch_IPS_Module ，图 https://www.lcdwiki.com/images/c/c1/MSP2008_Size.png
- 1.3"：http://www.lcdwiki.com/1.3inch_IPS_Module ，图 https://www.lcdwiki.com/images/c/cb/1.3inch_IPS_Size.jpg
- 1.28"：https://www.lcdwiki.com/1.28inch_IPS_Module ，PDF https://www.lcdwiki.com/res/MSP1281/MSP1281_Size.pdf

## 2. 1.3" OLED SH1106（图纸来自 Pololu 3760，同样的蓝/白小板）

| 项 | 数值 | 可信度 |
|---|---|---|
| PCB | 35.40x33.50 | 图纸 |
| 玻璃 | 高 23.00，宽 34.5（图纸没标，常见值） | 高：图纸；宽：推算 |
| 有效区 | 29.42x14.70 | 图纸 |
| 玻璃偏移 | (0, 0)，上下各留 5.25 | 图纸 |
| 有效区偏移 | (0, -3.2)，玻璃上缘到有效区上缘 0.95，有效区下缘到玻璃下缘 7.35 | 图纸 |
| 安装孔 | 4 个，孔径 3.05，距边 2.5，间距 30.4x28.5 | 图纸 |
| 排针 | 顶边，距左 10.08，距顶 2.0，间距 2.54，孔径 1.02 | 图纸（SPI 7 脚版） |
| 底边缺口 | 14 宽（FPC） | 图纸 |
| 厚度 | 玻璃高出 PCB 约 1.5，图上另标 1.20 两处，含义不清 | 图纸，含义不明 |

这是 SPI 版图纸，4 脚 I2C 版大多用同一块 PCB，但也有无孔的小板，要看卖家。Waveshare 的 1.3" 是 40.5x37.5，另一种。
来源：https://www.pololu.com/product/3760 ，https://www.pololu.com/file/0J1814/graphical-oled-display-128x64-1.3-white-spi-dimensions.pdf

## 3. 1.51" 透明 OLED SSD1309

| 项 | 数值 | 可信度 |
|---|---|---|
| 玻璃 | 42.04x27.22（Waveshare）；DFRobot 写 41.92x27.08 | 文字 |
| 厚度 | 约 1.25 | 文字（搜索摘要，buydisplay） |
| 有效区 | 35.05x15.32（透明 128x56）；FPC 一侧另有约 2.19 的不透明点阵条（整块点阵 35.05x17.51） | 文字 |
| 有效区位置 | 离 FPC 侧玻璃边：不透明条约 7.6，透明区约 9.8；左右居中 | 推算（按同外形的 Winstar WEA012864A 图纸） |
| 转接板 | Waveshare 41x22.5（PH2.0 7 脚）；DFRobot Fermion 18x28（SPI+GDI，FPC 0.5mm 18 脚） | 文字 |
| FPC 长宽 | 没找到 | - |

Waveshare 只给 3D zip，DFRobot 给 CAD zip，都没下载（规定只下图片/PDF）。
来源：https://www.waveshare.com/wiki/1.51inch_Transparent_OLED ，https://wiki.dfrobot.com/dfr0934/ ，https://cdn.soselectronic.com/productdata/44/f6/37629eba/wea012864awpp3n00000.pdf

## 4. ESP32-S3 SuperMini

| 项 | 数值 | 可信度 |
|---|---|---|
| PCB | 22.52x18（常见卖家规格）；espboards/CNX 写 23.5x18 | 文字，两种版本 |
| 示意图按比例 | PCB 约 23.5，USB-C 壳再突出约 1.6 | 推算 |
| 厚度/总高 | PCB 约 1.0，含 USB-C 约 4.2 | 推算 |
| 排针 | 两排各 9 孔，2.54 间距，排距约 15.24，首脚距 USB 端约 1.6，距长边约 1.4；背面另有 20 个半孔焊盘 | 文字（数量）+ 推算（位置） |
| 按键 | BOOT、RESET 在正面靠 USB 端，左右各一 | 推算 |
| USB | USB-C 在短边，原生 USB | 文字 |

没有找到官方或卖家带尺寸的图。来源：https://espboards.dev/esp32/esp32-s3-super-mini/ ，https://cdn.espboards.net/boards/esp32-s3-super-mini/diagram-3200.png

## 5. ESP32-C3 0.42" OLED 一体板（两种板，别混）

| 项 | A：Micro-USB + CP2102（最常见） | B：01Space USB-C |
|---|---|---|
| 板子 | 25x20.5，16 针 | 23.5x18，重 2.6 g，带 Qwiic |
| USB | Micro-USB，经 CP2102 | USB-C，原生 USB-Serial-JTAG |
| OLED 玻璃 | 12.0x11.0x1.227（裸屏规格书，图纸） | 同 |
| 有效区 | 9.196x5.18；离玻璃上缘约 4.0，下缘 3 是 FPC 区 | 同 |
| PCB 厚度、总厚、OLED 在 PCB 上的位置 | 没找到（4.5 无依据也无反证） | 没找到 |

你们现在写的 20.4x24.8 最接近 A 款，但页面写的是 25x20.5。来源：https://www.espboards.dev/esp32/esp32-c3-oled-042/ ，https://www.cnx-software.com/2022/05/17/esp32-c3-0-42lcd-is-a-tiny-wifi-ble-iot-board-with-0-42-inch-display-qwiic-connector/ ，https://datasheet.sic-components.com/HP7240.pdf

## 6. 25.4 mm 分光棱镜
- 边长公差：Newport/MKS ±0.254，Edmund（25 mm）±0.10，都是文字规格；淘宝小店没找到，建议按 ±0.25 留余量。
- 膜在两块直角棱镜的斜边面，也就是立方体内部的对角面（与四个侧面成 45 度，过相对的两条棱）；反射/透射 50/50 ±5%。大厂棱镜常在一块上做记号，淘宝件有没有未验证。
- 来源：https://www.edmundoptics.com/p/25mm-50r50t-standard-cube-beamsplitter/2384/ ，https://www.newport.com/p/10BC16NP.4

## Part B：屏幕和 ESP32 一体板

价格按 1 美元≈7.1 元折算，来自官网或文章，不是淘宝实价；没有任何一款验证到 ≤60 元。

| 板子 | 屏幕 | 芯片 | 外形 | 价格(元) | USB | 来源 |
|---|---|---|---|---|---|---|
| JC ESP32-2424S012 | 1.28" 圆 240x240 GC9A01 | ESP32-C3-MINI-1U | 38.5x37 | 约 105-150（Banggood $14.9-20.8） | USB-C，疑似原生（置信中） | https://www.cnx-software.com/2024/08/06/arduino-and-lvgl-compatible-esp32-c3-board-features-a-1-28-inch-round-touchscreen-display-fully-housed-in-a-case/ |
| Waveshare ESP32-C6-LCD-1.47 | 1.47" 172x320 ST7789 | ESP32-C6 | 36.37x20.32 | 约 85-92（$11.99-12.99） | USB-C，full-speed 原生（置信中） | https://www.waveshare.com/esp32-c6-lcd-1.47.htm |
| Waveshare ESP32-S3-LCD-1.69 | 1.69" 240x280 ST7789V2 | ESP32-S3R8 | 官网有图，没取到数值 | 约 113（$15.99） | USB-C，原生未写明 | https://www.waveshare.com/esp32-s3-lcd-1.69.htm |
| LilyGO T-Display-S3 | 1.9" 170x320 ST7789V | ESP32-S3 | 62x26x10 | 约 105-165 | USB-C 原生 | https://lilygo.cc/products/t-display-s3 |
| M5Stack AtomS3 | 0.85" 128x128 GC9107 | ESP32-S3 | 24x24x13 | 第三方 $57.99，官方价未取得 | USB-C 原生 | https://docs.m5stack.com/en/core/AtomS3 |
| GeekMagic SmallTV Pro | 1.54" 240x240 | ESP32-WROOM-32 | 35x39x45（Ultra 配图，Pro 未验证） | 约 25-30 欧，淘宝价未验证 | USB-C 经 USB-串口 | https://community.home-assistant.io/t/installing-esphome-on-geekmagic-smart-weather-clock-smalltv-pro/618029 |

没取到：LilyGO T-QT Pro 的尺寸和价格（官网 429）。

## 不确定 / 卖家之间差异大
- S3 SuperMini 长度 22.52 还是 23.5，USB-C 是否算在内；没有图纸。
- C3 0.42 板有 A/B 两种（Micro-USB 25x20.5 与 USB-C 23.5x18），OLED 在 PCB 上的位置、板厚、总厚全部没有数据，只能卡尺量。
- 1.3" OLED：玻璃宽度 34.5 是推断；I2C 4 脚版可能无孔或是小板；厚度标注含义不清。
- 透明 OLED：有效区位置是由同外形的 Winstar 非透明屏推算的；FPC 长宽没找到；转接板有 41x22.5 和 18x28 两种。
- 方形 IPS 屏的厚度三块都没有图纸数据，3.5 是估算。圆屏 Waveshare（40.4x37.5）和 lcdwiki（38.03x45.80）是两种形状，买哪家要先确认。
- 棱镜：淘宝件公差与是否有记号。
- Part B：所有价格不是淘宝价；"原生 USB"多半按芯片能力判断，没有逐块查原理图。
