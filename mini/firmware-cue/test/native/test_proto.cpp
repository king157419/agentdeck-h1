// 本机测试：用和固件同一份 include/cue_proto.h 解 Python 生成的包，逐像素比对。
// 由 test/run_native.py 编译和驱动，不要单独手工跑。
//
// 用法：test_proto <目录> <宽> <高> <单色 0|1> <帧数>
//   <目录>/frame_NNN.bin   这一帧电脑要发的全部包
//   <目录>/expect_NNN.raw  这一帧之后屏幕应有的内容（彩色：每像素 u16 小端；单色：每像素 1 字节 0/1）
//   <目录>/extra.bin       "CUE?\n" + 一个坏 CRC 的包 + 一个好的 PING，期望依次得到 HELLO、BAD、PACKET
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "../../include/cue_proto.h"

static std::vector<uint8_t> read_file(const std::string& path) {
  std::vector<uint8_t> data;
  FILE* f = std::fopen(path.c_str(), "rb");
  if (!f) return data;
  unsigned char chunk[4096];
  size_t n;
  while ((n = std::fread(chunk, 1, sizeof(chunk), f)) > 0) data.insert(data.end(), chunk, chunk + n);
  std::fclose(f);
  return data;
}

struct Screen {
  int w, h;
  bool mono;
  std::vector<uint16_t> fb;
  std::vector<uint16_t> pixels;
};

// 和固件 main.cpp 的 handlePacket 同样的分支：返回 true 表示设备会回 ACK。
static bool apply(Screen& s, const cue::Decoder& d) {
  const uint8_t* p = d.payload();
  const uint32_t n = d.length();
  switch (d.type()) {
    case cue::T_RECT: {
      if (s.mono) return false;
      cue::Rect r;
      if (!cue::parse_rect(p, n, s.w, s.h, &r)) return false;
      const uint32_t count = static_cast<uint32_t>(r.w) * r.h;
      if (!cue::rle_decode(p + cue::RECT_HEADER, n - cue::RECT_HEADER, s.pixels.data(), count)) return false;
      for (uint32_t row = 0; row < r.h; ++row)
        for (uint32_t col = 0; col < r.w; ++col)
          s.fb[(r.y + row) * s.w + r.x + col] = s.pixels[row * r.w + col];
      return true;
    }
    case cue::T_MONO: {
      if (!s.mono) return false;
      const uint32_t total = static_cast<uint32_t>(s.w) * s.h;
      if (n != total / 8) return false;
      for (uint32_t i = 0; i < total; ++i) s.fb[i] = cue::mono_pixel(p, i) ? 1 : 0;
      return true;
    }
    case cue::T_BRIGHT:
      return n == 1;
    case cue::T_PING:
      return n == 0;
  }
  return false;
}

int main(int argc, char** argv) {
  if (argc != 6) {
    std::fprintf(stderr, "usage: test_proto <dir> <w> <h> <mono> <frames>\n");
    return 2;
  }
  const std::string dir = argv[1];
  Screen s;
  s.w = std::atoi(argv[2]);
  s.h = std::atoi(argv[3]);
  s.mono = std::atoi(argv[4]) != 0;
  const int frames = std::atoi(argv[5]);
  s.fb.assign(static_cast<size_t>(s.w) * s.h, 0);
  s.pixels.assign(cue::MAX_RECT_PIXELS, 0);

  std::vector<uint8_t> payload(cue::MAX_PAYLOAD);
  cue::Decoder decoder(payload.data(), static_cast<uint32_t>(payload.size()));
  int acks = 0, naks = 0, hellos = 0, bad_frames = 0, packets_bytes = 0;

  for (int i = 0; i < frames; ++i) {
    char name[64];
    std::snprintf(name, sizeof(name), "/frame_%03d.bin", i);
    const std::vector<uint8_t> stream = read_file(dir + name);
    packets_bytes += static_cast<int>(stream.size());
    for (size_t k = 0; k < stream.size(); ++k) {
      const cue::Event ev = decoder.feed(stream[k]);
      if (ev == cue::EV_PACKET) {
        if (apply(s, decoder)) ++acks; else ++naks;
      } else if (ev == cue::EV_BAD) {
        ++naks;
      } else if (ev == cue::EV_HELLO) {
        ++hellos;
      }
    }
    std::snprintf(name, sizeof(name), "/expect_%03d.raw", i);
    const std::vector<uint8_t> expect = read_file(dir + name);
    const size_t want = s.mono ? s.fb.size() : s.fb.size() * 2;
    int mismatches = 0;
    if (expect.size() != want) {
      mismatches = -1;
    } else {
      for (size_t px = 0; px < s.fb.size(); ++px) {
        const uint16_t e = s.mono ? expect[px] : static_cast<uint16_t>(expect[2 * px] | (expect[2 * px + 1] << 8));
        if (s.fb[px] != e) ++mismatches;
      }
    }
    if (mismatches != 0) {
      ++bad_frames;
      std::printf("frame %d: %d mismatched pixels\n", i, mismatches);
    }
  }

  // 握手、坏 CRC、好包的识别顺序。
  std::vector<int> events;
  const std::vector<uint8_t> extra = read_file(dir + "/extra.bin");
  for (size_t k = 0; k < extra.size(); ++k) {
    const cue::Event ev = decoder.feed(extra[k]);
    if (ev != cue::EV_NONE) events.push_back(ev);
  }
  const bool extra_ok = events.size() == 3 && events[0] == cue::EV_HELLO && events[1] == cue::EV_BAD &&
                        events[2] == cue::EV_PACKET;

  std::printf("frames=%d bytes=%d acks=%d naks=%d hellos=%d bad_frames=%d extra=%s\n", frames,
              packets_bytes, acks, naks, hellos, bad_frames, extra_ok ? "ok" : "FAIL");
  return (bad_frames == 0 && naks == 0 && hellos == 0 && extra_ok) ? 0 : 1;
}
