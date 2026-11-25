"""Cue Mini 的 USB 帧协议：电脑端编码，外加一个纯 Python 参考解码器（测试用）。

协议全文见 mini/firmware-cue/PROTOCOL.md。要点：
- 握手：电脑发 b"CUE?\\n"，设备回一行 JSON（型号、分辨率、像素格式）。
- 包：C5 0E | type(1B) | len(u32 LE) | payload | crc32(u32 LE，算 type+len+payload)。
- 设备每收完一个包回 1 字节：0x06 成功，0x15 失败。
- 彩屏只发变化的矩形，矩形按行切成小条，保证单包像素 ≤ MAX_RECT_PIXELS，
  这样设备只要一块固定大小的缓冲区，收完整包、校验通过才上屏。
"""

from itertools import groupby
import json
import struct
import zlib

from PIL import ImageChops

MAGIC = b"\xC5\x0E"
HELLO = b"CUE?\n"
T_RECT, T_MONO, T_BRIGHT, T_PING = 0x01, 0x02, 0x03, 0x04
ACK, NAK = 0x06, 0x15
MAX_RECT_PIXELS = 8192
RECT_HEADER = 8
# RLE 最坏情况：全是原样像素，每 128 个像素多 1 个控制字节。
MAX_PAYLOAD = RECT_HEADER + MAX_RECT_PIXELS * 2 + (MAX_RECT_PIXELS + 127) // 128


def packet(kind, payload=b""):
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"包太大：{len(payload)} > {MAX_PAYLOAD}")
    body = struct.pack("<BI", kind, len(payload)) + payload
    return MAGIC + body + struct.pack("<I", zlib.crc32(body) & 0xFFFFFFFF)


def rgb565(image):
    """RGB 图 → RGB565 数值列表（行优先）。"""
    red, green, blue = (band.tobytes() for band in image.convert("RGB").split())
    return [((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
            for r, g, b in zip(red, green, blue)]


def rle_encode(pixels):
    """控制字节 c：c & 0x80 → 下一个像素重复 (c & 0x7F)+1 次；否则后面跟 c+1 个原样像素。"""
    out = bytearray()
    literal = []

    def flush():
        while literal:
            chunk = literal[:128]
            del literal[:128]
            out.append(len(chunk) - 1)
            out.extend(struct.pack(f"<{len(chunk)}H", *chunk))

    for value, group in groupby(pixels):
        count = sum(1 for _ in group)
        if count == 1:
            literal.append(value)
            if len(literal) >= 128:
                flush()
            continue
        flush()
        while count:
            run = min(count, 128)
            if run == 1:
                literal.append(value)
            else:
                out.append(0x80 | (run - 1))
                out.extend(struct.pack("<H", value))
            count -= run
    flush()
    return bytes(out)


def rle_decode(data, count):
    pixels = []
    index = 0
    while index < len(data):
        control = data[index]
        index += 1
        if control & 0x80:
            (value,) = struct.unpack_from("<H", data, index)
            index += 2
            pixels.extend([value] * ((control & 0x7F) + 1))
        else:
            n = control + 1
            pixels.extend(struct.unpack_from(f"<{n}H", data, index))
            index += 2 * n
        if len(pixels) > count:
            raise ValueError("RLE 解出的像素比矩形多")
    if len(pixels) != count:
        raise ValueError("RLE 解出的像素数不对")
    return pixels


def bands(box, limit=MAX_RECT_PIXELS):
    """把矩形按行切成每条不超过 limit 个像素的小条。"""
    x0, y0, x1, y1 = box
    width = x1 - x0
    rows = max(1, limit // width)
    for top in range(y0, y1, rows):
        yield (x0, top, x1, min(y1, top + rows))


def rect_packets(image, box):
    """把 image 上 box 区域编码成一组 RECT 包。"""
    packets = []
    for left, top, right, bottom in bands(box):
        pixels = rgb565(image.crop((left, top, right, bottom)))
        header = struct.pack("<4H", left, top, right - left, bottom - top)
        packets.append(packet(T_RECT, header + rle_encode(pixels)))
    return packets


def mono_packet(image):
    """单色整帧：行优先，每字节高位在左，1 = 点亮。"""
    if image.mode != "1":
        raise ValueError("单色帧必须是 PIL mode '1'")
    if image.width % 8:
        raise ValueError("单色屏宽度必须是 8 的倍数")
    return packet(T_MONO, image.tobytes())


def brightness_packet(level):
    return packet(T_BRIGHT, bytes([max(0, min(255, int(level)))]))


def ping_packet():
    return packet(T_PING)


def frame_packets(current, previous=None):
    """生成把屏幕从 previous 更新到 current 需要的包；没有变化时返回空列表。"""
    if current.mode == "1":
        if previous is not None and previous.tobytes() == current.tobytes():
            return []
        return [mono_packet(current)]
    if previous is None or previous.size != current.size:
        box = (0, 0, current.width, current.height)
    else:
        box = ImageChops.difference(current.convert("RGB"), previous.convert("RGB")).getbbox()
        if box is None:
            return []
    return rect_packets(current, box)


def parse_hello(line):
    info = json.loads(line)
    if info.get("cue") != "mini":
        raise ValueError(f"不是 Cue Mini：{line!r}")
    return info


class Decoder:
    """参考解码器：逐字节喂入，和固件里的 C++ 状态机行为一致。"""

    def __init__(self, width, height, mono):
        self.width, self.height, self.mono = width, height, mono
        self.frame = [0] * (width * height)
        self.buffer = bytearray()
        self.events = []

    def feed(self, data):
        self.buffer.extend(data)
        while True:
            start = self.buffer.find(MAGIC)
            if start < 0:
                del self.buffer[:max(0, len(self.buffer) - 1)]
                return
            del self.buffer[:start]
            if len(self.buffer) < 7:
                return
            kind, length = struct.unpack_from("<BI", self.buffer, 2)
            if length > MAX_PAYLOAD:
                self.events.append(NAK)
                del self.buffer[:2]
                continue
            total = 7 + length + 4
            if len(self.buffer) < total:
                return
            body = bytes(self.buffer[2:7 + length])
            (crc,) = struct.unpack_from("<I", self.buffer, 7 + length)
            del self.buffer[:total]
            if crc != zlib.crc32(body) & 0xFFFFFFFF or not self.apply(kind, body[5:]):
                self.events.append(NAK)
            else:
                self.events.append(ACK)

    def apply(self, kind, payload):
        if kind == T_RECT and not self.mono:
            if len(payload) < RECT_HEADER:
                return False
            x, y, w, h = struct.unpack_from("<4H", payload)
            if w == 0 or h == 0 or w * h > MAX_RECT_PIXELS or x + w > self.width or y + h > self.height:
                return False
            try:
                pixels = rle_decode(payload[RECT_HEADER:], w * h)
            except (ValueError, struct.error):
                return False
            for row in range(h):
                start = (y + row) * self.width + x
                self.frame[start:start + w] = pixels[row * w:(row + 1) * w]
            return True
        if kind == T_MONO and self.mono:
            if len(payload) != self.width * self.height // 8:
                return False
            for index in range(self.width * self.height):
                self.frame[index] = (payload[index >> 3] >> (7 - (index & 7))) & 1
            return True
        if kind == T_BRIGHT:
            return len(payload) == 1
        if kind == T_PING:
            return not payload
        return False
