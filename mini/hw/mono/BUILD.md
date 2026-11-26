# Cue Mini Mono 装配说明

1.3" OLED，128×64，111 PPI，主控 ESP32-S3 SuperMini。整体约 39.6 × 34.8 × 41.3 mm。

![预览](preview.png)

## 1. 买什么

| 物料 | 数量 | 淘宝搜索关键词 | 价格 | 来源 |
|---|---|---|---|---|
| ESP32-S3 SuperMini 开发板 | 1 | ESP32-S3 SuperMini | ¥18–25（估） | 估计价，下单时为准 |
| 1.3 寸 OLED 模块 SH1106 I2C 4 针 白色 | 1 | 1.3寸 OLED SH1106 IIC 白色 | ¥10–14 | 淘宝搜索结果价，2026-11 |
| 30AWG 硅胶线（或 10cm 母对母杜邦线） | 1 | 30AWG 硅胶线 / 杜邦线 母对母 10cm | ¥3（估） | 估计价 |
| 6×3mm 钕磁铁 | 4 | 钕铁硼 强磁 6x3mm | ¥2（估） | 估计价（20 颗一包） |
| M2×6 自攻螺丝 | 2 | M2 自攻螺丝 套装 | ¥2（估） | 估计价 |

合计约 **¥35–46**（含估价）。不含 USB 数据线（有就不用买，没有约 ¥8）；PLA 外壳能免费打印，不计钱。

## 2. 先量再打印

外壳尺寸按卖家尺寸图画的（Pololu 3760（同款 1.3 寸 OLED 板）尺寸图；玻璃宽 34.5 为推断）。东西到手后先用卡尺量这几项，和 `mini/variants.json` 里 `mono` 的 `case` 字段对一下，不一样就改了再重新生成：

- 模块 PCB 长宽、四个孔的间距（I2C 4 针版有的没孔或更小）
- 玻璃宽度
- 【最关键】USB-C 母座口比 PCB 板边多伸出多少（现在按 SuperMini 1.6、nano 一体板 1.0 估，改 `case.py` 里的 `BOARD["usb_out"]` / `C3_USB_OUT`）：USB 口是基准点，板子位置、后盖里的套筒和板边槽都从它推出来，后盖槽能容 ±0.5

```powershell
D:\conda\envs\cad\python.exe D:\desk\hardware\h1\mini\hw\case.py --variant mono --preview
```

## 3. 打印什么

参数：PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好。

| 文件 | 怎么放 | 尺寸 mm | 用料 | 时长 |
|---|---|---|---|---|
| `shell.stl` | 底面朝下直接打，前面板后仰 15°，不用支撑；屏窗上沿是桥接；底面有 2 个沉头螺丝孔和 4 个脚垫凹槽 | 39.6 × 34.7 × 41.3 | 14.7 g | 40 分钟 |
| `back.stl` | 外面朝下平放（套筒和螺丝座朝上，不用支撑）；装法：屏、主控装好后从后面推进开口，2 颗 M2×8 自攻螺丝从壳底面沉头孔拧进后盖螺丝座 | 35.6 × 6.8 × 34.7 | 3 g | 8 分钟 |

时长和克数是体积 ÷ 5 mm³/s 估算，PLA 1.24 g/cm³；以切片软件为准。

## 4. 接线

![接线图](wiring.svg)

| 屏幕上的脚 | 接到 | 线色建议 |
|---|---|---|
| GND | GND | <span style="color:#1F2328">■</span> |
| VCC | 3V3 | <span style="color:#D7263D">■</span> |
| SCL | GPIO4 | <span style="color:#E8B400">■</span> |
| SDA | GPIO5 | <span style="color:#2BA84A">■</span> |

不同店家模块的针脚顺序可能不同，以屏幕背面丝印为准；只要同名的脚连同名的口就行。

## 5. 刷固件

第一次要装 PlatformIO（约 1 GB 下载），步骤见 [固件说明](../../firmware-cue/README.md)。之后每次：

```powershell
cd D:\desk\hardware\h1\mini\firmware-cue
D:\conda\miniconda3\python.exe -m platformio run -e mono -t upload --upload-port COM5
```

`COM5` 换成设备管理器里看到的端口号。

## 6. 组装

1. 先不装壳：接好线、刷固件、跑 `cue_mini.py run`，确认屏幕能亮、画面正常。
2. 屏模块排针朝下，从壳里面把四个安装孔套进前壁上的四根定位柱，玻璃落进凹槽；定位柱头用烙铁轻轻烫平，或点胶固定。
3. 主控平放到底部两根垫条上，从后面的开口滑进去；USB-C 母座口朝后，对准后盖上的口（USB 口是基准点，板子的位置从口往里推）。
4. 底面的 4 个凹槽里贴 Ø6 的硅胶脚垫。
5. 把后盖嵌进后面的开口（USB 口套筒会把母座包住），从壳底面的 2 个沉头孔拧 2 颗 M2×8 自攻螺丝进后盖的螺丝座。

## 7. 跑起来

```powershell
D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\pc\cue_mini.py run --port COM5
```

电脑握手后自动认出这是哪款屏。AgentDeck 中枢开着时显示真实的 agent 会话；没开时放演示动画。
不想买硬件先看效果：`cue_mini.py sim --variant mono` 按实物大小在电脑上模拟。

## 8. 时间和风险

- 快递 2–4 天；打印约 47 分钟；焊接约 10 分钟；组装约 15 分钟；第一次装开发环境 30–60 分钟，之后刷一次固件约 2 分钟。
- 难度 2/5。主要风险：SH1106 和 SSD1306 外观一样，买错驱动会花屏；部分模块 VCC/GND 顺序相反。
- 屏幕颜色、偏移这类参数不对时，看 [固件说明的上板对照表](../../firmware-cue/README.md)。
