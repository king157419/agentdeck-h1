# 简报 B：Cue Mini 固件 + USB 帧协议（7 款共用）

## 背景
简报 A 已做好电脑端渲染器（`mini/pc/cue_render.py`、`mini/variants.json`）。架构是电脑端渲染、USB 发像素、ESP32 只负责推屏。
本简报做：帧协议（Python 编码 + C++ 解码）、固件、电脑端串口发送，以及不需要硬件的端到端验证。

## 协议（两端必须一致，写进 `mini/firmware-cue/PROTOCOL.md`）
- 握手：电脑发 `CUE?\n`；设备回一行 JSON：`{"cue":"mini","fw":"0.1.0","variant":"plus","w":240,"h":320,"fmt":"rgb565"}`（单色屏 `fmt` 为 `mono1`）。电脑据此自动选布局，不用手填型号。
- 包：`C5 0E` 魔数 | type(1B) | len(u32 LE) | payload | crc32(u32 LE，算 type+len+payload，标准 zlib crc32)。
  - `0x01` RECT565_RLE：x,y,w,h（各 u16 LE）+ RLE 像素流。像素是 RGB565 u16 LE。RLE：控制字节 c，若 c&0x80，则下一个像素重复 (c&0x7F)+1 次；否则后面跟 c+1 个原样像素。
  - `0x02` MONO_FULL：整帧 1bpp，行优先，每字节高位在左，1=点亮，长度 w*h/8。
  - `0x03` BRIGHTNESS：1 字节 0–255。
  - `0x04` PING：无 payload。
- 每收完一个包，设备回 1 字节：`0x06` 成功 / `0x15` 失败（CRC 或长度不对，丢弃并等下一个魔数）。电脑等到应答再发下一个；500 ms 没应答就重新握手。
- 设备 15 秒没收到包：自己画“Waiting for PC”待机画面（用库自带 ASCII 字体）。开机先显示 “Cue Mini <variant>” 1 秒。
- holo 的镜像由电脑做（简报 A 的 `device_frame`），固件不管。

## 要做的事
1. `mini/pc/cue_proto.py`：编码（RLE、单色打包、组包、crc）+ 纯 Python 参考解码器。
   `mini/pc/cue_serial.py`：打开串口 → 握手 → 每 200 ms 取状态并渲染 → 和上一帧比，按 16×16 分块找变化区域、合并成矩形 → 发包等应答；断开后自动重连。
   接进 `mini/pc/cue_mini.py run --port COMx`（状态源和 sim 一样：中枢连得上用真数据，否则 demo）。另加 `run --dry-run`：不开串口，把要发的包写到文件，打印每帧字节数和估算传输时间。
2. `mini/firmware-cue/`（PlatformIO + Arduino 框架）：
   - `platformio.ini`：`platform = espressif32@6.9.0`，每款一个 env（nano / mono / glass / square / plus / holo / round）。S3 SuperMini 用 `board = esp32-s3-devkitc-1`、4MB flash；nano 用 `esp32-c3-devkitm-1`。都加 `-DARDUINO_USB_MODE=1 -DARDUINO_USB_CDC_ON_BOOT=1`，并用 `-DCUE_VARIANT_xxx` 选款。库版本写死：彩屏用 LovyanGFX，单色屏用 U8g2（写你确定存在的版本号）。
   - 引脚（S3 SuperMini，所有款一致，方便一根线对一根线）：SPI 屏 SCL/SCK→GPIO4、SDA/MOSI→GPIO5、RES→GPIO6、DC→GPIO7、CS→GPIO8、BLK→GPIO9；I2C 屏（mono）SCL→GPIO4、SDA→GPIO5。nano 板载屏 SDA=GPIO5、SCL=GPIO6（U8g2 用 `U8G2_SSD1306_72X40_ER_F_HW_I2C`）。glass 用 `U8G2_SSD1309_128X64_NONAME0_F_4W_HW_SPI`，mono 用 `U8G2_SH1106_128X64_NONAME_F_HW_I2C`。
   - 彩屏：square/holo = ST7789 240×240（显存 240×320 的偏移要处理好），plus = ST7789 240×320，round = GC9A01 240×240；IPS 屏一般要 `invert = true`；SPI 40 MHz；背光 PWM。把每款的面板参数集中在 `include/panel_config.h`，标注哪些参数要上板确认（颜色反转、RGB/BGR 顺序、偏移）。
   - `include/cue_proto.h`：纯 C++、不依赖 Arduino 的流式解码器（逐字节喂入、回调出矩形/整帧），固件和本机测试共用。单色帧要转成 U8g2 缓冲区的页格式。
   - `README.md`：怎么编译、刷写（PlatformIO 命令；首次装 PlatformIO 的步骤写清楚，但**本次不要安装**）、怎么确认屏参数。
3. 不用硬件的端到端验证：
   - `mini/pc/test_proto.py`：编码→参考解码往返一致；RLE 最坏情况大小；坏 CRC 被拒；分块找变化区域正确。
   - `mini/firmware-cue/test/native/test_proto.cpp` + `mini/firmware-cue/test/run_native.py`：用 Python 把 7 款 demo 时间线的真实帧编码成包文件，用本机 g++（`D:/cpp/Dev-Cpp/MinGW64/bin/g++.exe`）编译 C++ 解码器，解出画面后和 Python 渲染结果**逐像素比对**。

## 不要做
- 不装 PlatformIO、不下载任何东西（编译验证等用户同意下载工具链后再做）；不打开真实串口；不 commit。
- 不改 `pc/`、`dist/`、`mini/firmware-1602/`、`mini/firmware-color/`。

## 做完的标准
- `python mini/pc/test_proto.py`、`python mini/pc/test_render.py`、`python mini/firmware-cue/test/run_native.py` 全过（用 `D:\conda\miniconda3\python.exe`），贴输出尾部，`run_native` 要列出 7 款各比对了多少帧、是否逐像素一致。
- `python mini/pc/cue_mini.py run --dry-run --variant plus` 打印出每帧字节数和估算耗时。
- 列出新增文件；单独列出“要上板才能确认的固件参数”。

## 顺手改渲染（审图意见，改 `mini/pc/cue_render.py`，改完重新 `export`）
1. 审批画面要写清是谁在等：square/holo 的审批卡加一行 agent 徽标 + 会话标题；mono/glass 的标题行写成如 “CX 等你批准 HIGH”；nano 已经有 “CX ASK”，不用改。
2. glass（透明 OLED）：点亮的像素是淡蓝色，不亮的地方是透明的。大面积反色会变成一整块蓝板，透明感没了，也更耗电、易烧屏。所以 glass 不要整行/整屏反色：焦点行改成左侧竖条或方括号，审批改成边框 + 闪烁文字。
3. holo：棱镜里黑色=透明，所以除内容外全部纯黑 #000000，卡片不要底色，只留描边和文字。
4. mono（普通 OLED）也少用大面积反色：审批全屏反色只在前 1 秒闪一下，然后回到黑底白字。
测试里加一条：glass、holo 每一帧点亮像素占比 < 35%。
