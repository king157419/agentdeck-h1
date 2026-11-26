# Cue Mini：定价、成本、驱动与 OTA 调研（2026-11-26）

说明：每个数字后面带来源链接。标「【未核实】」的是没找到可靠来源，或来自我自己的估算/假设（会写明是估算）。搜索工具当天不稳定（多次 TLS 断开），所以可比产品和快递部分不全，见各节末尾。

---

## 1. 物料（BOM）单价，人民币，数量 1–10

淘宝列表页是「一逛」聚合页，价格是页面抓取时的挂牌价，会随店铺变动。

| 零件 | 价格 | 来源 |
|---|---|---|
| ESP32-C3 SuperMini | 5.5 – 8.6 元（挂牌价区间，另有 7、7.08、7.5 元） | https://guangtao.taobao.com/topic-153400090 ，https://guangtao.taobao.com/topic-152302521 |
| ESP32-S3 SuperMini | 15.8 元 | https://guangtao.taobao.com/topic-153400090 |
| 0.96" 128x64 OLED（SSD1306 类） | 5.9 – 6.5 元 | https://www.taobao.com/list/product/spi%E6%98%BE%E7%A4%BA%E5%B1%8F.htm |
| 1.28" 圆形 GC9A01 240x240 | 12.8 元 | 同上 |
| 2.0" ST7789 240x320 IPS/TFT 裸屏 | 8.8 元（裸屏），2.4" 模块 15–16.3 元 | 同上 |
| 0.96–1.8" ST7735 彩屏 TFT | 12.08 元 | 同上 |
| 1.51" 透明 OLED 128x64（SSD1309） | 24.5 / 49.9 / 50.5 元；M5Stack Unit Glass2 官方二代 139 元；微雪 0.96" 透明带扩展板 39–40 元 | https://www.taobao.com/list/product/%E9%80%8F%E6%98%8Eoled%E9%A9%B1%E5%8A%A8.htm ，https://www.taobao.com/list/product/%E9%80%8F%E6%98%8E%E5%B1%8Foled.htm |
| 0.42" / 0.49" 微型 OLED | 【未核实】本次没搜到价格 | — |
| 1.3" / 1.69" ST7789 IPS 单品价 | 【未核实】只有上面 ST7735 混合挂牌价 | — |
| 亚克力 holo 棱镜 | 【未核实】 | — |
| USB-C 数据线 | 1.6 – 5.9 元（Type-C 数据线，含单片机开发板用的 1.6 元款） | https://mobile-phone.taobao.com/chanpin/d288ba68bd0c7ad0a08e06026d53f82d.html |
| M2 螺丝、杂件、包装盒/气泡袋 | 【未核实】我估 1.5–3 元杂件，2–5 元包装，纯估算 | — |

### 3D 打印

- 自有 FDM 打印机耗材：拓竹 PLA Lite 约 55 元/kg、PLA Basic 约 65 元/kg（京东参考价），折合 0.055–0.065 元/g；20 g 的件约 1.1–1.3 元。来源：https://dir.jd.com/guide/jd-geo-guide-tuo-zhu-pla-3d-da-yin-hao-cai-v1 。淘宝拓竹官方旗舰店同款页挂价 199 元/kg（疑似海外/含税版本，不作参考）：https://www.taobao.com/list/item/YzZYTi83RDUxck9NdFFPQldUK3FxUT09.htm
- 外发嘉立创三维猴/JLC3DP（SLA 树脂）：
  - X 树脂（盲盒树脂）0.25 元/g，仅限样品，2023-06 的公告，不保证现在还是这个价：https://www.jlc.com/portal/q7i40830.html
  - 9000R 白色树脂 2023 年促销价 0.38 元/g（原价 0.44），成品起订价 2 元：https://www.jlc.com/portal/q7i41242.html
  - 20 g 件按 0.25–0.44 元/g 算：5–8.8 元，不含运费。**这些是 2023 年的公告价，当前价需要到 https://www.jlc-3dp.cn 实时报价核对。**
- 外发的优势是表面比 FDM 细；缺点是要等 24–72 h，加运费，还要一次发一批才划算。

### 快递

- 顺丰官网只给了首重+续重规则，没有拿到具体价格表：https://www.sf-express.com/chn/sc/price-query 。中通价格没有搜到。
- 【未核实】本文计算里用的 5 元（中通小件）/ 12 元（顺丰）是我的假设，请以实际下单报价为准。

### 磁吸 / pogo 连接线

- 淘宝磁吸 Type-C 线/头价格从 2.99 元到 156 元不等，常见 5.98–29.9 元。来源：https://www.taobao.com/list/product/%E7%A3%81%E5%90%B8%E5%A4%B4%E5%85%85%E7%94%B5%E7%BA%BF%E5%BC%AF%E5%A4%B4.htm
- 其中标注 USB4/40Gbps 的磁吸转接头 10.9 元、29 元，说明有支持数据的款；但很多廉价磁吸头只有 2 针充电。具体哪款带数据线、能不能过 CDC 串口，**【未核实】，需要买样品实测**。

---

## 2. 可比产品价格

| 产品 | 价格 | 类型 | 来源 |
|---|---|---|---|
| Ulanzi TC001 像素时钟 | 官网 45.99 美元；亚马逊 41.99 美元（标价 49.25）；评测称原价 59.99、促销约 43 美元 | 工厂，兼容 AWTRIX | https://www.ulanzi.com/products/ulanzi-pixel-smart-clock-2882 ，https://www.amazon.com/ULANZI-TC001-Smart-Pixel-Clock/dp/B0CXX91TY5 ，https://blakadder.com/ulanzi-pixel-clock |
| GeekMagic SmallTV Ultra（1.54" 240x240，ESP8266） | 官网 20.78 美元；Pro 版速卖通约 25 欧元，普通版约 15 欧元（社区帖） | 工厂 | https://geekmagic.com/products/geekmagic-ultra-4 ，https://community.home-assistant.io/t/installing-esphome-on-geekmagic-smart-weather-clock-smalltv-pro/618029 |
| Divoom Pixoo-64 II | 官网 Black Friday 菲律宾比索 7,400（原 9,800）；美元价没抓到 | 工厂 | https://divoom.com |
| Divoom Ditoo-Pro | 同上，Black Friday 4,300 比索（原 6,400）；美元价没抓到 | 工厂 | https://divoom.com |
| Divoom Times Gate + Tiivoo-2 套装 | Black Friday 9,700 比索（原 14,800） | 工厂 | https://divoom.com |
| Divoom 官网运费提示 | 标准运费 15 美元（国际） | — | https://divoom.com/products/divoom-times-gate-ditoo-pro |
| BUSY Bar（Flipper Zero 团队，72x16 LED） | 2026 年初预购/Kickstarter，早鸟价存在，具体金额没抓到【未核实】 | 小厂商/开源硬件 | https://busy.app ，https://x.com/BusyFocusApp/status/2003538376360911222 |
| Clawdmeter（Claude Code 用量 ESP32 小屏） | 软件和固件免费开源，需自购 Waveshare 板（板价未查）；有 MakerWorld 免费外壳 | 开源 DIY，非成品 | https://github.com/HermannBjorgvin/Clawdmeter ，https://makerworld.com/en/models/3116911-clawdmeter-case-desk-buddy-for-claude-code |
| Etsy 手作桌面机器人宠物（ESP32 + OLED + 3D 打印） | 巴西站 154.24 – 234.43 雷亚尔（含免运费），未换算 | 手工/独立 | https://www.etsy.com/market/robot_desk_pet |
| 淘宝 ESP32 开发板类（小智 AI 等） | 26.9 – 115 元不等 | 工厂散件 | https://guangtao.taobao.com/topic-152302521 |

【未核实】没找到：淘宝/小红书上专门的「Claude Code 状态屏」成品挂牌价、Tindie 上的同类商品价格、Stream Deck 类价格、Tamagotchi 类 ESP32 成品价格。以上能确认的可比品只有 7–8 个，不够再补一轮。

读法：工厂成品像素屏在 20–46 美元之间（GeekMagic 最低，Ulanzi 约在它的两倍），这是用户对「一个会亮的小屏」的价格锚点；Cue Mini 如果卖「情绪价值」，需要比 GeekMagic 贵但不超过 Ulanzi/Divoom 整机价太多才好卖，所以下面我给的区间是 79–299 元。这是推论，不是来源数据。

---

## 3. 纯手工（无工厂）每台利润测算

### 3.1 平台费（有来源）

- 淘宝个人店：按成交额 0.6%，每笔最高 60 元。来源：https://www.donews.com/article/detail/8502/100187.html
- 闲鱼：2024-09 起全体卖家 0.6% 基础软件服务费、每笔封顶 60 元；**2026-04-18 起鱼小铺专业卖家统一 1.6%，且取消 60 元封顶**；计费基数含运费。来源：https://www.donews.com/article/detail/8502/100187.html ，https://mp.ofweek.com/ce/a156714212657 。普通个人账号（非鱼小铺）是否仍是 0.6%，这两篇没有明说，【按文意推断，未核实】。
- 下面的利润表按淘宝 0.6% 算，如果走鱼小铺 1.6% 每台多 0.8–3 元，影响不大。

### 3.2 假设（全部是估算，除标注有来源的单价）

- 单价取上表区间中值：C3 7 元、S3 15.8 元、0.96 OLED 6.5 元、2.0 IPS 13 元、1.28 圆屏 12.8 元、1.51 透明 OLED 50 元。
- 耗材：自有打印 PLA 0.065 元/g，另加 15% 失败/废料补偿。
- 线材 3 元、杂件 1.5–3 元、包装 3–5 元（估算）。
- 快递 5–6 元（估算，运费未核实）。
- 劳动时间（估算）：打印 1–3 h 但基本无人看守，只算上下料 5–10 min；装配+焊接+刷机+质检 25–45 min；打包 10 min。
- 暂不含：打印机折旧、客服时间、售后换新、广告/平台推广费。

### 3.3 三档产品

| | 入门（OLED 小屏） | 中档（2.0" IPS） | 高档 A（透明 OLED+棱镜） | 高档 B（圆屏 GC9A01） |
|---|---|---|---|---|
| 主控 | C3 7 | C3 7 | C3 7 | C3 7 |
| 屏幕 | 0.96 OLED 6.5 | 2.0 IPS 13 | 1.51 透明 OLED 50 | 1.28 圆屏 12.8 |
| 棱镜/其他 | — | — | 亚克力棱镜 8（估） | — |
| 外壳耗材（含 15% 损耗） | 0.9 | 1.5 | 1.8 | 1.5 |
| 线材 | 3 | 3 | 3 | 3 |
| 螺丝杂件 | 1.5 | 2 | 3 | 2 |
| 包装 | 3 | 4 | 5 | 4 |
| **物料+包装小计** | **21.9** | **30.5** | **77.8** | **30.3** |
| 快递 | 5 | 6 | 6 | 6 |
| 平台费（0.6%） | 0.5 | 0.9 | 1.8 | 1.0 |
| **每台总成本（不含人工）** | **27.4** | **37.4** | **85.6** | **37.3** |
| 建议售价 | 79 | 149 | 299 | 169 |
| **不含人工利润** | **51.6** | **111.6** | **213.4** | **131.7** |
| **毛利率（不含人工）** | **65%** | **75%** | **71%** | **78%** |
| 人工时间（估） | 40 min | 45 min | 60 min | 45 min |
| 人工 30 元/h | 20 | 22.5 | 30 | 22.5 |
| 人工 50 元/h | 33.3 | 37.5 | 50 | 37.5 |
| **含人工利润（30 元/h）** | **31.6** | **89.1** | **183.4** | **109.2** |
| **含人工利润（50 元/h）** | **18.3** | **74.1** | **163.4** | **94.2** |
| 含 50 元/h 后毛利率 | 23% | 50% | 55% | 56% |

建议价格区间（依据：GeekMagic 工厂价约 20 美元、Ulanzi 约 42–46 美元、Etsy 手作桌面宠物 154–234 雷亚尔，见第 2 节）：

- 入门 69–99 元：比 GeekMagic 成品贵得有限，靠外壳和角色卖。
- 中档 129–179 元。
- 高档 239–359 元：透明 OLED 单屏就要 25–50 元，卖点是「看起来像全息」，价格需要用图和视频撑住。

关键观察（推论）：入门款含人工后每台只剩 18–32 元，卖不动或售后多就亏；中高档才有利润空间。如果只想卖几十台，利润总额小，主要成本是时间。高档透明 OLED 的物料占比大，库存风险也大，建议先预售后采购。

---

## 4. 驱动与连接

### 4a. ESP32-C3/S3 原生 USB Serial/JTAG（CDC-ACM）

- Windows 10 及以上：联网时驱动会自动安装；Windows 7/8 需要手动装；Linux 和 macOS 不用手动装驱动。来源（Espressif）：https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_overview/usb_serial_jtag.html
- Windows 自带的 usbser.sys 对 CDC 类（class 02 / subclass 02）设备会自动加载，不用写 INF：https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/usb-driver-installation-based-on-compatible-ids 。注意：ESP32 的 USB Serial/JTAG 在 Windows 上走 Espressif 自己的 INF（即上面「联网自动安装」那一条），这点两个来源描述不同，**我没有直接实测在断网的 Windows 11 上是否能出 COM 口，【未核实】**。
- 端口名：Windows 是 COM 口，macOS 是 /dev/cu.*，Linux 是 /dev/ttyACM*。来源：https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-guides/usb-serial-jtag-console.html
- 首次下载需要手动进下载模式：按住 BOOT，再按一下 RESET，松开 BOOT：https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/get-started/establish-serial-connection.html

### 4b. CH340 / CP2102 板

- 这类带 USB 转串口芯片的板子，Windows/macOS 需要厂家驱动（WCH 官方有驱动）。macOS 11 以上要在「系统设置 → 驱动扩展」里手动打开 CH34xVCPDriver，步骤较多：https://learn.adafruit.com/how-to-install-drivers-for-wch-usb-to-serial-chips-ch9102f-ch9102/mac-driver-installation 。较新的 Windows 会自动装，部分 macOS 版本自带，但不能保证（第三方说法：https://sparks.gogo.co.nz/ch340.html ，原文也是「先试试不装」）。
- 结论：ESP32-C3/S3 SuperMini 走原生 USB，**对用户来说比 CH340/CP2102 板省事**，选主控时优先选这类。

### 4c. 浏览器直连（无安装）

- Web Serial 支持：桌面 Chrome 89+、Edge 89+、Opera 76+；Safari 与稳定版 Firefox 不支持（Firefox Nightly 有受扩展限制的版本）；Chrome Android 148 beta 于 2026-04 加入支持。来源：https://www.testmuai.com/web-technologies/web-serial-safari
- Espressif 的 esptool-js：Chrome/Edge 89+ 可用，Android 版 Chrome 通过 polyfill：https://github.com/espressif/esptool-js
- ESP Web Tools 官方页说支持 Firefox/Chrome/Edge/Android Chrome、不支持 iOS，要求站点 HTTPS，并可通过 Improv Wi-Fi 配网：https://esphome.github.io/esp-web-tools/ 。这和上一条「Firefox 不支持 Web Serial」有出入，可能是页面没更新或靠扩展，**【未核实，以 Chrome/Edge 为准】**。
- 结论：用户用 Chrome/Edge 打开一个 HTTPS 网页就能刷机和发状态，无需装软件；Mac 上用 Safari 的用户和 iPhone/iPad 用户不行。

### 4d. 免驱替代方案

- USB HID 或 WinUSB/WebUSB 都是 Windows 自带驱动（HID）或不需要驱动（WinUSB 需要 Microsoft OS 描述符，免 INF），不依赖 Web Serial。我没有逐条找 Microsoft 页面，**【未核实，来源待补】**。注意：ESP32-C3 只支持 CDC 和 JTAG（Espressif 文档："The ESP32-C3 supports only USB CDC and JTAG"）；若要做自定义 HID/设备类，需要用 ESP32-S3（有 USB OTG）。来源：https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/get-started/establish-serial-connection.html
- 另一个参照：Clawdmeter 用 BLE 把板子枚举成「蓝牙键盘」，按钮发键值，状态靠蓝牙推送（需桌面端 App）：https://github.com/HermannBjorgvin/Clawdmeter

---

## 5. OTA 方案对比

| 方案 | 用户操作 | 要 Wi-Fi 凭据吗 | 变砖风险 | 典型产品 |
|---|---|---|---|---|
| ESP-IDF/Arduino OTA（Wi-Fi，双 app 分区+回滚） | 设备联网，网页上传或自动拉取新固件；用户只点「更新」 | 要，设备得先连上 Wi-Fi | 低：写入非当前分区，校验后才切换；断电不影响旧固件；启用回滚后新固件起不来会退回旧版。Bootloader/分区表不在保护范围，更新它们断电可能变砖 | 智能家居类（ESPHome 设备等） |
| ESP Web Tools / esptool-js（网页 Web Serial 刷机） | 用 Chrome/Edge 打开网页，点按钮选串口 | 不要（可选 Improv 配网） | 低到中：下载模式总能恢复，除非误擦 bootloader；C3 首次可能要手动进下载模式 | ESPHome、各种开源固件的「在线安装」页 |
| PC 伴侣 App + esptool 经 USB | 装一个桌面 App，点更新；App 调 esptool 写入 | 不要 | 低到中，同上；需处理串口占用、驱动 | Clawdmeter 的桌面 App 流程就是「连接板子 → 安装固件」 |
| MicroPython + mpremote 更新文件 | 命令行 `mpremote cp` 拷贝 .py，SHA256 相同则跳过 | 不要 | 很低：只改脚本，不动固件本体；改坏 main.py 可以重进 REPL 恢复 | 开发者向 |

来源：
- ESP-IDF OTA 文档（双分区、回滚、bootloader 与分区表不受保护）：https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/system/ota.html
- Arduino-ESP32 OTA Web Update（需同一网络，示例默认账号 admin/admin，**示例用的默认口令上线前必须改**）：https://docs.espressif.com/projects/arduino-esp32/en/latest/ota_web_update.html
- esptool-js：https://github.com/espressif/esptool-js
- ESP Web Tools：https://esphome.github.io/esp-web-tools/
- mpremote：https://docs.micropython.org/en/latest/reference/mpremote.html
- Clawdmeter 流程：https://github.com/HermannBjorgvin/Clawdmeter

建议（推论）：手工小批量卖给朋友，首选「网页 Web Serial 刷机」+ 保留 USB 线；设备出问题时用户自己重刷即可，不依赖 Wi-Fi 凭据。Wi-Fi OTA 作为第二阶段，需要双分区和回滚。

---

## 6. 无线与供电

### 6a. BLE vs Wi-Fi vs USB

- USB：最简单，状态数据走串口，设备同时供电，不涉及电池。
- Wi-Fi：设备要配网，需要 PC 端有服务，Wi-Fi 发射峰值电流大（ESP32 Wi-Fi 发射约 240 mA、接收 95–100 mA，JLCPCB 汇总：https://jlcpcb.com/blog/esp32-power-consumption-explained ）。
- BLE：配对一次后可以无线推送；但 ESP32-C3 的 BLE 功耗并不低。

### 6b. ESP32-C3 BLE 电流（有来源）

- rob dobson 实测（ESP32-C3）：BLE 广播且不开 modem sleep 平均 97.2 mA、峰值 224 mA；开 modem sleep 平均 42.2 mA；1 秒广播间隔 35.0 mA；已连接约 40.65 mA（峰值 231 mA）；CPU 轻睡眠 0.35 mA：https://robdobson.com/2023/11/investigating-esp32-c3-power-management
- Qoitech 实测（XIAO ESP32-C3）：modem-sleep 17.0 mA、light-sleep 193 µA、deep-sleep 41.6 µA；Espressif 数据手册值：modem-sleep 16 mA、light-sleep 130 µA、deep-sleep 5 µA：https://www.qoitech.com/blog/esp32-s3-c3-c6-sleep-power-consumption
- Hubble Network 估算：BLE 广播间隔 1 s、带轻睡眠平均约 0.5–1.5 mA；100 ms 约 3–8 mA：https://hubble.com/community/guides/esp32-power-consumption-in-ble-mode-what-to-expect-from-advertising-scanning-and-connected-states 。这是一篇社区指南，不是 Espressif 数据。
- 屏幕还要耗电：Cue Mini 要持续亮屏显示动画，OLED/IPS 加上 ESP32 常开，估算 30–80 mA，**【未核实，需要实测】**。

结论（推论）：状态屏要常亮、要定期刷新画面，电流在几十 mA，电池做不到「几周续航」。如果加电池（如 500 mAh），按 40 mA 估算大约 12 小时量级，仅适合「拿起来带走」，不适合桌面常驻。因此：产品以 USB 供电为主，不建议第一版带电池；Clawdmeter 也只把电池列为可选项（https://www.hackster.io/news/keep-tabs-on-claude-with-the-cute-animated-clawdmeter-744383d44094 ）。

### 6c. 磁吸 USB-C / pogo

- 淘宝磁吸 Type-C 线和转接头价格 2.99–156 元，常见 6–30 元（见第 1 节来源）。
- 用户反馈里有说「抗拉不抗弯，弯折容易掉」：https://www.taobao.com/list/product/top-rated/usb%E7%A3%81%E5%90%B8%E5%85%85%E7%94%B5%E7%BA%BF.htm
- 是否支持 USB 2.0 数据以及能否稳定做 CDC 串口刷机：**【未核实】**，买前问卖家并用样品验证。建议刷机仍用普通 USB-C 线，磁吸只做日常供电。

---

## 未核实清单

1. 0.42"/0.49" OLED、1.3"/1.69" IPS、亚克力棱镜的价格。
2. 中通/顺丰具体运费（5/6/12 元为假设）。
3. Divoom 美元价、BUSY Bar 具体价格；淘宝/小红书上 Claude Code 主题成品价；Tindie/Stream Deck 类价格。
4. JLC3DP 当前树脂价（只有 2023 年公告）。
5. 闲鱼个人普通账号当前费率是否为 0.6%。
6. 免驱 HID/WinUSB 的 Microsoft 官方来源。
7. 磁吸线是否过数据；断网 Windows 11 下原生 USB 是否出 COM 口。
8. 所有劳动时间、杂件、包装成本均为我的估算。
