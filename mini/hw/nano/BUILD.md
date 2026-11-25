# Cue Mini Nano 装配说明

0.42" OLED（板载），72×40，199 PPI，主控 ESP32-C3 0.42 OLED 一体板。整体约 22.2 × 25.9 × 18.4 mm。

![预览](preview.png)

## 1. 买什么

| 物料 | 数量 | 淘宝搜索关键词 | 价格 | 来源 |
|---|---|---|---|---|
| ESP32-C3 0.42 寸 OLED 一体板（USB-C 款） | 1 | ESP32-C3 0.42寸 OLED 开发板 Type-C | ¥15–22（估） | 估计价，下单时为准 |
| 6×3mm 钕磁铁 | 2 | 钕铁硼 强磁 6x3mm | ¥1（估） | 估计价（20 颗一包） |

合计约 **¥16–23**（含估价）。不含 USB 数据线（有就不用买，没有约 ¥8）；PLA 外壳能免费打印，不计钱。

## 2. 先量再打印

外壳尺寸按卖家尺寸图画的（01Space ESP32-C3-0.42LCD（USB-C 款）文字规格 23.5×18；OLED 裸屏规格书；OLED 在板上的位置无图纸）。东西到手后先用卡尺量这几项，和 `mini/variants.json` 里 `nano` 的 `case` 字段对一下，不一样就改了再重新生成：

- 一体板长宽厚（含 USB 口），确认是 USB-C 款
- OLED 可视区离板子前边（USB 对面那头）的距离

```powershell
D:\conda\envs\cad\python.exe D:\desk\hardware\h1\mini\hw\case.py --variant nano --preview
```

## 3. 打印什么

参数：PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好。

| 文件 | 怎么放 | 尺寸 mm | 用料 | 时长 |
|---|---|---|---|---|
| `shell.stl` | 侧放打印（左侧面贴床）：外形是侧面轮廓拉出来的，不用支撑；屏窗是一小段桥接 | 22.2 × 25.9 × 18.4 | 4.6 g | 12 分钟 |

时长和克数是体积 ÷ 5 mm³/s 估算，PLA 1.24 g/cm³；以切片软件为准。

## 4. 接线

一体板自带屏，不用接线。

## 5. 刷固件

第一次要装 PlatformIO（约 1 GB 下载），步骤见 [固件说明](../../firmware-cue/README.md)。之后每次：

```powershell
cd D:\desk\hardware\h1\mini\firmware-cue
D:\conda\miniconda3\python.exe -m platformio run -e nano -t upload --upload-port COM5
```

`COM5` 换成设备管理器里看到的端口号。

## 6. 组装

1. 先刷固件，插上电脑跑 `cue_mini.py run`，确认屏幕能亮。
2. 2 颗磁铁用 502 胶粘进底部的两个孔（可选）。
3. 一体板屏幕朝上，从外壳后面的开口滑进去，直到顶住前壁；USB 口留在开口里。
4. 插上 USB 线。松的话在托条上点一滴热熔胶。

## 7. 跑起来

```powershell
D:\conda\miniconda3\python.exe D:\desk\hardware\h1\mini\pc\cue_mini.py run --port COM5
```

电脑握手后自动认出这是哪款屏。AgentDeck 中枢开着时显示真实的 agent 会话；没开时放演示动画。
不想买硬件先看效果：`cue_mini.py sim --variant nano` 按实物大小在电脑上模拟。

## 8. 时间和风险

- 快递 2–4 天；打印约 12 分钟；焊接约 0 分钟；组装约 5 分钟；第一次装开发环境 30–60 分钟，之后刷一次固件约 2 分钟。
- 难度 1/5。主要风险：屏太小，只能显示最需要你的那一件事；一体板各家尺寸略有不同，外壳要按实物改。
- 屏幕颜色、偏移这类参数不对时，看 [固件说明的上板对照表](../../firmware-cue/README.md)。
