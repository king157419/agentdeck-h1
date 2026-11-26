# Cue Mini Holo 装配说明

1.3" IPS + 25.4mm 分光棱镜，240×240，261 PPI，主控 ESP32-S3 SuperMini。整体约 32 × 43.4 × 20.3 mm。

![预览](preview.png)

## 1. 买什么

| 物料 | 数量 | 淘宝搜索关键词 | 价格 | 来源 |
|---|---|---|---|---|
| ESP32-S3 SuperMini 开发板 | 1 | ESP32-S3 SuperMini | ¥18–25（估） | 估计价，下单时为准 |
| 1.3 寸 IPS 屏 ST7789 240×240（7 针） | 1 | 1.3寸 IPS 240x240 ST7789 SPI 7针 | ¥12–16 | 淘宝搜索结果价，2026-11（¥15.9 一款） |
| 25.4mm 分光棱镜（1:1 半透半反） | 1 | 25.4mm 分光棱镜 半透半反 HoloCubic | ¥10–30 | 淘宝搜索结果价，2026-11（¥6 左右的低价款镀膜质量不稳） |
| 30AWG 硅胶线（或 10cm 母对母杜邦线） | 1 | 30AWG 硅胶线 / 杜邦线 母对母 10cm | ¥3（估） | 估计价 |
| 6×3mm 钕磁铁 | 4 | 钕铁硼 强磁 6x3mm | ¥2（估） | 估计价（20 颗一包） |

合计约 **¥45–76**（含估价）。不含 USB 数据线（有就不用买，没有约 ¥8）；PLA 外壳能免费打印，不计钱。

## 2. 先量再打印

外壳尺寸按卖家尺寸图画的（lcdwiki 1.3inch IPS 尺寸图 + TFT1301 规格书（面板厚 1.5）；PCB 厚度、背面元件高度是估计）。东西到手后先用卡尺量这几项，和 `mini/variants.json` 里 `holo` 的 `case` 字段对一下，不一样就改了再重新生成：

- 模块总厚（图纸没标）
- 棱镜实际边长、分光面的对角线方向

```powershell
D:\conda\envs\cad\python.exe D:\desk\hardware\h1\mini\hw\case.py --variant holo --preview
```

## 3. 打印什么

参数：PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好。

| 文件 | 怎么放 | 尺寸 mm | 用料 | 时长 |
|---|---|---|---|---|
| `base.stl` | 倒过来打（顶面贴床），棱镜座朝下，不用支撑 | 32 × 43.4 × 20.3 | 8.5 g | 23 分钟 |
| `plate.stl` | 平放，垫条朝上 | 28 × 39.4 × 5.5 | 5.2 g | 14 分钟 |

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
| BLK | GPIO9 | <span style="color:#5B6770">■</span> |

不同店家模块的针脚顺序可能不同，以屏幕背面丝印为准；只要同名的脚连同名的口就行。 7 针屏没有 CS 脚，GPIO8 空着。

## 5. 刷固件

第一次要装 PlatformIO（约 1 GB 下载），步骤见 [固件说明](../../firmware-cue/README.md)。之后每次：

```powershell
cd D:\desk\hardware\h1\mini\firmware-cue
D:\conda\miniconda3\python.exe -m platformio run -e holo -t upload --upload-port COM5
```

`COM5` 换成设备管理器里看到的端口号。

## 6. 组装

1. 先刷固件跑起来。此时直接看屏幕，画面是左右反的——这是对的，透过棱镜看就正了。
2. 撕掉屏幕保护膜，屏幕朝上、排针朝后，贴到底座顶面下方，可视区对准方窗。
3. 主控放到底板垫条上，USB 口对准后面开孔；底板塞进底座。
4. 棱镜放进顶上的方座。棱镜里的斜膜要让画面反射到正前方：放上去看一眼，不对就转 90° 再试。
5. 4 颗磁铁粘进底板（可选）。

## 7. 跑起来

```powershell
D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\pc\cue_mini.py run --port COM5
```

电脑握手后自动认出这是哪款屏。AgentDeck 中枢开着时显示真实的 agent 会话；没开时放演示动画。
不想买硬件先看效果：`cue_mini.py sim --variant holo` 按实物大小在电脑上模拟。

## 8. 时间和风险

- 快递 2–4 天；打印约 37 分钟；焊接约 25 分钟；组装约 30 分钟；第一次装开发环境 30–60 分钟，之后刷一次固件约 2 分钟。
- 难度 4/5。主要风险：棱镜质量差异大；7 针无 CS 的屏要用 SPI 模式 3；屏幕保护膜要撕掉；画面镜像已由电脑端处理。
- 屏幕颜色、偏移这类参数不对时，看 [固件说明的上板对照表](../../firmware-cue/README.md)。
