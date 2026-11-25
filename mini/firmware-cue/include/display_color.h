// 彩屏（square / plus / holo / round）：LovyanGFX 驱动 ST7789 或 GC9A01，SPI 40 MHz。
// 配置写法照 LovyanGFX 官方示例 examples/HowToUse/2_user_setting。
#pragma once

#define LGFX_USE_V1
#include <LovyanGFX.hpp>

#include "panel_config.h"

class CueDisplay : public lgfx::LGFX_Device {
#if defined(CUE_PANEL_ILI9341)
  lgfx::Panel_ILI9341 panel_;  // 只在 Wokwi 仿真里用（见 panel_config.h 末尾）
#elif defined(CUE_PANEL_GC9A01)
  lgfx::Panel_GC9A01 panel_;
#else
  lgfx::Panel_ST7789 panel_;
#endif
  lgfx::Bus_SPI bus_;
  lgfx::Light_PWM light_;

 public:
  CueDisplay() {
    {
      auto cfg = bus_.config();
      cfg.spi_host = SPI2_HOST;
      cfg.spi_mode = CUE_SPI_MODE;
      cfg.freq_write = 40000000;  // 【上板确认】杜邦线太长出现花屏就降到 20000000
      cfg.freq_read = 16000000;
      cfg.spi_3wire = false;
      cfg.use_lock = true;
      cfg.dma_channel = SPI_DMA_CH_AUTO;
      cfg.pin_sclk = PIN_SCL;
      cfg.pin_mosi = PIN_SDA;
      cfg.pin_miso = -1;
      cfg.pin_dc = PIN_DC;
      bus_.config(cfg);
      panel_.setBus(&bus_);
    }
    {
      auto cfg = panel_.config();
      cfg.pin_cs = CUE_HAS_CS ? PIN_CS : -1;
      cfg.pin_rst = PIN_RES;
      cfg.pin_busy = -1;
      cfg.memory_width = CUE_MEM_W;
      cfg.memory_height = CUE_MEM_H;
      cfg.panel_width = CUE_SIM_OY ? CUE_MEM_W : CUE_WIDTH;
      cfg.panel_height = CUE_SIM_OY ? CUE_MEM_H : CUE_HEIGHT;
      cfg.offset_x = CUE_OFFSET_X;
      cfg.offset_y = CUE_OFFSET_Y;
      cfg.offset_rotation = 0;
      cfg.dummy_read_pixel = 8;
      cfg.dummy_read_bits = 1;
      cfg.readable = false;
      cfg.invert = CUE_INVERT;
      cfg.rgb_order = CUE_RGB_ORDER;
      cfg.dlen_16bit = false;
      cfg.bus_shared = false;
      panel_.config(cfg);
    }
    {
      auto cfg = light_.config();
      cfg.pin_bl = PIN_BLK;
      cfg.invert = false;
      cfg.freq = 44100;
      cfg.pwm_channel = 7;
      light_.config(cfg);
      panel_.setLight(&light_);
    }
    setPanel(&panel_);
  }
};

static CueDisplay lcd;

inline void display_begin() {
  lcd.init();
  lcd.setRotation(0);
  lcd.setBrightness(200);
  lcd.fillScreen(TFT_BLACK);
}

inline void display_splash() {
  lcd.fillScreen(TFT_BLACK);
  lcd.setTextDatum(middle_center);
  lcd.setTextColor(TFT_WHITE, TFT_BLACK);
  lcd.setTextSize(2);
  lcd.drawString("Cue Mini", CUE_SIM_OX + CUE_WIDTH / 2, CUE_SIM_OY + CUE_HEIGHT / 2 - 12);
  lcd.setTextSize(1);
  lcd.drawString(CUE_VARIANT_ID, CUE_SIM_OX + CUE_WIDTH / 2, CUE_SIM_OY + CUE_HEIGHT / 2 + 14);
}

inline void display_waiting() {
  lcd.fillScreen(TFT_BLACK);
  lcd.setTextDatum(middle_center);
  lcd.setTextColor(lcd.color565(110, 118, 130), TFT_BLACK);
  lcd.setTextSize(1);
  lcd.drawString("Waiting for PC", CUE_SIM_OX + CUE_WIDTH / 2, CUE_SIM_OY + CUE_HEIGHT / 2);
}

// 像素是 RGB565 原生值（小端 u16），用 rgb565_t 告诉 LovyanGFX 格式，由它负责发给屏幕时的字节序。
inline void display_push_rect(uint16_t x, uint16_t y, uint16_t w, uint16_t h, const uint16_t* pixels) {
  lcd.pushImage(x + CUE_SIM_OX, y + CUE_SIM_OY, w, h, reinterpret_cast<const lgfx::rgb565_t*>(pixels));
}

inline void display_push_mono(const uint8_t*) {}

inline void display_brightness(uint8_t level) { lcd.setBrightness(level); }
