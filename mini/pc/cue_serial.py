"""把渲染好的画面经 USB 发给 Cue Mini 真机；--dry-run 时不开串口，只统计要发多少字节。"""

import time

from cue_proto import ACK, HELLO, frame_packets, parse_hello, ping_packet
from cue_render import device_frame, render
from cue_state import VARIANTS

HEARTBEAT_SECONDS = 5  # 画面不变时也定期发 PING，设备 15 秒收不到包会显示“Waiting for PC”
ASSUMED_BYTES_PER_SECOND = 400_000  # USB CDC 保守估计，只用于 --dry-run 的耗时估算


class Link:
    """一条到设备的串口连接：握手、发包、等应答。"""

    def __init__(self, port, timeout=0.5):
        import serial

        # 先关掉 DTR/RTS 再打开：ESP32 的原生 USB 会把这两根线的跳变当成复位信号。
        # port 也可以是网址，比如 Wokwi 仿真转发出来的串口 rfc2217://localhost:4000。
        if "://" in port:
            self.serial = serial.serial_for_url(port, do_not_open=True)
        else:
            self.serial = serial.Serial()
            self.serial.port = port
        self.serial.baudrate = 115200
        self.serial.timeout, self.serial.write_timeout = timeout, 2
        self.serial.dtr = self.serial.rts = False
        self.serial.open()

    def hello(self, attempts=3):
        for _ in range(attempts):
            self.serial.reset_input_buffer()
            self.serial.write(HELLO)
            deadline = time.monotonic() + 1.5
            while time.monotonic() < deadline:
                line = self.serial.readline().decode("utf-8", "replace").strip()
                if not line.startswith("{"):
                    continue  # 跳过开机日志之类的杂行
                try:
                    return parse_hello(line)
                except ValueError:
                    continue
        raise ConnectionError("设备没有回应握手（CUE?）")

    def send(self, data):
        self.serial.write(data)
        return self.serial.read(1) == bytes([ACK])

    def close(self):
        try:
            self.serial.close()
        except OSError:
            pass


def pick_variant(info, override=None):
    key = override or info.get("variant")
    if key not in VARIANTS:
        raise ConnectionError(f"不认识的型号：{key!r}")
    variant = VARIANTS[key]
    if (info.get("w"), info.get("h")) != (variant["width"], variant["height"]):
        raise ConnectionError(f"设备报告 {info.get('w')}×{info.get('h')}，"
                              f"和 {key} 的 {variant['width']}×{variant['height']} 不一致")
    return variant


def run(port, next_state, *, fps=5, override=None, log=print):
    """一直运行：连上设备就按 fps 推画面，断开后每 2 秒重连。next_state() 返回 (state, t, 来源)。"""
    import serial

    period = 1 / fps
    while True:
        link = None
        try:
            link = Link(port)
            info = link.hello()
            variant = pick_variant(info, override)
            log(f"已连接 {variant['name']}（固件 {info.get('fw', '?')}），{port}")
            previous, last_sent, source = None, 0.0, None
            while True:
                tick = time.monotonic()
                state, seconds, current = next_state()
                if current != source:
                    source = current
                    log(f"数据来源：{source}")
                frame = device_frame(render(state, variant, seconds), variant)
                packets = frame_packets(frame, previous)
                if not packets and tick - last_sent > HEARTBEAT_SECONDS:
                    packets = [ping_packet()]
                for item in packets:
                    if not link.send(item):
                        raise ConnectionError("设备没有确认（NAK 或超时）")
                if packets:
                    last_sent = tick
                previous = frame
                time.sleep(max(0.0, period - (time.monotonic() - tick)))
        except (OSError, ConnectionError, serial.SerialException) as error:
            log(f"连接断开：{error}；2 秒后重连")
            time.sleep(2)
        finally:
            if link is not None:
                link.close()


def dry_run(variant_key, next_state, *, seconds=16, fps=5, out=None, log=print):
    """不开串口：按 fps 模拟推送，打印每帧字节数和估算耗时。返回总字节数。"""
    variant = VARIANTS[variant_key]
    previous, total, frames, busiest = None, 0, 0, 0
    stream = open(out, "wb") if out else None
    try:
        log(f"{variant['name']}  {variant['width']}×{variant['height']}  {fps:g} fps  {seconds:g} 秒")
        for index in range(int(seconds * fps)):
            state, t, _ = next_state(index / fps)
            frame = device_frame(render(state, variant, t), variant)
            packets = frame_packets(frame, previous)
            size = sum(len(item) for item in packets)
            if stream:
                for item in packets:
                    stream.write(item)
            if size:
                frames += 1
                ms = size / ASSUMED_BYTES_PER_SECOND * 1000
                log(f"  t={t:5.1f}s  {len(packets):2d} 包  {size:7,d} 字节  ≈{ms:5.1f} ms")
            total += size
            busiest = max(busiest, size)
            previous = frame
    finally:
        if stream:
            stream.close()
    worst_ms = busiest / ASSUMED_BYTES_PER_SECOND * 1000
    log(f"合计 {total:,} 字节，{frames} 帧有变化；最大一帧 {busiest:,} 字节 ≈{worst_ms:.0f} ms"
        f"（按 {ASSUMED_BYTES_PER_SECOND // 1000} KB/s 估算）")
    return total
