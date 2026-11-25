# Cue Mini USB 帧协议 v0.1

电脑端把画面画好（`mini/pc/cue_render.py`），经 USB 串口发给 ESP32；ESP32 只负责把像素推到屏上。
编码在 `mini/pc/cue_proto.py`，设备端解码在 `include/cue_proto.h`（本机测试和固件共用同一份）。

## 握手

电脑发 `CUE?\n`，设备回一行 JSON：

```json
{"cue":"mini","fw":"0.1.0","variant":"plus","w":240,"h":320,"fmt":"rgb565"}
```

单色屏的 `fmt` 是 `mono1`。电脑据 `variant` 自动选布局，不用手填型号；`w`、`h` 对不上就拒绝连接。

## 包

| 字段 | 长度 | 说明 |
|---|---|---|
| 魔数 | 2 | `C5 0E` |
| type | 1 | 见下表 |
| len | 4 | payload 长度，u32 小端，最大 16,456 |
| payload | len | |
| crc32 | 4 | 标准 zlib CRC32，算 type + len + payload，u32 小端 |

| type | 名称 | payload |
|---|---|---|
| `0x01` | RECT565_RLE | x、y、w、h（各 u16 小端）+ RLE 像素流；w×h ≤ 8192 |
| `0x02` | MONO_FULL | 整帧 1bpp，行优先，每字节高位在左，1 = 点亮，长度 w×h/8 |
| `0x03` | BRIGHTNESS | 1 字节，0–255 |
| `0x04` | PING | 空 |

**RLE**：像素是 RGB565 的 u16 小端。控制字节 `c`：若 `c & 0x80`，下一个像素重复 `(c & 0x7F) + 1` 次；否则后面跟 `c + 1` 个原样像素。

## 应答与容错

- 设备每收完一个包回 1 字节：`0x06` 成功，`0x15` 失败（CRC 不对、长度超限、矩形越界、RLE 像素数不对）。
- 电脑等到应答再发下一个包；500 ms 没应答就断开重连、重新握手，并整屏重发。
- 彩屏只发变化区域；变化区域按行切成 ≤ 8192 像素的小条，所以设备只需要一块 16.5 KB 的固定缓冲区，收完整包、CRC 通过才上屏。
- 画面不变时电脑每 5 秒发一次 PING；设备 15 秒没收到任何包就显示 “Waiting for PC”。
- holo 的左右镜像由电脑端 `device_frame()` 做，协议和固件不区分。
