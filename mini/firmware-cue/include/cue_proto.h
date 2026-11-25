// Cue Mini 帧协议的设备端解码器。纯 C++11，不依赖 Arduino：
// 固件和本机测试（test/native）共用这一份，所以本机逐像素比对通过，固件的解码就是对的。
// 协议全文见 PROTOCOL.md；电脑端编码在 mini/pc/cue_proto.py。
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace cue {

static const uint8_t MAGIC0 = 0xC5;
static const uint8_t MAGIC1 = 0x0E;
static const uint8_t T_RECT = 0x01;    // RGB565 矩形（RLE 压缩）
static const uint8_t T_MONO = 0x02;    // 单色整帧，1bpp
static const uint8_t T_BRIGHT = 0x03;  // 亮度 0–255
static const uint8_t T_PING = 0x04;    // 心跳
static const uint8_t ACK = 0x06;
static const uint8_t NAK = 0x15;
static const uint32_t MAX_RECT_PIXELS = 8192;
static const uint32_t RECT_HEADER = 8;
// RLE 最坏情况：全是原样像素，每 128 个像素多 1 个控制字节。
static const uint32_t MAX_PAYLOAD = RECT_HEADER + MAX_RECT_PIXELS * 2 + (MAX_RECT_PIXELS + 127) / 128;

// 标准 zlib CRC32（反射多项式 0xEDB88320），16 项半字节表。可以分段累加。
inline uint32_t crc32_update(uint32_t crc, const uint8_t* data, size_t n) {
  static const uint32_t table[16] = {
      0x00000000u, 0x1DB71064u, 0x3B6E20C8u, 0x26D930ACu, 0x76DC4190u, 0x6B6B51F4u,
      0x4DB26158u, 0x5005713Cu, 0xEDB88320u, 0xF00F9344u, 0xD6D6A3E8u, 0xCB61B38Cu,
      0x9B64C2B0u, 0x86D3D2D4u, 0xA00AE278u, 0xBDBDF21Cu};
  crc = ~crc;
  for (size_t i = 0; i < n; ++i) {
    crc ^= data[i];
    crc = (crc >> 4) ^ table[crc & 0x0F];
    crc = (crc >> 4) ^ table[crc & 0x0F];
  }
  return ~crc;
}

enum Event { EV_NONE = 0, EV_HELLO, EV_PACKET, EV_BAD };

// 逐字节喂入的包解析器。收完一个 CRC 正确的包返回 EV_PACKET，
// 坏包（长度超限或 CRC 不对）返回 EV_BAD；空闲时收到 "CUE?\n" 返回 EV_HELLO。
class Decoder {
 public:
  Decoder(uint8_t* buffer, uint32_t capacity) : buf_(buffer), cap_(capacity) {
    state_ = S_MAGIC0;
    helloFill_ = 0;
    type_ = 0;
    len_ = got_ = crc_ = rxCrc_ = 0;
    count_ = 0;
  }

  Event feed(uint8_t b) {
    switch (state_) {
      case S_MAGIC0:
        if (matchHello(b)) return EV_HELLO;
        if (b == MAGIC0) state_ = S_MAGIC1;
        return EV_NONE;
      case S_MAGIC1:
        if (b == MAGIC1) {
          state_ = S_TYPE;
        } else {
          state_ = (b == MAGIC0) ? S_MAGIC1 : S_MAGIC0;
          if (matchHello(b)) return EV_HELLO;
        }
        return EV_NONE;
      case S_TYPE:
        header_[0] = b;
        type_ = b;
        len_ = 0;
        count_ = 0;
        state_ = S_LEN;
        return EV_NONE;
      case S_LEN:
        header_[1 + count_] = b;
        len_ |= static_cast<uint32_t>(b) << (8 * count_);
        if (++count_ == 4) {
          if (len_ > cap_) {
            state_ = S_MAGIC0;
            return EV_BAD;
          }
          crc_ = crc32_update(0, header_, 5);
          got_ = 0;
          rxCrc_ = 0;
          count_ = 0;
          state_ = len_ ? S_PAYLOAD : S_CRC;
        }
        return EV_NONE;
      case S_PAYLOAD:
        buf_[got_++] = b;
        if (got_ == len_) {
          crc_ = crc32_update(crc_, buf_, len_);
          state_ = S_CRC;
        }
        return EV_NONE;
      case S_CRC:
        rxCrc_ |= static_cast<uint32_t>(b) << (8 * count_);
        if (++count_ == 4) {
          state_ = S_MAGIC0;
          return rxCrc_ == crc_ ? EV_PACKET : EV_BAD;
        }
        return EV_NONE;
    }
    return EV_NONE;
  }

  uint8_t type() const { return type_; }
  const uint8_t* payload() const { return buf_; }
  uint32_t length() const { return len_; }

 private:
  enum State { S_MAGIC0, S_MAGIC1, S_TYPE, S_LEN, S_PAYLOAD, S_CRC };

  bool matchHello(uint8_t b) {
    static const char kHello[5] = {'C', 'U', 'E', '?', '\n'};
    if (b == static_cast<uint8_t>(kHello[helloFill_])) {
      if (++helloFill_ == 5) {
        helloFill_ = 0;
        return true;
      }
    } else {
      helloFill_ = (b == 'C') ? 1 : 0;
    }
    return false;
  }

  uint8_t* buf_;
  uint32_t cap_;
  State state_;
  uint8_t header_[5];
  uint8_t type_;
  uint8_t count_;
  uint8_t helloFill_;
  uint32_t len_, got_, crc_, rxCrc_;
};

struct Rect {
  uint16_t x, y, w, h;
};

inline uint16_t le16(const uint8_t* p) { return static_cast<uint16_t>(p[0] | (p[1] << 8)); }

// 解析 RECT 包头并检查范围；越界、空矩形、超过 MAX_RECT_PIXELS 都算坏包。
inline bool parse_rect(const uint8_t* p, uint32_t n, uint16_t screen_w, uint16_t screen_h, Rect* r) {
  if (n < RECT_HEADER) return false;
  r->x = le16(p);
  r->y = le16(p + 2);
  r->w = le16(p + 4);
  r->h = le16(p + 6);
  if (r->w == 0 || r->h == 0) return false;
  if (static_cast<uint32_t>(r->w) * r->h > MAX_RECT_PIXELS) return false;
  if (static_cast<uint32_t>(r->x) + r->w > screen_w) return false;
  if (static_cast<uint32_t>(r->y) + r->h > screen_h) return false;
  return true;
}

// RLE 解码到 dst（正好 count 个像素）。控制字节 c：c & 0x80 → 下一个像素重复 (c & 0x7F)+1 次；
// 否则后面跟 c+1 个原样像素。像素是 RGB565 u16 小端。数据不够、多出或越界都返回 false。
inline bool rle_decode(const uint8_t* src, uint32_t n, uint16_t* dst, uint32_t count) {
  uint32_t i = 0, o = 0;
  while (i < n) {
    const uint8_t c = src[i++];
    if (c & 0x80) {
      const uint32_t run = static_cast<uint32_t>(c & 0x7F) + 1;
      if (i + 2 > n || o + run > count) return false;
      const uint16_t value = le16(src + i);
      i += 2;
      for (uint32_t k = 0; k < run; ++k) dst[o++] = value;
    } else {
      const uint32_t literal = static_cast<uint32_t>(c) + 1;
      if (i + 2 * literal > n || o + literal > count) return false;
      for (uint32_t k = 0; k < literal; ++k, i += 2) dst[o++] = le16(src + i);
    }
  }
  return o == count;
}

// 单色帧第 index 个像素（行优先，每字节高位在左）。
inline bool mono_pixel(const uint8_t* bits, uint32_t index) {
  return (bits[index >> 3] >> (7 - (index & 7))) & 1;
}

}  // namespace cue
