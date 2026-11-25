r"""生成 Wokwi 仿真工程：mini/wokwi/<款>/diagram.json + wokwi.toml，接线和 mini/variants.json 里的真机接线一致。

运行：D:\conda\miniconda3\python.exe mini/wokwi/make.py
Wokwi 没有我们用的几种屏，所以用替身：彩屏 → ILI9341（240×320），单色屏 → SSD1306 128×64（I2C）。
串口用芯片自带的 USB（USB_SERIAL_JTAG），和真机一样；wokwi.toml 把它转发到本机 4000 端口，
电脑端直接：python mini/pc/cue_mini.py run --port rfc2217://localhost:4000
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MINI = HERE.parent
VARIANTS = json.loads((MINI / "variants.json").read_text(encoding="utf-8"))
COLOR = {"SCL": "purple", "SDA": "blue", "RES": "gray", "DC": "green", "CS": "orange", "BLK": "yellow"}


def diagram(key, v):
    c3 = key == "nano"
    board = {"type": "board-esp32-c3-devkitm-1" if c3 else "board-esp32-s3-devkitc-1", "id": "esp",
             "top": 0, "left": 0, "attrs": {"serialInterface": "USB_SERIAL_JTAG"}}
    v3, gnd = "esp:3V3.1", "esp:GND.1"
    if v["width"] <= 128:  # 单色屏 → SSD1306 I2C
        screen = {"type": "board-ssd1306", "id": "oled", "top": -120, "left": 170, "attrs": {}}
        scl, sda = ("6", "5") if c3 else ("4", "5")
        wires = [["oled:VCC", v3, "red", []], ["oled:GND", gnd, "black", []],
                 ["oled:SCL", f"esp:{scl}", COLOR["SCL"], []], ["oled:SDA", f"esp:{sda}", COLOR["SDA"], []]]
    else:  # 彩屏 → ILI9341，引脚和真机一致：SCL4 SDA5 RES6 DC7 CS8 BLK9
        screen = {"type": "wokwi-ili9341", "id": "lcd", "top": -160, "left": 200, "attrs": {}}
        wires = [["lcd:VCC", v3, "red", []], ["lcd:GND", gnd, "black", []],
                 ["lcd:SCK", "esp:4", COLOR["SCL"], []], ["lcd:MOSI", "esp:5", COLOR["SDA"], []],
                 ["lcd:RST", "esp:6", COLOR["RES"], []], ["lcd:D/C", "esp:7", COLOR["DC"], []],
                 ["lcd:CS", "esp:8", COLOR["CS"], []], ["lcd:LED", "esp:9", COLOR["BLK"], []]]
    return {"version": 1, "author": "Cue Mini", "editor": "wokwi", "parts": [board, screen],
            "connections": wires, "dependencies": {}}


def main():
    for key, v in VARIANTS.items():
        out = HERE / key
        out.mkdir(exist_ok=True)
        (out / "diagram.json").write_text(json.dumps(diagram(key, v), ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        build = f"../../firmware-cue/.pio/build/{key}_sim"
        (out / "wokwi.toml").write_text(
            "# 固件先编译：在 mini/firmware-cue 里运行 pio run -e " + key + "_sim\n"
            "[wokwi]\nversion = 1\n"
            f"firmware = '{build}/firmware.bin'\nelf = '{build}/firmware.elf'\n"
            "# 把仿真里的 USB 串口转发到本机 4000 端口，电脑端用 rfc2217://localhost:4000 连上来\n"
            "rfc2217ServerPort = 4000\n", encoding="utf-8")
        print(key, "->", out.relative_to(MINI).as_posix())


if __name__ == "__main__":
    main()
