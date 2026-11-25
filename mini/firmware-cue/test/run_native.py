"""不用硬件的端到端验证：Python 渲染 + 编码 → 本机 g++ 编译的固件解码器 → 逐像素比对。

用法：D:\\conda\\miniconda3\\python.exe mini/firmware-cue/test/run_native.py
"""

from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "mini" / "pc"))

from cue_proto import frame_packets, packet, ping_packet, rgb565, T_PING  # noqa: E402
from cue_render import device_frame, render  # noqa: E402
from cue_state import VARIANTS  # noqa: E402
from scenarios import DEMO_SECONDS, demo  # noqa: E402

GXX = Path(r"D:\cpp\Dev-Cpp\MinGW64\bin\g++.exe")
BUILD = HERE / "native" / "build"
STEP = 0.5  # 秒；demo 时间线 16 秒 → 32 帧


def compile_test():
    compiler = shutil.which("g++") or (str(GXX) if GXX.exists() else None)
    if compiler is None:
        sys.exit("找不到 g++（试过 PATH 和 D:\\cpp\\Dev-Cpp\\MinGW64\\bin）")
    BUILD.mkdir(parents=True, exist_ok=True)
    exe = BUILD / "test_proto.exe"
    command = [compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", "-static",
               str(HERE / "native" / "test_proto.cpp"), "-o", str(exe)]
    subprocess.run(command, check=True)
    return exe


def write_case(key, variant, folder):
    folder.mkdir(parents=True, exist_ok=True)
    mono = variant["pixel_color"] is not None
    previous = None
    frames = int(DEMO_SECONDS / STEP)
    for index in range(frames):
        seconds = index * STEP
        frame = device_frame(render(demo(seconds), variant, seconds), variant)
        stream = b"".join(frame_packets(frame, previous))
        (folder / f"frame_{index:03d}.bin").write_bytes(stream)
        if mono:
            expect = bytes(1 if value else 0 for value in frame.convert("L").tobytes())
        else:
            expect = b"".join(value.to_bytes(2, "little") for value in rgb565(frame))
        (folder / f"expect_{index:03d}.raw").write_bytes(expect)
        previous = frame
    bad = bytearray(packet(T_PING))
    bad[-1] ^= 0xFF
    (folder / "extra.bin").write_bytes(b"CUE?\n" + bytes(bad) + ping_packet())
    return frames, mono


def main():
    exe = compile_test()
    failed = []
    for key, variant in VARIANTS.items():
        folder = BUILD / key
        frames, mono = write_case(key, variant, folder)
        result = subprocess.run([str(exe), str(folder), str(variant["width"]), str(variant["height"]),
                                 "1" if mono else "0", str(frames)], capture_output=True, text=True)
        line = (result.stdout.strip().splitlines() or ["(no output)"])[-1]
        verdict = "逐像素一致" if result.returncode == 0 else "不一致"
        print(f"{key:7s} {variant['width']}x{variant['height']:<4d} {verdict}  {line}")
        if result.returncode != 0:
            failed.append(key)
            print(result.stdout)
    if failed:
        sys.exit(f"失败：{', '.join(failed)}")
    print("7 款全部通过")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    main()
