# 第二轮模块尺寸（缺图纸的零件），2026-11-25

机器可读版：`2026-11-25-module-dims-2.json`。单位 mm。

## 1. 1.51" 透明 OLED（高可信，来自 Waveshare 官方 STEP）

STEP 来源：https://files.waveshare.com/wiki/1.51inch%20Transparent%20OLED/1.51inch_Transparent_OLED_3D_file%20.zip ，用 cadquery 读出实体包围盒和平面。

| 项 | 实测（STEP） | 我们原来的猜测 | 判断 |
|---|---|---|---|
| 玻璃 | 42.04 x 27.22 x 1.25 | 42.04 x 27.22 x 1.25 | 对 |
| 透明有效区 | 35.05 x 15.32，左右各留 3.50 | 35.05 x 17.54 | 17.54 是含不透明点阵条的整块，透明区只有 15.32 |
| 有效区位置 | 透明区起点离 FPC 侧玻璃边 8.90，终点 24.22，离另一边 3.00 | 7.6（不透明条起点）；上一轮推算透明区 9.8 | 透明区起点比 9.8 少 0.9。若 2.19 的不透明条紧贴透明区，点阵起点约 6.71（推算，STEP 里没建这条），比 7.6 少 0.9 |
| FPC | 宽 12.5，长 36.0（玻璃边到尖端），居中，厚 0.3，尖端 4.5 长的补强厚 0.6 | 未知 | 新数据 |
| 玻璃 FPC 侧台阶 | 4.19 宽，厚度 0.85（比整块 1.25 薄） | 无 | 新数据 |
| 转接板 | 41.0 x 22.5 x 1.6 | 41.0 x 22.5 x 1.6 | 对 |
| 安装孔 | 4 个，孔径 3.0，距两条长边 2.5，孔距 20.5 x 17.5（离 7 脚排插那端 11.0 和 31.5） | 未知 | 新数据 |
| 7 脚 PH2.0 座 | 8.5 x 18.0，高出板面 5.6，贴短边（离板边 0.19），居中 | 未知 | 新数据 |
| FPC 座 | 4.5 x 16.1，高 2.0，在另一端，离板边 1.5，居中 | 未知 | 新数据 |

玻璃在 STEP 里是摊平摆的，不代表装配后的位置。

## 2. ESP32-S3 SuperMini（低可信，没找到图纸或实测）

| 项 | 找到的 | 说明 |
|---|---|---|
| PCB 长x宽 | 22.52 x 18（多数卖家）；23.5 x 18（espboards/CNX） | 两个数并存，23.5 可能含 USB-C 外壳，未证实 |
| PCB 厚 | 未找到 | Mischianti 写好板 1.0-1.2，便宜克隆约 0.8；Xirkit 的 1.6 是它自己 CAD 的假设 |
| 总高 | 4.32（Artofcircuits，不含排针）；Sharvi 写 7，含义不明 | 4.32 合理：PCB 约 1.0 + USB-C 约 3.3 |
| USB-C 伸出量、最高元件、孔位 | 未找到 | 我们的 22.52 x 18 x 1.0 和 1.6 伸出量无法证实也无法推翻 |
| 排针 | 2.54 间距，排距 15.24 | 来自社区 KiCad 封装 https://github.com/9veedz/esp32s3supermini ，但那个封装外形是 21.3 x 23.7，和这块板对不上，只能用排距 |

结论：必须用卡尺量一块实物。Printables/MakerWorld 页面抓不了（403），GitHub 上没有这块板的 STEP。

## 3. ESP32-C3 0.42" OLED 板（低-中可信）

| 项 | 找到的 | 与猜测的比较 |
|---|---|---|
| 版本 A（25 x 20.5，16 孔，排距 17.78） | https://learn.lonelybinary.com/manuals/c3oled/what-you-are-holding 写 25 x 20.5，USB-C 在一端，天线在另一端 | 我们的 18.0 x 23.5 是 01Space 那种，不是这版，两种板不要混 |
| 总厚 | iFuture 写 25.0 x 20.5 x 4.5（含 OLED，仅搜索摘要） | 4.5 只对 25 x 20.5 版有弱支持 |
| 版本 B（01Space，23.5 x 18，2.6 g） | https://www.cnx-software.com/2022/05/17/esp32-c3-0-42lcd-is-a-tiny-wifi-ble-iot-board-with-0-42-inch-display-qwiic-connector/ ；GitHub 只有原理图 PDF | 板厚、OLED 位置、USB-C 伸出量全部未找到 |
| OLED 玻璃 | 12.0 x 11.0 x 1.227，有效区 9.196 x 5.18 | 来自上一轮，没变 |

OLED 离板边 3.0 mm、USB-C 伸出量：未找到。

## 4. 四块 IPS 屏和 1.3" OLED 的厚度（lcdwiki 的屏规格书，高可信）

| 模块 | 面板厚度（玻璃+背光，规格书） | 原来的猜测（玻璃 1.5 + 胶 0.3） |
|---|---|---|
| 1.54" | 1.90 | 1.8，少 0.1 |
| 2.0" | 2.45 max | 1.8，少 0.65 |
| 1.3" 7 脚 | 1.5 max | 1.8，多 0.3 |
| 1.28" 圆 | 1.5 | 1.8（带胶），与上一轮图纸一致 |

来源：https://www.lcdwiki.com/res/MSP1541/TFT1541-SPEC_V1.0.pdf ，https://www.lcdwiki.com/res/MSP2008/QDTFT2009-SPEC_V1.0.pdf ，https://www.lcdwiki.com/res/MSP1308/TFT1301-SPEC.pdf ，https://www.lcdwiki.com/res/MSP1281/TFT1281-SPEC_V1.0.pdf

1.3" 额外确认（同一块屏的 DisplayModule 规格书 https://cdn.shopify.com/s/files/1/0264/7629/files/DM-TFT13-377_Datasheet.pdf 第 5 页图）：背光外形 26.16 x 29.22，LCD 玻璃 25.80，有效区 23.40，有效区距远离 FPC 那端 1.33（FPC 侧 4.49，与上一轮 dy=-1.58 一致）。所以玻璃宽 26.1 的推算是对的，应写 26.16。

这些是面板厚度，不含 PCB。PCB 厚度和背面元件高度：未找到，1.6 和 1.1 仍是假设。1.3" OLED 的厚度：未找到。
