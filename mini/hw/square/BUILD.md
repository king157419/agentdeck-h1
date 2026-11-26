# Cue Mini Square 装配说明

1.54" IPS，240×240，220 PPI，主控 ESP32-S3 SuperMini。整体约 36.2 × 36.1 × 51.4 mm。

![预览](preview.png)

## 1. 买什么

| 物料 | 数量 | 淘宝搜索关键词 | 价格 | 来源 |
|---|---|---|---|---|
| ESP32-S3 SuperMini 开发板 | 1 | ESP32-S3 SuperMini | ¥18–25（估） | 估计价，下单时为准 |
| 1.54 寸 IPS 屏 ST7789 240×240（8 针带 CS） | 1 | 1.54寸 IPS 240x240 ST7789 SPI 8针 | ¥14.5 | 淘宝搜索结果价，2026-11 |
| 30AWG 硅胶线（或 10cm 母对母杜邦线） | 1 | 30AWG 硅胶线 / 杜邦线 母对母 10cm | ¥3（估） | 估计价 |
| 6×3mm 钕磁铁 | 4 | 钕铁硼 强磁 6x3mm | ¥2（估） | 估计价（20 颗一包） |
| M2×6 自攻螺丝 | 2 | M2 自攻螺丝 套装 | ¥2（估） | 估计价 |

合计约 **¥39.5–46.5**（含估价）。不含 USB 数据线（有就不用买，没有约 ¥8）；PLA 外壳能免费打印，不计钱。

## 2. 先量再打印

外壳尺寸按卖家尺寸图画的（lcdwiki MSP1541 尺寸图 + 屏规格书（面板厚 1.9）；PCB 厚度、背面元件高度是估计）。东西到手后先用卡尺量这几项，和 `mini/variants.json` 里 `square` 的 `case` 字段对一下，不一样就改了再重新生成：

- 模块总厚（图纸没标）
- 确认买到的是 32×43.72 这一款（还有 31×39 的小板）
- 【最关键】USB-C 母座口比 PCB 板边多伸出多少（现在按 SuperMini 1.6、nano 一体板 1.0 估，改 `case.py` 里的 `BOARD["usb_out"]` / `C3_USB_OUT`）：USB 口是基准点，板子位置、后盖里的套筒和板边槽都从它推出来，后盖槽能容 ±0.5

```powershell
D:\conda\envs\cad\python.exe D:\desk\hardware\h1\mini\hw\case.py --variant square --preview
```

## 3. 打印什么

参数：PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好。

| 文件 | 怎么放 | 尺寸 mm | 用料 | 时长 |
|---|---|---|---|---|
| `shell.stl` | 底面朝下直接打，前面板后仰 15°，不用支撑；屏窗上沿是桥接；底面有 2 个沉头螺丝孔和 4 个脚垫凹槽 | 36.2 × 35.9 × 51.4 | 15.1 g | 41 分钟 |
| `back.stl` | 外面朝下平放（套筒和螺丝座朝上，不用支撑）；装法：屏、主控装好后从后面推进开口，2 颗 M2×8 自攻螺丝从壳底面沉头孔拧进后盖螺丝座 | 32.2 × 6.8 × 44.8 | 3.5 g | 10 分钟 |

时长和克数是体积 ÷ 5 mm³/s 估算，PLA 1.24 g/cm³；以切片软件为准。

## 4. 接线

![接线图](wiring.svg)

| 屏幕上的脚 | 接到 | 线色建议 |
|---|---|---|
| GND | GND | <span style="color:#1F2328">■</span> |
| VCC | 3V3 | <span style="color:#D7263D">■</span> |
| SCL | GPIO4 | <span style="color:#E8B400">■</span> |
| SDA | GPIO5 | <span style="color:#2BA84A">■</span> |
| RES | GPIO6 | <span style="color:#9AA4AE">■</span> |
| DC | GPIO7 | <span style="color:#F28C28">■</span> |
| CS | GPIO8 | <span style="color:#8E44AD">■</span> |
| BLK | GPIO9 | <span style="color:#5B6770">■</span> |

不同店家模块的针脚顺序可能不同，以屏幕背面丝印为准；只要同名的脚连同名的口就行。

## 5. 刷固件

第一次要装 PlatformIO（约 1 GB 下载），步骤见 [固件说明](../../firmware-cue/README.md)。之后每次：

```powershell
cd D:\desk\hardware\h1\mini\firmware-cue
D:\conda\miniconda3\python.exe -m platformio run -e square -t upload --upload-port COM5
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
不想买硬件先看效果：`cue_mini.py sim --variant square` 按实物大小在电脑上模拟。

## 8. 时间和风险

- 快递 2–4 天；打印约 50 分钟；焊接约 20 分钟；组装约 15 分钟；第一次装开发环境 30–60 分钟，之后刷一次固件约 2 分钟。
- 难度 2/5。主要风险：颜色反转、显存偏移这类参数要上板调（固件 README 有对照表）。
- 屏幕颜色、偏移这类参数不对时，看 [固件说明的上板对照表](../../firmware-cue/README.md)。
