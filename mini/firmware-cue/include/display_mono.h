// 单色屏（nano / mono / glass）：U8g2 全缓冲模式。电脑发来整帧 1bpp，这里逐点画进缓冲再整屏发送。
#pragma once

#include <U8g2lib.h>
#include <Wire.h>

#include "cue_proto.h"
#include "panel_config.h"

#if defined(CUE_SIM_WOKWI)
// Wokwi 仿真：替身屏 SSD1306 128×64（I2C），nano 一体板用板载屏的引脚 SCL=6、SDA=5。
#if defined(CUE_VARIANT_NANO)
static U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE, /*clock=*/6, /*data=*/5);
#else
static U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE, /*clock=*/PIN_SCL, /*data=*/PIN_SDA);
#endif
#elif defined(CUE_VARIANT_NANO)
// 一体板：板载屏 SCL=GPIO6、SDA=GPIO5；72X40_ER 构造器已经处理了 28 列的显存偏移。
static U8G2_SSD1306_72X40_ER_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE, /*clock=*/6, /*data=*/5);
#elif defined(CUE_VARIANT_MONO)
static U8G2_SH1106_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE, /*clock=*/PIN_SCL, /*data=*/PIN_SDA);
#elif defined(CUE_VARIANT_GLASS)
// 软件 SPI：引脚随意，128×64 一帧 1 KB，软件 SPI 也只要几毫秒。
static U8G2_SSD1309_128X64_NONAME0_F_4W_SW_SPI u8g2(U8G2_R0, /*clock=*/PIN_SCL, /*data=*/PIN_SDA,
                                                    /*cs=*/PIN_CS, /*dc=*/PIN_DC, /*reset=*/PIN_RES);
#endif

inline void display_center(const char* text, int baseline) {
  const int width = u8g2.getStrWidth(text);
  u8g2.drawStr(CUE_SIM_OX + (CUE_WIDTH - width) / 2, CUE_SIM_OY + baseline, text);
}

inline void display_begin() {
  u8g2.begin();
  u8g2.setContrast(200);
  u8g2.clearBuffer();
  u8g2.sendBuffer();
}

inline void display_splash() {
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_6x10_tf);
  display_center("Cue Mini", CUE_HEIGHT / 2 - 2);
  display_center(CUE_VARIANT_ID, CUE_HEIGHT / 2 + 10);
  u8g2.sendBuffer();
}

inline void display_waiting() {
  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_5x7_tf);
  display_center("Waiting for PC", CUE_HEIGHT / 2 + 3);
  u8g2.sendBuffer();
}

inline void display_push_rect(uint16_t, uint16_t, uint16_t, uint16_t, const uint16_t*) {}

inline void display_push_mono(const uint8_t* bits) {
  u8g2.clearBuffer();
  u8g2.setDrawColor(1);
  for (uint16_t y = 0; y < CUE_HEIGHT; ++y) {
    for (uint16_t x = 0; x < CUE_WIDTH; ++x) {
      if (cue::mono_pixel(bits, static_cast<uint32_t>(y) * CUE_WIDTH + x)) u8g2.drawPixel(x + CUE_SIM_OX, y + CUE_SIM_OY);
    }
  }
  u8g2.sendBuffer();
}

inline void display_brightness(uint8_t level) { u8g2.setContrast(level); }
