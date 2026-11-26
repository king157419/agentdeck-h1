"""从 variants.json 和 case.py 生成的 case.json，写每款的装配说明 mini/hw/<id>/BUILD.md。

运行（先跑 case.py）：D:\\conda\\miniconda3\\python.exe mini/hw/docs.py
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIANTS = json.loads((HERE.parent / "variants.json").read_text(encoding="utf-8"))

ASSEMBLY = {
    "wedge": [
        "先不装壳：接好线、刷固件、跑 `cue_mini.py run`，确认屏幕能亮、画面正常。",
        "屏模块排针朝下，从壳里面把四个安装孔套进前壁上的四根定位柱，玻璃落进凹槽；定位柱头用烙铁轻轻烫平，或点胶固定。",
        "主控平放到底部两根垫条上，从后面的开口滑进去；USB-C 母座口朝后，对准后盖上的口（USB 口是基准点，板子的位置从口往里推）。",
        "底面的 4 个凹槽里贴 Ø6 的硅胶脚垫。",
        "把后盖嵌进后面的开口（USB 口套筒会把母座包住），从壳底面的 2 个沉头孔拧 2 颗 M2×8 自攻螺丝进后盖的螺丝座。",
    ],
    "pebble": [
        "先刷固件，插上电脑跑 `cue_mini.py run`，确认屏幕能亮。",
        "2 颗磁铁用 502 胶粘进底部的两个孔（可选）；底面 2 个凹槽里贴 Ø6 硅胶脚垫。",
        "一体板屏幕朝上，从外壳后面的开口顺着顶面方向滑进去，直到顶住前壁，躺在两条侧边托条上。",
        "把后盖按进后面的开口（USB 口对着板子的母座，套筒把母座包住），从壳底面的沉头孔拧 1 颗 M2×8 自攻螺丝进后盖的螺丝座。",
    ],
    "glass_stand": [
        "先不装壳：接好线、刷固件，确认透明屏能亮。排线很脆，全程别折。",
        "转接板架在底座里前后两条托条上；透明玻璃从底座顶上的窄缝插下去，排线从缝里穿进底座，接到转接板上。",
        "主控放到托盘的垫条上，USB 母座口对着托盘端壁上的口（USB 口是基准点，板子的位置从口往里推）。",
        "托盘连主控一起从底座底下推上去，端壁嵌进底座右端的开口；从托盘底面的 2 个沉头孔拧 2 颗 M2×8 自攻螺丝进左端内壁的螺丝柱。",
        "4 颗磁铁粘进托盘底面的孔（可选），4 个脚垫凹槽里贴 Ø6 硅胶脚垫。",
    ],
    "holo_cube": [
        "先刷固件跑起来。此时直接看屏幕，画面是左右反的——这是对的，透过棱镜看就正了。",
        "撕掉屏幕保护膜，屏幕朝上、排针朝后，从底座后面的开口滑进去贴到顶面下方，可视区对准方窗。",
        "主控放到托盘的垫条上，USB 母座口对着托盘端壁上的口（USB 口是基准点，板子的位置从口往里推）。",
        "托盘连主控一起从底座底下推上去，端壁嵌进后面的开口；从托盘底面的 2 个沉头孔拧 2 颗 M2×8 自攻螺丝进前端内壁的螺丝柱。",
        "棱镜放进顶上的方座。棱镜里的斜膜要让画面反射到正前方：放上去看一眼，不对就转 90° 再试。",
        "4 颗磁铁粘进托盘底面的孔（可选），2 个脚垫凹槽里贴 Ø6 硅胶脚垫。",
    ],
    "round_puck": [
        "先不装壳：接好线、刷固件，确认圆屏能亮。",
        "圆屏从表盘后面放进去，尾巴（排针那头）朝下插进底座，尾巴上两个孔套进定位柱，玻璃落进圆形凹槽。",
        "圆形后盖按进表盘后面压住屏；再把后盖后面那条顶盖（lid）从底座后端的开口顺着顶面往前推到顶住后盖，点胶固定。",
        "主控放到托盘的垫条上，USB 母座口对着托盘端壁上的口（USB 口是基准点，板子的位置从口往里推）。",
        "托盘连主控一起从底座底下推上去，端壁嵌进后面的开口；从托盘底面的 2 个沉头孔拧 2 颗 M2×8 自攻螺丝进侧壁内的螺丝柱。4 颗磁铁粘进托盘底面（可选），2 个脚垫凹槽里贴 Ø6 硅胶脚垫。",
    ],
}


def money(low, high):
    return f"¥{low:g}" if low == high else f"¥{low:g}–{high:g}"


def build_md(key, variant, case):
    timeline, price = variant["timeline"], variant["price"]
    lines = [
        f"# {variant['name']} 装配说明",
        "",
        f"{variant['display']}，{variant['width']}×{variant['height']}，{variant['ppi']:.0f} PPI，"
        f"主控 {variant['controller']}。整体约 {' × '.join(f'{v:g}' for v in case['overall_mm'])} mm。",
        "",
        "![预览](preview.png)",
        "",
        "## 1. 买什么",
        "",
        "| 物料 | 数量 | 淘宝搜索关键词 | 价格 | 来源 |",
        "|---|---|---|---|---|",
    ]
    for item in variant["bom"]:
        mark = "（估）" if item["estimate"] else ""
        lines.append(f"| {item['item']} | {item['qty']} | {item['keyword']} | "
                     f"{money(*item['price'])}{mark} | {item['source']} |")
    lines += ["", f"合计约 **{money(price['min'], price['max'])}**{'（含估价）' if price['estimate'] else ''}。"
              f"{price['note']}。", ""]

    lines += ["## 2. 先量再打印", "",
              "外壳尺寸按卖家尺寸图画的（" + (case.get("dims_source") or "常见模块的典型值") + "）。东西到手后先用卡尺量这几项，和 `mini/variants.json` 里"
              f" `{key}` 的 `case` 字段对一下，不一样就改了再重新生成：", ""]
    lines += [f"- {item}" for item in case["measure_first"]]
    lines += ["- 【最关键】USB-C 母座口比 PCB 板边多伸出多少（现在按 SuperMini 1.6、nano 一体板 1.0 估，"
              "改 `case.py` 里的 `BOARD[\"usb_out\"]` / `C3_USB_OUT`）：USB 口是基准点，板子位置、后盖里的套筒和板边槽都从它推出来，后盖槽能容 ±0.5"]
    lines += ["", "```powershell",
              f"D:\\conda\\envs\\cad\\python.exe D:\\desk\\hardware\\h1\\mini\\hw\\case.py --variant {key} --preview",
              "```", ""]

    lines += ["## 3. 打印什么", "", f"参数：{case['settings']}。", "",
              "| 文件 | 怎么放 | 尺寸 mm | 用料 | 时长 |", "|---|---|---|---|---|"]
    for part in case["parts"]:
        size = " × ".join(f"{v:g}" for v in part["size_mm"])
        lines.append(f"| `{part['file']}` | {part['orientation']} | {size} | {part['grams']:g} g | "
                     f"{part['print_h'] * 60:.0f} 分钟 |")
    lines += ["", f"时长和克数是{case['print_total']['method']}。", ""]

    lines += ["## 4. 接线", ""]
    pins = variant["wiring"]["pins"]
    if pins:
        lines += ["![接线图](wiring.svg)", "", "| 屏幕上的脚 | 接到 | 线色建议 |", "|---|---|---|"]
        for pin in pins:
            lines.append(f"| {pin['screen']} | {pin['board']} | <span style=\"color:{pin['color']}\">■</span> |")
        lines += ["", variant["wiring"]["note"], ""]
    else:
        lines += [variant["wiring"]["note"], ""]

    lines += ["## 5. 刷固件", "",
              "第一次要装 PlatformIO（约 1 GB 下载），步骤见 [固件说明](../../firmware-cue/README.md)。之后每次：",
              "", "```powershell", "cd D:\\desk\\hardware\\h1\\mini\\firmware-cue",
              f"D:\\conda\\miniconda3\\python.exe -m platformio run -e {key} -t upload --upload-port COM5",
              "```", "", "`COM5` 换成设备管理器里看到的端口号。", ""]

    lines += ["## 6. 组装", ""]
    lines += [f"{index}. {step}" for index, step in enumerate(ASSEMBLY[case["family"]], 1)]
    lines += ["", "## 7. 跑起来", "", "```powershell",
              "D:\\conda\\miniconda3\\python.exe D:\\desk\\hardware\\h1\\mini\\pc\\cue_mini.py run --port COM5",
              "```", "",
              "电脑握手后自动认出这是哪款屏。AgentDeck 中枢开着时显示真实的 agent 会话；没开时放演示动画。",
              "不想买硬件先看效果：`cue_mini.py sim --variant " + key + "` 按实物大小在电脑上模拟。", ""]

    lines += ["## 8. 时间和风险", "",
              f"- 快递 {timeline['shipping_days'][0]}–{timeline['shipping_days'][1]} 天；"
              f"打印约 {case['print_total']['hours'] * 60:.0f} 分钟；焊接约 {timeline['solder_min']} 分钟；"
              f"组装约 {timeline['assembly_min']} 分钟；第一次装开发环境 "
              f"{timeline['first_setup_min'][0]}–{timeline['first_setup_min'][1]} 分钟，之后刷一次固件约 "
              f"{timeline['flash_min']} 分钟。",
              f"- 难度 {timeline['difficulty']}/5。主要风险：{timeline['risk']}。",
              "- 屏幕颜色、偏移这类参数不对时，看 [固件说明的上板对照表](../../firmware-cue/README.md)。", ""]
    return "\n".join(lines)


def main():
    for key, variant in VARIANTS.items():
        case = json.loads((HERE / key / "case.json").read_text(encoding="utf-8"))
        (HERE / key / "BUILD.md").write_text(build_md(key, variant, case), encoding="utf-8")
        print(f"mini/hw/{key}/BUILD.md")


if __name__ == "__main__":
    main()
