// 每款屏的参数集中在这里。platformio.ini 里每个 env 用 -DCUE_VARIANT_xxx 选一款。
// 标【上板确认】的参数是按常见模块填的，收到实物后对着屏幕调（README.md 里有对照表）。
#pragma once

#define CUE_FW_VERSION "0.1.0"

// ---- 引脚：ESP32-S3 SuperMini，所有款一致，屏幕上的针脚按顺序一根对一根 ----
// 以你手上板子的丝印为准；改了这里，接线图 mini/hw/<id>/wiring.svg 也要跟着改。
#define PIN_SCL 4  // 屏幕标 SCL 或 SCK
#define PIN_SDA 5  // 屏幕标 SDA 或 MOSI
#define PIN_RES 6  // 屏幕标 RES 或 RST
#define PIN_DC 7   // 屏幕标 DC 或 RS
#define PIN_CS 8   // 屏幕标 CS；7 针屏没有 CS 脚就不接
#define PIN_BLK 9  // 屏幕标 BLK 或 BL（背光）

#if defined(CUE_VARIANT_NANO)
// ESP32-C3 0.42 寸 OLED 一体板：板载 SSD1306，72×40，I2C SDA=5、SCL=6，免接线。
#define CUE_VARIANT_ID "nano"
#define CUE_WIDTH 72
#define CUE_HEIGHT 40
#define CUE_IS_MONO 1

#elif defined(CUE_VARIANT_MONO)
// 1.3 寸 OLED，SH1106，128×64，I2C 4 针（GND VCC SCL SDA）。
#define CUE_VARIANT_ID "mono"
#define CUE_WIDTH 128
#define CUE_HEIGHT 64
#define CUE_IS_MONO 1

#elif defined(CUE_VARIANT_GLASS)
// 1.51 寸透明 OLED，SSD1309，128×64，SPI（带转接板）。
#define CUE_VARIANT_ID "glass"
#define CUE_WIDTH 128
#define CUE_HEIGHT 64
#define CUE_IS_MONO 1

#elif defined(CUE_VARIANT_SQUARE)
// 1.54 寸 IPS，ST7789，240×240（显存 240×320），8 针带 CS。
#define CUE_VARIANT_ID "square"
#define CUE_WIDTH 240
#define CUE_HEIGHT 240
#define CUE_IS_MONO 0
#define CUE_PANEL_ST7789 1
#define CUE_MEM_W 240
#define CUE_MEM_H 320
#define CUE_OFFSET_X 0     // 【上板确认】画面整体偏 80 行时改 CUE_OFFSET_Y
#define CUE_OFFSET_Y 0
#define CUE_HAS_CS 1
#define CUE_SPI_MODE 0
#define CUE_INVERT true    // 【上板确认】底色发白、颜色像负片时改成 false
#define CUE_RGB_ORDER false  // 【上板确认】红蓝互换时改成 true

#elif defined(CUE_VARIANT_PLUS)
// 2.0 寸 IPS，ST7789，240×320 竖屏，8 针带 CS。
#define CUE_VARIANT_ID "plus"
#define CUE_WIDTH 240
#define CUE_HEIGHT 320
#define CUE_IS_MONO 0
#define CUE_PANEL_ST7789 1
#define CUE_MEM_W 240
#define CUE_MEM_H 320
#define CUE_OFFSET_X 0
#define CUE_OFFSET_Y 0
#define CUE_HAS_CS 1
#define CUE_SPI_MODE 0
#define CUE_INVERT true    // 【上板确认】
#define CUE_RGB_ORDER false  // 【上板确认】

#elif defined(CUE_VARIANT_HOLO)
// 1.3 寸 IPS，ST7789，240×240，常见的是 7 针没有 CS 的版本：这种屏要用 SPI 模式 3。
// 画面镜像由电脑端做（棱镜会把画面左右翻过来），固件不用管。
#define CUE_VARIANT_ID "holo"
#define CUE_WIDTH 240
#define CUE_HEIGHT 240
#define CUE_IS_MONO 0
#define CUE_PANEL_ST7789 1
#define CUE_MEM_W 240
#define CUE_MEM_H 320
#define CUE_OFFSET_X 0
#define CUE_OFFSET_Y 0
#define CUE_HAS_CS 0       // 【上板确认】买到 8 针带 CS 的版本就改成 1，并把 CUE_SPI_MODE 改成 0
#define CUE_SPI_MODE 3
#define CUE_INVERT true    // 【上板确认】
#define CUE_RGB_ORDER false  // 【上板确认】

#elif defined(CUE_VARIANT_ROUND)
// 1.28 寸圆形 IPS，GC9A01，240×240。
#define CUE_VARIANT_ID "round"
#define CUE_WIDTH 240
#define CUE_HEIGHT 240
#define CUE_IS_MONO 0
#define CUE_PANEL_GC9A01 1
#define CUE_MEM_W 240
#define CUE_MEM_H 240
#define CUE_OFFSET_X 0
#define CUE_OFFSET_Y 0
#define CUE_HAS_CS 1
#define CUE_SPI_MODE 0
#define CUE_INVERT true    // 【上板确认】
#define CUE_RGB_ORDER false  // 【上板确认】

#else
#error "在 platformio.ini 里用 -DCUE_VARIANT_xxx 选一款（nano/mono/glass/square/plus/holo/round）"
#endif

// ---- Wokwi 仿真（platformio.ini 里名字带 _sim 的 env 才会定义 CUE_SIM_WOKWI）----
// Wokwi 的零件库没有 ST7789 / GC9A01 / SH1106 / SSD1309：彩屏换成同样 240 宽的 ILI9341（240×320），
// 单色屏换成 SSD1306 128×64（I2C）。画面摆在替身屏正中，其余代码（握手、协议、USB 串口）和真机完全一样。
#if defined(CUE_SIM_WOKWI)
#if CUE_IS_MONO
#define CUE_SIM_OX ((128 - CUE_WIDTH) / 2)
#define CUE_SIM_OY ((64 - CUE_HEIGHT) / 2)
#else
#undef CUE_PANEL_ST7789
#undef CUE_PANEL_GC9A01
#define CUE_PANEL_ILI9341 1
#undef CUE_MEM_W
#undef CUE_MEM_H
#define CUE_MEM_W 240
#define CUE_MEM_H 320
#undef CUE_OFFSET_X
#undef CUE_OFFSET_Y
#define CUE_OFFSET_X 0
#define CUE_OFFSET_Y 0
#undef CUE_HAS_CS
#define CUE_HAS_CS 1
#undef CUE_SPI_MODE
#define CUE_SPI_MODE 0
#undef CUE_INVERT
#define CUE_INVERT false
#undef CUE_RGB_ORDER
#define CUE_RGB_ORDER false
#define CUE_SIM_OX 0
#define CUE_SIM_OY ((320 - CUE_HEIGHT) / 2)
#endif
#else
#define CUE_SIM_OX 0
#define CUE_SIM_OY 0
#endif
