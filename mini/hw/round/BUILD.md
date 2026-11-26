# Cue Mini Round 装配说明

1.28" 圆形 IPS，240×240，188 PPI，主控 ESP32-S3 SuperMini。整体约 42.2 × 36.4 × 52.1 mm。

![预览](preview.png)

## 1. 买什么

| 物料 | 数量 | 淘宝搜索关键词 | 价格 | 来源 |
|---|---|---|---|---|
| ESP32-S3 SuperMini 开发板 | 1 | ESP32-S3 SuperMini | ¥18–25（估） | 估计价，下单时为准 |
| 1.28 寸圆形 IPS 屏 GC9A01 240×240 | 1 | 1.28寸 圆形 TFT GC9A01 SPI | ¥10–14 | 淘宝搜索结果价，2026-11 |
| 30AWG 硅胶线（或 10cm 母对母杜邦线） | 1 | 30AWG 硅胶线 / 杜邦线 母对母 10cm | ¥3（估） | 估计价 |
| 6×3mm 钕磁铁 | 4 | 钕铁硼 强磁 6x3mm | ¥2（估） | 估计价（20 颗一包） |

合计约 **¥33–44**（含估价）。不含 USB 数据线（有就不用买，没有约 ¥8）；PLA 外壳能免费打印，不计钱。

## 2. 先量再打印

外壳尺寸按卖家尺寸图画的（lcdwiki 中景园 MSP1281 尺寸图（含厚度分项））。东西到手后先用卡尺量这几项，和 `mini/variants.json` 里 `round` 的 `case` 字段对一下，不一样就改了再重新生成：

- 确认买到的是带尾巴的 MSP1281 款（Waveshare 款是 40.4×37.5 的另一种形状）
- 【最关键】USB-C 母座口比 PCB 板边多伸出多少（现在按 SuperMini 1.6、nano 一体板 1.0 估，改 `case.py` 里的 `BOARD["usb_out"]` / `C3_USB_OUT`）：USB 口是基准点，板子位置、后盖里的套筒和板边槽都从它推出来，后盖槽能容 ±0.5

```powershell
D:\conda\envs\cad\python.exe D:\desk\hardware\h1\mini\hw\case.py --variant round --preview
```

## 3. 打印什么

参数：PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好。

| 文件 | 怎么放 | 尺寸 mm | 用料 | 时长 |
|---|---|---|---|---|
| `shell.stl` | 底座朝下直接打；圆窗上沿有一段悬空，可以加一点支撑或接受轻微下垂；底座后端是敞开的开口（托盘的端壁嵌进去），侧壁内有 2 根螺丝柱 | 42.2 × 35.5 × 52.1 | 5.6 g | 15 分钟 |
| `cover.stl` | 平放 | 38.2 × 11.4 × 37.3 | 2.3 g | 6 分钟 |
| `lid.stl` | 顶面朝下平放；装法：屏和后盖装好后，从底座后端的开口顺着顶面往前推到顶住后盖背面，点胶固定（下面两侧有托条） | 28.9 × 24.3 × 1.8 | 1.6 g | 4 分钟 |
| `tray.stl` | 端壁外面朝下平放（USB 套筒朝上，不用支撑）；装法：主控放到垫条上，托盘连主控一起从底座底下推上去，端壁嵌进后面的开口，2 颗 M2×8 自攻螺丝从托盘底面沉头孔拧进侧壁螺丝柱 | 28.9 × 34.3 × 14.7 | 5.1 g | 14 分钟 |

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
D:\conda\miniconda3\python.exe -m platformio run -e round -t upload --upload-port COM5
```

`COM5` 换成设备管理器里看到的端口号。

## 6. 组装

1. 先不装壳：接好线、刷固件，确认圆屏能亮。
2. 圆屏从表盘后面放进去，尾巴（排针那头）朝下插进底座，尾巴上两个孔套进定位柱，玻璃落进圆形凹槽。
3. 圆形后盖按进表盘后面压住屏；再把后盖后面那条顶盖（lid）从底座后端的开口顺着顶面往前推到顶住后盖，点胶固定。
4. 主控放到托盘的垫条上，USB 母座口对着托盘端壁上的口（USB 口是基准点，板子的位置从口往里推）。
5. 托盘连主控一起从底座底下推上去，端壁嵌进后面的开口；从托盘底面的 2 个沉头孔拧 2 颗 M2×8 自攻螺丝进侧壁内的螺丝柱。4 颗磁铁粘进托盘底面（可选），2 个脚垫凹槽里贴 Ø6 硅胶脚垫。

## 7. 跑起来

```powershell
D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\pc\cue_mini.py run --port COM5
```

电脑握手后自动认出这是哪款屏。AgentDeck 中枢开着时显示真实的 agent 会话；没开时放演示动画。
不想买硬件先看效果：`cue_mini.py sim --variant round` 按实物大小在电脑上模拟。

## 8. 时间和风险

- 快递 2–4 天；打印约 39 分钟；焊接约 20 分钟；组装约 15 分钟；第一次装开发环境 30–60 分钟，之后刷一次固件约 2 分钟。
- 难度 2/5。主要风险：圆屏四角的内容会被裁掉（布局已按圆形设计）；部分模块是方 PCB。
- 屏幕颜色、偏移这类参数不对时，看 [固件说明的上板对照表](../../firmware-cue/README.md)。
