// Cue Mini 固件：只做三件事——回应握手、收 USB 帧包、把像素推到屏上。
// 画面全部由电脑端 mini/pc/cue_render.py 画好，所以改界面不用重新刷固件。
#include <Arduino.h>

#include "cue_proto.h"
#include "panel_config.h"

#if CUE_IS_MONO
#include "display_mono.h"
#else
#include "display_color.h"
#endif

static const uint32_t WAITING_AFTER_MS = 15000;  // 这么久没收到包就显示 "Waiting for PC"

static uint8_t g_payload[cue::MAX_PAYLOAD];
#if !CUE_IS_MONO
static uint16_t g_pixels[cue::MAX_RECT_PIXELS];
#endif
static cue::Decoder g_decoder(g_payload, sizeof(g_payload));
static uint32_t g_lastPacketMs = 0;
static bool g_waitingShown = false;

static void sendHello() {
  Serial.printf("{\"cue\":\"mini\",\"fw\":\"%s\",\"variant\":\"%s\",\"w\":%d,\"h\":%d,\"fmt\":\"%s\"}\n",
                CUE_FW_VERSION, CUE_VARIANT_ID, CUE_WIDTH, CUE_HEIGHT, CUE_IS_MONO ? "mono1" : "rgb565");
}

// 和 test/native/test_proto.cpp 的 apply() 同样的分支；返回 true 时回 ACK。
static bool handlePacket() {
  const uint8_t* p = g_decoder.payload();
  const uint32_t n = g_decoder.length();
  switch (g_decoder.type()) {
#if CUE_IS_MONO
    case cue::T_MONO:
      if (n != static_cast<uint32_t>(CUE_WIDTH) * CUE_HEIGHT / 8) return false;
      display_push_mono(p);
      return true;
#else
    case cue::T_RECT: {
      cue::Rect r;
      if (!cue::parse_rect(p, n, CUE_WIDTH, CUE_HEIGHT, &r)) return false;
      if (!cue::rle_decode(p + cue::RECT_HEADER, n - cue::RECT_HEADER, g_pixels,
                           static_cast<uint32_t>(r.w) * r.h))
        return false;
      display_push_rect(r.x, r.y, r.w, r.h, g_pixels);
      return true;
    }
#endif
    case cue::T_BRIGHT:
      if (n != 1) return false;
      display_brightness(p[0]);
      return true;
    case cue::T_PING:
      return n == 0;
  }
  return false;
}

void setup() {
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  display_begin();
  display_splash();
  delay(800);
  display_waiting();
  g_waitingShown = true;
}

void loop() {
  while (Serial.available() > 0) {
    const int c = Serial.read();
    if (c < 0) break;
    const cue::Event ev = g_decoder.feed(static_cast<uint8_t>(c));
    if (ev == cue::EV_HELLO) {
      sendHello();
    } else if (ev == cue::EV_PACKET) {
      const bool ok = handlePacket();
      Serial.write(ok ? cue::ACK : cue::NAK);
      if (ok) {
        g_lastPacketMs = millis();
        g_waitingShown = false;
      }
    } else if (ev == cue::EV_BAD) {
      Serial.write(cue::NAK);
    }
  }
  if (!g_waitingShown && millis() - g_lastPacketMs > WAITING_AFTER_MS) {
    display_waiting();
    g_waitingShown = true;
  }
}
