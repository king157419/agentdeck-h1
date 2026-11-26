"""Cue Mini 外壳：按 mini/variants.json 里每款的 case 字段生成可打印的 STL、STEP、网页预览数据和预览图。

运行（要用装了 CadQuery 的环境）：
    D:\\conda\\envs\\cad\\python.exe mini/hw/case.py --all
    D:\\conda\\envs\\cad\\python.exe mini/hw/case.py --variant plus

尺寸来源（2026-11-25 查的图纸，详见 research/history/2026-11-25-module-dims.md）：
  方屏 / 竖屏 / 1.3 寸 7 针屏 / 圆屏 = lcdwiki 中景园 MSP1541 / MSP2008 / 1.3inch IPS / MSP1281 的尺寸图；
  1.3 寸 OLED = Pololu 3760 同款板的尺寸图；透明屏 = 文字规格 + 推算；SuperMini 和 C3 一体板 = 卖家文字规格。
收到实物后用卡尺量一遍，改 variants.json 里该款的 case 字段，再跑一遍。
坐标：X 向右，Y 向后（观看者在 -Y 一侧），Z 向上，单位 mm。
屏模块的局部坐标（和图纸一致）：原点在 PCB 中心、玻璃正面那一层，x 向右，y 背离排针，z 朝观看者。
"""

import argparse
import json
import math
from pathlib import Path

import cadquery as cq
from cadquery.selectors import NearestToPointSelector as near

HERE = Path(__file__).resolve().parent
VARIANTS_PATH = HERE.parent / "variants.json"

WALL = 1.8          # 壁厚
CLR = 0.3           # 配合间隙
LIP = 0.8           # 前壁里面给屏玻璃留的凹槽深度：玻璃正面离外表面 WALL - LIP = 1.0mm
PLA_DENSITY = 1.24  # g/cm³
FLOW_MM3_S = 5.0    # 估算打印时长用的平均挤出速度（含空走），普通 FDM、0.2mm 层高的保守值
# ESP32-S3 SuperMini：卖家规格 22.52×18，板厚 1.0。
# usb_out = USB-C 母座口比板边多伸出的长度，目前是按示意图推算的估计值（1.6），【收到实物后必须用卡尺量】。
# 它是全部 6 款里唯一决定“主控板离 USB 口多远”的常数；USB 口是基准点，板子的位置都从口往里推，
# 所以只改这一个数再重新生成即可。后盖内侧留了 PCB_POCKET 深的槽，容得下它偏差 ±0.5。
BOARD = {"w": 18.0, "l": 22.52, "pcb": 1.0, "parts": 3.26, "usb_out": 1.6}
C3_USB_OUT = 1.0                 # 同上：nano 的 ESP32-C3 一体板，母座伸出板边的长度（估计，必须实测）
USB_SHELL = (8.94, 3.26, 7.35)   # USB-C 母座外壳：宽、高、长（标准件）
# 手机式 USB-C 口：壁上开口 9.45×3.8（母座外形每边 +0.255），开口底边和母座底面（= PCB 顶面）齐平，
# 免得从缝里看到 PCB 板边；上面两个角是全圆头（r≈h/2），下面两个角 r=1.5（正好贴住母座 r=1.25 的底角）；外沿倒 0.35 的角。
# 母座口只退进外表面 0.3（标准线头插得到底，线头外壳留在壳外）。
USB_OPEN = (9.45, 3.8)
USB_DZ = 0.27                    # 开口中心比母座轴线高多少（开口顶边比母座顶面高 0.54）
USB_RECESS = 0.3
USB_CHAMFER = 0.35
COLLAR = {"wall": 1.0, "len": 3.0, "clr": 0.1}   # 内侧套筒：壁厚 1.0，从内壁面往里 3.0，贴着母座（每边留 0.1）
PCB_POCKET = 1.0                 # 后盖内侧给 PCB 板边留的槽深（板边伸进来也不顶盖子）
MAGNET = (6.2, 3.2)              # 6×3mm 磁铁槽：直径、深度
SCREW = {"hole": 2.3, "head": 4.4, "head_depth": 1.1, "pilot": 1.7, "pilot_depth": 4.5}   # M2 自攻螺丝，沉头从底面拧
FOOT = (6.0, 0.5)                # 硅胶脚垫凹槽：直径、深度

# 内部零件的材质：网页 3D 用颜色和不透明度，Blender 按名字换成真实材质。
MATERIALS = {
    "pcb_blue": ("#1B3F8F", 1.0), "pcb_black": ("#17191C", 1.0), "lcd_glass": ("#0B0C0E", 1.0),
    "oled_glass": ("#BFE7F5", 0.25), "chip": ("#1A1A1C", 1.0), "metal": ("#B8BCC2", 1.0),
    "gold": ("#C9A04A", 1.0), "fpc": ("#C87A1E", 1.0), "prism": ("#D9F2FA", 0.22),
}


# ---------- 小工具 ----------

def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def cyl_z(x, y, z0, z1, d):
    return cq.Workplane("XY").workplane(offset=z0).center(x, y).circle(d / 2).extrude(z1 - z0)


def rrect(w, h, r, z0, z1):
    """圆角矩形板，中心在原点。"""
    return (cq.Workplane("XY").workplane(offset=z0).sketch().rect(w, h).vertices().fillet(r)
            .finalize().extrude(z1 - z0))


def union_all(solids):
    result = None
    for solid in solids:
        if solid is not None:
            result = solid if result is None else result.union(solid)
    return result


def place(wp, origin, xdir, normal):
    """把局部坐标里画好的零件搬到 origin，局部 x → xdir，局部 z → normal。"""
    location = cq.Location(cq.Plane(origin=origin, xDir=xdir, normal=normal))
    return cq.Workplane("XY").add(wp.val().moved(location))


def plane_cut(origin, normal, width, height, depth, xdir=(1, 0, 0), rounded=0.0, circle=False):
    """在任意平面上画矩形 / 圆角矩形 / 圆，沿法线反方向（往里）拉伸 depth，返回实体。"""
    workplane = cq.Workplane(cq.Plane(origin=origin, xDir=xdir, normal=normal))
    if circle:
        return workplane.circle(width / 2).extrude(-depth)
    if rounded:
        sketch = cq.Sketch().rect(width, height).vertices().fillet(rounded)
        return workplane.placeSketch(sketch).extrude(-depth)
    return workplane.rect(width, height).extrude(-depth)


def bevel_window(origin, normal, width, height, depth, chamfer=0.6, xdir=(1, 0, 0), circle=False):
    """屏窗：从屏玻璃正面直通到外表面，外口再倒 45° 角。origin 在外表面上，normal 朝外。"""
    o, n = cq.Vector(origin), cq.Vector(normal).normalized()
    straight = plane_cut((o - n * (chamfer - 0.01)).toTuple(), n.toTuple(), width, height, depth - chamfer + 0.3,
                         xdir=xdir, circle=circle)
    workplane = cq.Workplane(cq.Plane(origin=(o - n * chamfer).toTuple(), xDir=xdir, normal=n.toTuple()))
    grow = 2 * (chamfer + 0.3)
    if circle:
        cone = workplane.circle(width / 2).workplane(offset=chamfer + 0.3).circle((width + grow) / 2).loft()
    else:
        cone = workplane.rect(width, height).workplane(offset=chamfer + 0.3).rect(width + grow, height + grow).loft()
    return straight.union(cone)


def magnets_from_bottom(solid, points):
    for x, y in points:
        solid = solid.cut(cq.Workplane("XY").center(x, y).circle(MAGNET[0] / 2).extrude(MAGNET[1]))
    return solid


def rails(x_center, y0, y1, z0, along="y"):
    """主控板下面两根垫条（板子悬空 1.5mm，背面焊点不碰底）。"""
    half = BOARD["w"] / 2 - 1
    if along == "y":
        return (box(x_center - half - 1, x_center - half + 1, y0, y1, z0, z0 + 1.5)
                .union(box(x_center + half - 1, x_center + half + 1, y0, y1, z0, z0 + 1.5)))
    return (box(y0, y1, x_center - half - 1, x_center - half + 1, z0, z0 + 1.5)
            .union(box(y0, y1, x_center + half - 1, x_center + half + 1, z0, z0 + 1.5)))


def rotate_x(point, degrees):
    a = math.radians(degrees)
    x, y, z = point
    return (x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a))


def stadium(w, h, r=None):
    """两头全圆的口（USB-C 外形）。"""
    return cq.Sketch().rect(w, h).vertices().fillet(r if r else h / 2 - 0.01)


def port_shape(w, h):
    """壁上开口的外形：上面两角全圆头，下面两角 r=1.5。"""
    return cq.Sketch().rect(w, h).vertices(">Y").fillet(h / 2 - 0.01).reset().vertices("<Y").fillet(1.5)


def _frame(origin, out, up):
    o, n, u = cq.Vector(origin), cq.Vector(out).normalized(), cq.Vector(up).normalized()
    return o, n, u, u.cross(n)   # 局部 x = up × out，局部 y = up，局部 z = out


def usb_cutter(origin, out, up, depth):
    """壁上的 USB-C 开口（要从壁零件里减掉）。origin = 母座轴线在外表面上的点，out = 朝外，up = 板子朝上。
    开口 9.45×3.8 全圆头，开口中心比母座轴线高 USB_DZ（底边和 PCB 顶面齐平），外沿 45° 倒角。"""
    o, n, u, x = _frame(origin, out, up)
    c = o + u * USB_DZ
    w, h = USB_OPEN
    e = USB_CHAMFER + 0.05
    plane = cq.Plane(origin=(c + n * 0.5).toTuple(), xDir=x.toTuple(), normal=n.toTuple())
    straight = cq.Workplane(plane).placeSketch(port_shape(w, h)).extrude(-(0.5 + depth))
    plane2 = cq.Plane(origin=(c + n * 0.05).toTuple(), xDir=x.toTuple(), normal=n.toTuple())
    cone = (cq.Workplane(plane2).placeSketch(port_shape(w + 2 * e, h + 2 * e),
                                             port_shape(w, h).moved(cq.Location(cq.Vector(0, 0, -e)))).loft())
    return straight.union(cone)


def usb_collar(origin, out, up, wall, cuts=()):
    """内侧套筒：从壁内面往里 3mm，壁厚 1.0，内腔只比母座大 0.1，所以从口里看不到壳里面。
    套筒底部被 cuts 里的实体（PCB 顶面以下）切掉，由 PCB 自己当底；母座在套筒里可以前后滑 ±0.5。"""
    o, n, u, x = _frame(origin, out, up)
    iw, ih = USB_SHELL[0] + 2 * COLLAR["clr"], USB_SHELL[1] + 2 * COLLAR["clr"]
    plane = cq.Plane(origin=(o - n * (wall - 0.2)).toTuple(), xDir=x.toTuple(), normal=n.toTuple())
    tube = (cq.Workplane(plane).placeSketch(stadium(iw + 2 * COLLAR["wall"], ih + 2 * COLLAR["wall"]))
            .extrude(-(COLLAR["len"] + 0.2)))
    cavity = (cq.Workplane(plane).workplane(offset=0.3).placeSketch(stadium(iw, ih, 1.35))
              .extrude(-(COLLAR["len"] + 1.0)))
    tube = tube.cut(cavity)
    for solid in cuts:
        tube = tube.cut(solid)
    return tube


def usb_pocket(origin, out, up, wall):
    """后盖内侧、母座下面的浅槽：PCB 板边（USB 口比板边伸出的长度有误差时）可以伸进来一点。"""
    o, n, u, x = _frame(origin, out, up)
    plane = cq.Plane(origin=(o - n * (wall - PCB_POCKET)).toTuple(), xDir=x.toTuple(), normal=n.toTuple())
    return (cq.Workplane(plane).center(0, -USB_SHELL[1] / 2 - 1.5).rect(BOARD["w"] + 0.6, 3.0)
            .extrude(-(PCB_POCKET + 0.5)))


def half_space(origin, normal, size=200.0):
    """origin 处、法线朝 normal 的一侧的大块实体（用来切掉“某个平面以下”的部分）。"""
    return cq.Workplane(cq.Plane(origin=origin, normal=normal)).rect(size, size).extrude(size / 2)


def screw_hole(solid, x, y, thick):
    """底面沉头螺丝孔（从 z=0 往上）。"""
    cone = cq.Workplane("XY").add(cq.Solid.makeCone(SCREW["head"] / 2 + 0.01, SCREW["hole"] / 2, SCREW["head_depth"] + 0.01,
                                                    cq.Vector(x, y, -0.01), cq.Vector(0, 0, 1)))
    return solid.cut(cone).cut(cyl_z(x, y, -0.5, thick + 0.5, SCREW["hole"]))


def screw_post(x, y, z0, z1, wall_dir=None, r=2.5):
    """挂在内壁上的螺丝柱：圆柱 + 通到墙的筋，底面开 M2 自攻螺丝的引孔。wall_dir = 墙的方向 (dx, dy)，距离 = 柱心到墙 + 0.3。"""
    post = cyl_z(x, y, z0, z1, 2 * r)
    if wall_dir:
        wx, wy = wall_dir
        post = post.union(box(min(x, x + wx), max(x, x + wx), y - r, y + r, z0, z1) if wy == 0
                          else box(x - r, x + r, min(y, y + wy), max(y, y + wy), z0, z1))
    return post.cut(cyl_z(x, y, z0 - 0.1, z0 + SCREW["pilot_depth"], SCREW["pilot"]))


def assert_apart(discs):
    """底面所有圆孔（磁铁、脚垫、螺丝沉头）之间至少留 0.5，免得互相咬穿。discs = [(x, y, 半径)]。"""
    for i, (x1, y1, r1) in enumerate(discs):
        for x2, y2, r2 in discs[i + 1:]:
            if math.hypot(x1 - x2, y1 - y2) < r1 + r2 + 0.5:
                raise ValueError(f"底面圆孔挤在一起：({x1:.1f},{y1:.1f}) 和 ({x2:.1f},{y2:.1f})")


def feet_recess(solid, points):
    for x, y in points:
        solid = solid.cut(cyl_z(x, y, -0.1, FOOT[1], FOOT[0]))
    return solid


def chamfer_back(solid, direction, d=0.2):
    """给朝 direction 方向的那个面倒一圈小角（盖板和壳之间的分缝线）。"""
    try:
        return solid.faces(cq.selectors.DirectionMinMaxSelector(cq.Vector(direction), True)).edges().chamfer(d)
    except Exception:
        return solid


# ---------- 内部零件（局部坐标画好，再 place 到外壳里） ----------

def receptacle(x1, t):
    """USB-C 母座：金属外壳（空腔 6.2 深）+ 中间的舌片（并进外壳，算金属）。口在 x = x1，座底面在 PCB 顶面 t。"""
    sw, sh, sl = USB_SHELL
    shell = (cq.Workplane("YZ").workplane(offset=x1 - sl).center(0, t + sh / 2).sketch().rect(sw, sh)
             .vertices().fillet(1.25).finalize().extrude(sl))
    shell = shell.cut(cq.Workplane("YZ").workplane(offset=x1 - 6.2).center(0, t + sh / 2).sketch()
                      .rect(sw - 0.5, sh - 0.5).vertices().fillet(1.0).finalize().extrude(6.5))
    tongue = box(x1 - 6.3, x1 - 0.9, -3.3, 3.3, t + sh / 2 - 0.33, t + sh / 2 + 0.33)
    return shell.union(tongue)

def stack_of(c):
    """屏模块从玻璃正面到背面元件的各层厚度。图纸只有圆屏标了厚度（玻璃 1.5 + 胶 0.3 + PCB 1.6 + 元件 1.1），
    方屏按同一家的做法估。"""
    glass_t, tape_t = c.get("glass_t", 1.5), c.get("tape_t", 0.3)
    pcb_t, parts_t = c.get("pcb_t", 1.6), c.get("parts_t", 1.1)
    return glass_t, tape_t, pcb_t, parts_t, glass_t + tape_t + pcb_t + parts_t


def header_pads(n, y, z0, z1, pitch=2.54):
    return union_all(cq.Workplane("XY").workplane(offset=z0).center((i - (n - 1) / 2) * pitch, y)
                     .circle(0.85).circle(0.45).extrude(z1 - z0) for i in range(n))


def rect_module(c):
    """方形 / 长方形屏模块：蓝色 PCB（四角倒角、四个安装孔、一排排针焊盘）+ 玻璃 + 排线 + 背面元件。"""
    pw, ph = c["module_pcb"]
    gw, gh = c["module_glass"]
    gdy = c.get("glass_offset", 0.0)
    glass_t, tape_t, pcb_t, parts_t, _ = stack_of(c)
    z1 = -(glass_t + tape_t)
    z0 = z1 - pcb_t
    pcb = (cq.Workplane("XY").workplane(offset=z0).sketch().rect(pw, ph).vertices().chamfer(1.0)
           .finalize().extrude(pcb_t))
    holes = c.get("holes")
    if holes:
        sx, sy = holes["spacing"]
        for x in (-sx / 2, sx / 2):
            for y in (-sy / 2, sy / 2):
                pcb = pcb.cut(cyl_z(x, y, z0 - 1, z1 + 1, holes["d"]))
    n = c.get("header_pins", 8)
    y_pin = -ph / 2 + 1.5
    for i in range(n):
        pcb = pcb.cut(cyl_z((i - (n - 1) / 2) * 2.54, y_pin, z0 - 1, z1 + 1, 0.9))
    pads = header_pads(n, y_pin, z0 - 0.03, z1 + 0.03)
    glass = box(-gw / 2, gw / 2, gdy - gh / 2, gdy + gh / 2, -glass_t, 0)
    # 排线从玻璃宽边（背离排针那头）出来，压在 PCB 正面焊盘上。
    fw = min(gw * 0.45, 12.0)
    y_edge = gdy + gh / 2
    fpc = box(-fw / 2, fw / 2, y_edge - 0.5, min(y_edge + 2.4, ph / 2 - 0.6), z1, z1 + 0.12)
    parts = union_all([box(-7, -3, -ph / 2 + 4.5, -ph / 2 + 7.5, z0 - parts_t, z0),
                       box(2, 4.5, -ph / 2 + 4.5, -ph / 2 + 6.5, z0 - 0.9, z0),
                       box(5.5, 7.0, -ph / 2 + 4.5, -ph / 2 + 5.3, z0 - 0.5, z0)])
    return [("module_glass", glass, c.get("glass_material", "lcd_glass")), ("module_pcb", pcb, "pcb_blue"),
            ("module_pads", pads, "gold"), ("module_fpc", fpc, "fpc"), ("module_parts", parts, "chip")]


def round_module(c):
    """圆屏 MSP1281：圆 PCB（Ø38.03）下面带一条 23 宽的尾巴，排针在尾巴底边；玻璃 Ø35.6 和 PCB 圆同心。"""
    r = c["module_pcb_d"] / 2
    tw, th = c["tail"]
    bottom = -(c["module_len"] - r)
    glass_t, tape_t, pcb_t, parts_t, _ = stack_of(c)
    z1 = -(glass_t + tape_t)
    z0 = z1 - pcb_t
    pcb = cyl_z(0, 0, z0, z1, 2 * r).union(box(-tw / 2, tw / 2, bottom, bottom + th, z0, z1))
    hx, hy = c["holes"]["spacing_x"] / 2, bottom + c["holes"]["from_bottom"]
    for x in (-hx, hx):
        pcb = pcb.cut(cyl_z(x, hy, z0 - 1, z1 + 1, c["holes"]["d"]))
    n = c.get("header_pins", 8)
    y_pin = bottom + 1.47
    for i in range(n):
        pcb = pcb.cut(cyl_z((i - (n - 1) / 2) * 2.54, y_pin, z0 - 1, z1 + 1, 0.9))
    pads = header_pads(n, y_pin, z0 - 0.03, z1 + 0.03)
    gr = c["glass_d"] / 2
    tab_w = 12.0
    glass = cyl_z(0, 0, -glass_t, 0, 2 * gr).union(box(-tab_w / 2, tab_w / 2, -gr - 2.5, -gr + 1, -glass_t, 0))
    fpc = box(-4.5, 4.5, -gr - 3.5, -gr - 2.0, z1, z1 + 0.12)
    parts = union_all([box(-6, -2, bottom + 4.0, bottom + 7.5, z0 - parts_t, z0),
                       box(2, 5, bottom + 4.0, bottom + 6.0, z0 - 0.9, z0)])
    return [("module_glass", glass, "lcd_glass"), ("module_pcb", pcb, "pcb_blue"), ("module_pads", pads, "gold"),
            ("module_fpc", fpc, "fpc"), ("module_parts", parts, "chip")]


def supermini():
    """ESP32-S3 SuperMini（局部坐标：原点在 PCB 底面中心，x 沿长边、USB 口朝 +x，z 朝元件面）。"""
    l, w, t = BOARD["l"], BOARD["w"], BOARD["pcb"]
    pcb = rrect(l, w, 1.0, 0, t)
    sw, sh, sl = USB_SHELL
    x1 = l / 2 + BOARD["usb_out"]
    shell = receptacle(x1, t)
    parts = union_all([
        box(-6.0, 1.0, -3.5, 3.5, t, t + 0.9),                     # ESP32-S3 芯片（QFN 7×7）
        box(x1 - sl - 4.6, x1 - sl - 1.6, w / 2 - 4.6, w / 2 - 0.8, t, t + 1.5),   # BOOT 键
        box(x1 - sl - 4.6, x1 - sl - 1.6, -w / 2 + 0.8, -w / 2 + 4.6, t, t + 1.5),  # RESET 键
        box(-l / 2 + 0.8, -l / 2 + 2.4, -2.0, 2.0, t, t + 1.1),    # 陶瓷天线
        box(2.0, 4.0, -1.8, -0.2, t, t + 0.6),                      # 稳压
    ])
    pads = union_all(box(-l / 2 + 2.2 + i * 2.54 - 0.5, -l / 2 + 2.2 + i * 2.54 + 0.5,
                         side * (w / 2) - (1.3 if side > 0 else 0), side * (w / 2) + (0 if side > 0 else 1.3),
                         t, t + 0.04)
                     for i in range(8) for side in (-1, 1))
    return [("board_pcb", pcb, "pcb_black"), ("board_usb", shell, "metal"), ("board_parts", parts, "chip"),
            ("board_pads", pads, "gold")]


def c3_oled_board(c):
    """ESP32-C3 0.42 寸 OLED 一体板（USB-C 款）：板子 + 板载 OLED（12×11 玻璃）+ USB-C 座。OLED 在 USB 对面那头。"""
    bw, bl, _ = c["board"]
    t = 1.0
    pcb = rrect(bl, bw, 1.0, 0, t)
    x1 = bl / 2 + C3_USB_OUT
    shell = receptacle(x1, t)
    gx = -bl / 2 + c.get("oled_from_front", 3.0) - 1.0 + 6.0
    glass = box(gx - 6.0, gx + 6.0, -5.5, 5.5, t, t + 1.23)
    parts = union_all([box(3.0, 6.0, -4.5, 0.5, t, t + 0.9), box(3.0, 5.5, 3.0, 6.0, t, t + 1.5)])   # 芯片、按键：都放在母座空腔（x>6.55）后面
    return [("board_pcb", pcb, "pcb_black"), ("board_usb", shell, "metal"), ("board_parts", parts, "chip"),
            ("board_oled", glass, "lcd_glass")]


def tagged(items, origin, xdir, normal):
    return [(name, place(solid, origin, xdir, normal), material) for name, solid, material in items]


# ---------- 5 个造型家族 ----------

def wedge(v, c):
    """小显示器造型：前面板后仰，屏模块从里面贴在前面板上（四个定位柱插进模块的安装孔），
    主控平躺在底部，USB 从后盖出。排针朝下，所以固件要把画面转 180°。"""
    t = math.radians(c.get("tilt_deg", 15))
    pcb_w, pcb_h = c["module_pcb"]
    glass_t, tape_t, pcb_t, _, stack = stack_of(c)
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    gw, gh = c["module_glass"]
    floor_t = MAGNET[1] + 0.6
    W = pcb_w + 2 * (WALL + CLR)
    # 模块下沿离前面板底边多远（沿前面板量）。前面板后仰，模块越往里越低，
    # 最低的是 PCB 背面那条下沿（再加 0.1 焊点），它要离底板顶面留 CLR，不然会扎进底板。
    d_back = WALL - LIP + glass_t + tape_t + pcb_t + 0.1
    u_mod = max((floor_t + WALL * math.sin(t)) / math.cos(t) + CLR,
                (floor_t + CLR + d_back * math.sin(t)) / math.cos(t))
    H = (u_mod + pcb_h) * math.cos(t) + WALL * (1 - math.sin(t)) + 2.5
    board_top = floor_t + 1.5 + BOARD["pcb"] + BOARD["parts"]
    module_back = (WALL - LIP + stack + 0.5) / math.cos(t) + board_top * math.tan(t) + 1
    D = max(module_back + BOARD["l"] + BOARD["usb_out"] + WALL, H * math.tan(t) + 12)
    profile = [(0, 0), (D, 0), (D, H), (H * math.tan(t), H)]

    outer = cq.Workplane("YZ").polyline(profile).close().extrude(W).translate((-W / 2, 0, 0))
    outer = outer.edges(near((0, H * math.tan(t), H))).fillet(3.0)
    outer = outer.edges(near((0, D, H))).fillet(1.5)
    outer = outer.edges(near((0, 0, 0))).fillet(0.8)
    outer = outer.edges(near((0, D, 0))).fillet(0.8)
    outer = outer.faces("<X or >X").edges().fillet(1.2)
    inner = (cq.Workplane("YZ").polyline(profile).close().offset2D(-WALL)
             .extrude(W - 2 * WALL).translate((-W / 2 + WALL, 0, 0)))
    shell = outer.cut(inner).union(box(-W / 2, W / 2, 0, D, 0, floor_t).intersect(outer))
    # 后面开口，装后盖（盖板和开口之间每边留 0.2 的缝）。
    shell = shell.cut(box(-W / 2 + WALL, W / 2 - WALL, D - WALL - 0.2, D + 1, floor_t, H - WALL - 0.6))
    # 主控：USB 口是基准点，母座口退进后盖外表面 0.3，板子从口往里推。
    mouth = D - USB_RECESS
    by1 = mouth - BOARD["usb_out"]
    by0 = by1 - BOARD["l"]
    shell = shell.union(rails(0, by0, by1, floor_t))

    # 前面板。u 是沿前面板从底边往上的距离，depth 是从外表面往里的深度。
    n = (0, -math.cos(t), math.sin(t))
    up = (0, math.sin(t), math.cos(t))

    def face(u, depth=0.0, x=0.0):
        return (x, u * math.sin(t) + depth * math.cos(t), u * math.cos(t) - depth * math.sin(t))

    u_pcb = u_mod + pcb_h / 2
    u_active = u_pcb + c["active_offset"]
    u_glass = u_pcb + c.get("glass_offset", 0.0)
    shell = shell.cut(bevel_window(face(u_active), n, aw + 1.0, ah + 1.0, WALL - LIP))
    shell = shell.cut(cq.Workplane(cq.Plane(face(u_glass, WALL), (1, 0, 0), n)).rect(gw + 0.4, gh + 0.4).extrude(LIP))
    # 定位柱：从前壁里面伸出来，先垫到 PCB 正面，再一根细销穿过模块的安装孔（热熔或点胶固定）。
    holes = c.get("holes")
    if holes:
        pcb_front = WALL - LIP + glass_t + tape_t
        for hx in (-holes["spacing"][0] / 2, holes["spacing"][0] / 2):
            for hy in (-holes["spacing"][1] / 2, holes["spacing"][1] / 2):
                stand = (cq.Workplane(cq.Plane(face(u_pcb + hy, WALL - 0.2, hx), (1, 0, 0), n))
                         .circle((holes["d"] + 1.6) / 2).extrude(-(pcb_front - WALL + 0.2)))
                pin = (cq.Workplane(cq.Plane(face(u_pcb + hy, pcb_front, hx), (1, 0, 0), n))
                       .circle((holes["d"] - 0.25) / 2).extrude(-(pcb_t + 0.4)))
                shell = shell.union(stand).union(pin)

    # 后盖：嵌在后面开口里，外面和壳平齐（留 0.2 缝 + 0.2 倒角当分缝线）；带 USB 口、内侧套筒，
    # 里面挂两块螺丝座，螺丝从壳底面沉头拧上来。
    bw, bz0, bz1 = W - 2 * WALL - 0.4, floor_t + 0.2, H - WALL - 0.8
    back = box(-bw / 2, bw / 2, D - WALL, D, bz0, bz1)
    back = chamfer_back(back, (0, 1, 0), 0.2)
    usb_z = floor_t + 1.5 + BOARD["pcb"] + USB_SHELL[1] / 2
    port, port_out, port_up = (0, D, usb_z), (0, 1, 0), (0, 0, 1)
    back = back.cut(usb_cutter(port, port_out, port_up, WALL))
    back = back.cut(usb_pocket(port, port_out, port_up, WALL))
    pcb_top = floor_t + 1.5 + BOARD["pcb"]
    below = half_space((0, D - 10, pcb_top), (0, 0, -1))
    back = back.union(usb_collar(port, port_out, port_up, WALL, cuts=[below]))
    boss_x = bw / 2 - 2.4 - 0.1
    for sx in (-1, 1):
        boss = box(sx * boss_x - 2.4, sx * boss_x + 2.4, D - WALL - 4.8, D - WALL + 0.2, bz0, bz0 + 6.0)
        boss = boss.cut(cyl_z(sx * boss_x, D - WALL - 2.4, bz0 - 0.1, bz0 + SCREW["pilot_depth"], SCREW["pilot"]))
        back = back.union(boss)
        shell = screw_hole(shell, sx * boss_x, D - WALL - 2.4, floor_t)
    shell = feet_recess(shell, [(sx * (W / 2 - 6), y) for sx in (-1, 1) for y in (8, D - 16)])

    inside = tagged(rect_module(c), face(u_pcb, WALL - LIP), (1, 0, 0), n)
    inside += tagged(supermini(), (0, (by0 + by1) / 2, floor_t + 1.5), (0, 1, 0), (0, 0, 1))
    screen = {"center": face(u_active, WALL - LIP - 0.02), "normal": n, "up": up,
              "width": aw, "height": ah, "display": "surface"}
    usb = {"center": port, "dir": port_out, "up": port_up, "open": USB_OPEN, "recess": USB_RECESS}
    parts = [("shell", shell, "底面朝下直接打，前面板后仰 15°，不用支撑；屏窗上沿是桥接；底面有 2 个沉头螺丝孔和 4 个脚垫凹槽", (0, 0, 1)),
             ("back", back, "外面朝下平放（套筒和螺丝座朝上，不用支撑）；装法：屏、主控装好后从后面推进开口，2 颗 M2×8 自攻螺丝从壳底面沉头孔拧进后盖螺丝座", (0, 1, 0))]
    explode = {"module_": (0, 0, 1), "back": (0, 1, 0), "board_": (0, 1, 0)}
    return parts, inside, screen, usb, outer, explode


def pebble(v, c):
    """nano：躺在桌上的小斜块，顶面朝你倾斜。后面是一块独立的后盖（带 USB-C 口和内侧套筒）：先把一体板从后面的开口
    顺着顶面方向滑到顶住前壁、躺在两条侧边托条上，再把后盖嵌进去，1 颗 M2 沉头螺丝从底面拧进后盖的螺丝座。
    后面和顶面垂直（和板子同一个方向），后面是一整块干净的面。"""
    a = math.radians(c.get("tilt_deg", 20))
    bw, bl, bt = c["board"]
    aw, ah = c["oled_active"]
    W = bw + 2 * (WALL + CLR)
    n = (0, -math.sin(a), math.cos(a))        # 顶面外法线
    along = (0, math.cos(a), math.sin(a))     # 沿顶面往后
    h_front = WALL + bt / math.cos(a) + 1.8 + 1.0  # 前端：顶皮 + 板厚 + 托条 + 底皮

    def top(s, depth=0.0):  # 顶面上离前沿 s 的点，再往里 depth
        return (0, s * along[1] - depth * n[1], h_front + s * along[2] - depth * n[2])

    s0 = WALL / math.cos(a) + CLR          # 板子前沿（顶在前壁上）
    s_mid = s0 + bl / 2
    mouth_s = s0 + bl + C3_USB_OUT         # USB-C 母座口（基准点）
    top_len = mouth_s + USB_RECESS         # 后盖外表面：口退进 0.3
    s_in = top_len - WALL                  # 后盖内表面
    _, y_back, z_back = top(top_len)
    y_floor = y_back + z_back * math.tan(a)   # 后面和顶面垂直，往下会往后伸
    profile = [(0, 0), (y_floor, 0), (y_back, z_back), (0, h_front)]
    outer = cq.Workplane("YZ").polyline(profile).close().extrude(W).translate((-W / 2, 0, 0))
    outer = outer.edges(near((0, 0, h_front))).fillet(2.0)
    outer = outer.edges(near((0, y_back, z_back))).fillet(1.5)
    outer = outer.edges(near((0, 0, 0))).fillet(0.8)
    outer = outer.edges(near((0, y_floor, 0))).fillet(0.8)
    outer = outer.faces("<X or >X").edges().fillet(1.2)
    inner = (cq.Workplane("YZ").polyline(profile).close().offset2D(-WALL)
             .extrude(W - 2 * WALL).translate((-W / 2 + WALL, 0, 0)))
    shell = outer.cut(inner)
    # 托条：顶面正好托住 PCB 底面。
    for sx in (-1, 1):
        inner_wall = W / 2 - WALL
        ledge_w = inner_wall - (bw / 2 - 1.5)
        ledge = (cq.Workplane(cq.Plane(top(s_mid, WALL + bt), (1, 0, 0), n))
                 .center(sx * (inner_wall - ledge_w / 2), 0).rect(ledge_w, bl + 4).extrude(-1.8))
        shell = shell.union(ledge.intersect(outer))

    def region(s_a, s_b, half_w, z_min):
        """后面的开口 / 后盖：垂直于顶面方向 s ∈ [s_a, s_b]、顶面以上到整个底皮之上的一块（顶面那头敞开）。"""
        plane = cq.Plane(origin=top(s_a), xDir=(1, 0, 0), normal=along)
        prism = cq.Workplane(plane).center(0, -1.0 + 25).rect(2 * half_w, 50).extrude(s_b - s_a)
        return prism.intersect(box(-50, 50, -50, 200, z_min, 100))

    # 后面开口：顺着顶面方向穿过后壁，板子、套筒都从这里进；后盖嵌进去，四周留 0.2 的缝。
    shell = shell.cut(region(s_in - 0.2, top_len + 1.0, W / 2 - WALL, WALL))
    # 屏窗：OLED 比 USB 座矮（在顶面下面 4mm 左右），所以顶面做成两层，像阅读架：
    # 屏所在的前半段整体下沉到 OLED 玻璃上方 0.25 + 1.2 厚的顶皮，只有后半段（USB 座上面）保持原高度，中间一道台阶。
    s_active = s0 + c.get("oled_from_front", 3.0) + ah / 2
    oled_depth = WALL + bt - 1.0 - 1.23
    skin = 1.2                                   # 下沉区的顶皮厚度（窗口唇边）
    d_p = oled_depth - 0.25 - skin               # 下沉深度
    s_step = s_active + ah / 2 + 2.0             # 台阶位置（窗口后沿再往后 2mm）

    def tier(d0, d1, s_a, s_b):
        """顶面坐标里的一块：深度 d0..d1（往里为正）、沿顶面 s_a..s_b、横向全宽。"""
        plane = cq.Plane(origin=top(s_a), xDir=(1, 0, 0), normal=along)
        return (cq.Workplane(plane).center(0, (d0 + d1) / 2).rect(W + 4, d1 - d0).extrude(s_b - s_a))

    shell = shell.cut(tier(-5.0, d_p, -3.0, s_step))
    lower = tier(d_p - 0.01, d_p + skin, -3.0, s_step).union(tier(0.0, d_p + skin, s_step - 1.6, s_step))
    shell = shell.union(lower.intersect(outer))
    # 窗口：近端（靠你这边）的唇边最挡视线，所以窗口整体往近端偏、近端放大到 1.6；两侧 1.2，远端 0.7。
    # 窗口底口不能比 OLED 玻璃（12×11）大，否则从正上方会看到旁边的黑 PCB；所以底口只比有效区大一点，
    # 外口靠一整圈 45° 大倒角（几乎占满顶皮厚度）把视线让开，近端（靠你这边）再多让 0.2。
    m_near, m_far, m_side = 0.9, 0.7, 0.85
    shell = shell.cut(bevel_window(top(s_active - (m_near - m_far) / 2, d_p), n, aw + 2 * m_side, ah + m_near + m_far, skin - 0.2,
                                   chamfer=skin - 0.1, xdir=(1, 0, 0)))
    y_mag = y_floor - WALL - 14.0
    for sx in (-1, 1):
        shell = shell.union(box(sx * 6 - 4.5, sx * 6 + 4.5, y_mag - 4.5, y_mag + 4.5, 0, MAGNET[1] + 0.8)
                            .intersect(outer))
    shell = magnets_from_bottom(shell, [(sx * 6, y_mag) for sx in (-1, 1)])
    shell = feet_recess(shell, [(sx * 7.5, 6.0) for sx in (-1, 1)])

    # 后盖：region 交外形（继承顶面的圆角），USB 口 + 板边槽 + 内侧套筒 + 螺丝座。
    cap = region(s_in, top_len, W / 2 - WALL - 0.2, WALL + 0.2).intersect(outer)
    cap = chamfer_back(cap, along, 0.2)
    d_axis = WALL + bt - 1.0 - USB_SHELL[1] / 2
    port, port_out, port_up = top(top_len, d_axis), along, n
    cap = cap.cut(usb_cutter(port, port_out, port_up, WALL))
    cap = cap.cut(usb_pocket(port, port_out, port_up, WALL))
    below = half_space(top(s_mid, WALL + bt - 1.0), (-n[0], -n[1], -n[2]))
    above = half_space(top(s_mid, WALL), n)
    cap = cap.union(usb_collar(port, port_out, port_up, WALL, cuts=[below, above]))
    # 螺丝座：挂在后盖内表面、板子下面，底面（离壳底 0.2）开引孔，螺丝从壳底面沉头孔拧上来。
    z_boss = WALL + 0.2
    boss_plane = cq.Plane(origin=top(s_in + 0.3), xDir=(1, 0, 0), normal=(-along[0], -along[1], -along[2]))
    boss = cq.Workplane(boss_plane).center(0, -(WALL + bt + 0.3 + 25)).rect(4.6, 50).extrude(6.3)
    boss = boss.intersect(box(-50, 50, -50, 200, z_boss, 100))
    d_boss = (h_front + (s_in - 2.5) * along[2] - z_boss) / math.cos(a)
    y_boss = top(s_in - 2.5, d_boss)[1]
    boss = boss.cut(cyl_z(0, y_boss, z_boss - 0.1, z_boss + SCREW["pilot_depth"], SCREW["pilot"]))
    cap = cap.union(boss)
    shell = screw_hole(shell, 0, y_boss, WALL)

    inside = tagged(c3_oled_board(c), top(s_mid, WALL + bt), along, n)
    screen = {"center": top(s_active, oled_depth - 0.02), "normal": n, "up": along,
              "width": aw, "height": ah, "display": "surface"}
    usb = {"center": port, "dir": port_out, "up": port_up, "open": USB_OPEN, "recess": USB_RECESS}
    parts = [("shell", shell, "侧放打印（左侧面贴床）：外形是侧面轮廓拉出来的，不用支撑；屏窗是一小段桥接；后面是敞开的装板口，底面有 1 个沉头螺丝孔、2 个脚垫凹槽", (1, 0, 0)),
             ("cap", cap, "外面朝下平放（USB 套筒和螺丝座朝上，不用支撑）；装法：板子（屏朝上）先从后面的开口沿顶面方向滑进去顶住前壁，再把后盖按进开口，1 颗 M2×8 自攻螺丝从壳底面沉头孔拧进后盖螺丝座", along)]
    explode = {"board_": tuple(n), "cap": tuple(along)}
    return parts, inside, screen, usb, outer, explode


def glass_stand(v, c):
    """透明屏：低矮的底座里，转接板架在托条上；顶上一条窄缝把玻璃竖着夹住，排线从缝里下去。
    底板和右端壁是一个零件（托盘 tray）：主控躺在托盘的垫条上，USB-C 口开在托盘的端壁上，端壁嵌在底座右端的开口里、外面和壳平齐；
    托盘从底下推上去，2 颗沉头螺丝从托盘底面拧进底座左端内壁上的螺丝柱。"""
    gw, gh, gt = c["glass"]
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    aw_, ad_, at_ = c["adapter"]
    W = max(gw + 2 * (WALL + 6), aw_ + 2 * (WALL + CLR) + 2)
    D = max(ad_, BOARD["w"]) + 2 * (WALL + CLR) + 2
    plate_t = MAGNET[1] + 0.8
    board_z = plate_t + 1.5
    adapter_z = board_z + BOARD["pcb"] + BOARD["parts"] + 1.5
    seat, top, slot_y = 3.0, 2.4, -2.0
    H = adapter_z + at_ + 2.5 + top
    outer = box(-W / 2, W / 2, -D / 2, D / 2, 0, H).edges("|Z").fillet(4.0)
    outer = outer.faces(">Z").edges().fillet(1.5)
    outer = outer.faces("<Z").edges().fillet(0.8)
    cavity = box(-W / 2 + WALL, W / 2 - WALL, -D / 2 + WALL, D / 2 - WALL, -1, H - top).edges("|Z").fillet(2.2)
    shell = outer.cut(cavity)
    # 玻璃槽：两端加托块，玻璃下沿插进去 seat 深；排线从槽里穿下去。
    for sx in (-1, 1):
        x_in, x_out = sx * (gw / 2 - 6), sx * (gw / 2 + 1.5)
        shell = shell.union(box(min(x_in, x_out), max(x_in, x_out), slot_y - 4, slot_y + 4, H - top - (seat - top) - 1,
                                H - top))
    shell = shell.cut(box(-(gw / 2 + 0.3), gw / 2 + 0.3, slot_y - (gt / 2 + 0.2), slot_y + gt / 2 + 0.2,
                          H - seat, H + 1))
    # 转接板托条：贴着前后两面内壁。
    for sy in (-1, 1):
        shell = shell.union(box(-aw_ / 2, aw_ / 2, sy * (D / 2 - WALL) - (1.4 if sy > 0 else 0),
                                sy * (D / 2 - WALL) + (0 if sy > 0 else 1.4), adapter_z - 1.2, adapter_z))
    # 右端壁整块开口（上下通透），托盘的端壁嵌进去，四周留 0.2 的缝。
    shell = shell.cut(box(W / 2 - WALL - 0.2, W / 2 + 1, -(D / 2 - WALL), D / 2 - WALL, -1, H + 1))
    # 左端内壁的螺丝柱：托盘顶到柱底，螺丝从托盘底面拧进来。
    posts = [(-(W / 2 - WALL - 2.6), sy * (D / 2 - WALL - 2.6)) for sy in (-1, 1)]
    for px, py in posts:
        shell = shell.union(screw_post(px, py, plate_t, plate_t + 5.0, wall_dir=(-2.9, 0)))

    # 托盘：底板 + 端壁（USB 口、板边槽、内侧套筒）+ 垫条 + 磁铁孔 + 脚垫凹槽 + 沉头螺丝孔。
    mouth_x = W / 2 - USB_RECESS
    bx1 = mouth_x - BOARD["usb_out"]
    bx0 = bx1 - BOARD["l"]
    usb_z = board_z + BOARD["pcb"] + USB_SHELL[1] / 2
    py_ = D / 2 - WALL - 0.2
    px0, px1 = -(W / 2 - WALL - 0.2), W / 2 - WALL + 0.05
    pw, pd = px1 - px0, 2 * py_
    plate = box(px0, px1, -py_, py_, 0, plate_t).edges("|Z").fillet(2.4)
    cap = box(W / 2 - WALL, W / 2, -py_, py_, 0, H).intersect(outer)
    cap = chamfer_back(cap, (1, 0, 0), 0.2)
    port, port_out, port_up = (W / 2, 0, usb_z), (1, 0, 0), (0, 0, 1)
    cap = cap.cut(usb_cutter(port, port_out, port_up, WALL))
    cap = cap.cut(usb_pocket(port, port_out, port_up, WALL))
    below = half_space((W / 2 - 10, 0, board_z + BOARD["pcb"]), (0, 0, -1))
    cap = cap.union(usb_collar(port, port_out, port_up, WALL, cuts=[below]))
    tray = plate.union(cap).union(rails(0, bx0, bx1, plate_t, along="x"))
    mx, my = pw / 2 - 12, pd / 2 - 5
    magnets = [(sx * mx + (px0 + px1) / 2, sy * my) for sx in (-1, 1) for sy in (-1, 1)]
    feet = [(0, sy * (pd / 2 - 4)) for sy in (-1, 1)] + [(sx * (pw / 2 - 4) + (px0 + px1) / 2, 0) for sx in (-1, 1)]
    assert_apart([(x, y, MAGNET[0] / 2) for x, y in magnets] + [(x, y, FOOT[0] / 2) for x, y in feet]
                 + [(x, y, SCREW["head"] / 2) for x, y in posts])
    tray = magnets_from_bottom(tray, magnets)
    tray = feet_recess(tray, feet)
    for px, py in posts:
        tray = screw_hole(tray, px, py, plate_t)

    glass_z0 = H - seat
    glass = box(-gw / 2, gw / 2, slot_y - gt / 2, slot_y + gt / 2, glass_z0, glass_z0 + gh)
    # 排线从连接器顶上出来（插在连接器里那一截不画，免得和连接器重叠）。
    fw = c.get("fpc_w", 12.0) / 2
    fpc = box(-fw, fw, slot_y - 0.06, slot_y + 0.06, adapter_z + at_ + 1.2, glass_z0 + 0.5)
    adapter = box(-aw_ / 2, aw_ / 2, -ad_ / 2, ad_ / 2, adapter_z, adapter_z + at_)
    conn = box(-7, 7, slot_y - 2.5, slot_y + 2.5, adapter_z + at_, adapter_z + at_ + 1.2)
    inside = [("oled_glass", glass, "oled_glass"), ("oled_fpc", fpc, "fpc"), ("adapter_pcb", adapter, "pcb_blue"),
              ("adapter_conn", conn, "chip")]
    inside += tagged(supermini(), ((bx0 + bx1) / 2, 0, board_z), (1, 0, 0), (0, 0, 1))
    z_active = glass_z0 + c.get("active_from_bottom", 7.6) + ah / 2
    screen = {"center": (0, slot_y - gt / 2 - 0.02, z_active), "normal": (0, -1, 0), "up": (0, 0, 1),
              "width": aw, "height": ah, "display": "glass", "opaque_bottom_mm": c.get("opaque_strip_mm", 0.0)}
    usb = {"center": port, "dir": port_out, "up": port_up, "open": USB_OPEN, "recess": USB_RECESS}
    parts = [("base", shell, "倒过来打（顶面贴床），玻璃缝朝下，不用支撑；右端是敞开的开口（托盘的端壁嵌进去），左端内壁有 2 根螺丝柱", (0, 0, 1)),
             ("tray", tray, "端壁外面朝下平放（USB 套筒朝上，不用支撑）；装法：主控放到垫条上，托盘连主控一起从底座底下推上去，端壁嵌进右端开口，2 颗 M2×8 自攻螺丝从托盘底面沉头孔拧进左端螺丝柱", (1, 0, 0))]
    explode = {"oled_": (0, 0, 1), "adapter_": (0, 1, 0), "board_": (0, -1, 0), "tray": (1, 0, 0)}
    return parts, inside, screen, usb, outer, explode


def holo_cube(v, c):
    """仿 HoloCubic：底座里屏幕朝上，上面放 25.4mm 分光棱镜，画面浮在棱镜里。屏的排针朝后（靠近主控）。
    底板和后端壁是一个零件（托盘 tray）：主控躺在托盘垫条上，USB-C 口开在托盘端壁上，端壁嵌进底座后面的开口、外面和壳平齐。"""
    pcb_w, pcb_l = c["module_pcb"]
    _, _, _, _, stack = stack_of(c)
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    prism = v.get("prism_mm", 25.4)
    W = max(pcb_w + 2 * (WALL + CLR), prism + 0.6 + 2 * 2.0)
    D = pcb_l + 2 * (WALL + CLR)
    top, seat, plate_t = 4.0, 3.0, MAGNET[1] + 0.8
    H = plate_t + 1.5 + BOARD["pcb"] + BOARD["parts"] + 2 + stack + top
    ya = -c["active_offset"]  # 排针朝后（+Y），"背离排针" 就是朝前，所以可视区偏移要取反
    outer = box(-W / 2, W / 2, -D / 2, D / 2, 0, H).edges("|Z").fillet(3.0)
    outer = outer.faces(">Z").edges().fillet(1.2)
    outer = outer.faces("<Z").edges().fillet(0.8)
    cavity = box(-W / 2 + WALL, W / 2 - WALL, -D / 2 + WALL, D / 2 - WALL, -1, H - top).edges("|Z").fillet(0.6)
    shell = outer.cut(cavity)
    shell = shell.cut(box(-(prism + 0.6) / 2, (prism + 0.6) / 2, ya - (prism + 0.6) / 2, ya + (prism + 0.6) / 2,
                          H - seat, H + 1))
    shell = shell.cut(box(-(aw + 0.4) / 2, (aw + 0.4) / 2, ya - (ah + 0.4) / 2, ya + (ah + 0.4) / 2, H - top - 1, H))
    # 后端壁整块开口（上下通透），托盘的端壁嵌进去，四周留 0.2 的缝。
    shell = shell.cut(box(-(W / 2 - WALL), W / 2 - WALL, D / 2 - WALL - 0.2, D / 2 + 1, -1, H + 1))
    # 前端内壁的两根螺丝柱：托盘顶到柱底，螺丝从托盘底面拧进来。
    posts = [(sx * (W / 2 - WALL - 2.6), -(D / 2 - WALL - 2.6)) for sx in (-1, 1)]
    for px, py in posts:
        shell = shell.union(screw_post(px, py, plate_t, plate_t + 5.0, wall_dir=(0, -2.9)))

    mouth = D / 2 - USB_RECESS
    by1 = mouth - BOARD["usb_out"]
    by0 = by1 - BOARD["l"]
    usb_z = plate_t + 1.5 + BOARD["pcb"] + USB_SHELL[1] / 2
    px_ = W / 2 - WALL - 0.2
    py0, py1 = -(D / 2 - WALL - 0.2), D / 2 - WALL + 0.05
    pw, pd = 2 * px_, py1 - py0
    plate = box(-px_, px_, py0, py1, 0, plate_t).edges("|Z").fillet(0.8)
    cap = box(-px_, px_, D / 2 - WALL, D / 2, 0, H).intersect(outer)
    cap = chamfer_back(cap, (0, 1, 0), 0.2)
    port, port_out, port_up = (0, D / 2, usb_z), (0, 1, 0), (0, 0, 1)
    cap = cap.cut(usb_cutter(port, port_out, port_up, WALL))
    cap = cap.cut(usb_pocket(port, port_out, port_up, WALL))
    below = half_space((0, D / 2 - 10, plate_t + 1.5 + BOARD["pcb"]), (0, 0, -1))
    cap = cap.union(usb_collar(port, port_out, port_up, WALL, cuts=[below]))
    tray = plate.union(cap).union(rails(0, by0, by1, plate_t))
    cy = (py0 + py1) / 2
    magnets = [(sx * (pw / 2 - 5), cy + sy * 5.5) for sx in (-1, 1) for sy in (-1, 1)]
    feet = [(0, py0 + 4.0), (0, py1 - 9.0)]
    assert_apart([(x, y, MAGNET[0] / 2) for x, y in magnets] + [(x, y, FOOT[0] / 2) for x, y in feet]
                 + [(x, y, SCREW["head"] / 2) for x, y in posts])
    tray = magnets_from_bottom(tray, magnets)
    tray = feet_recess(tray, feet)
    for px, py in posts:
        tray = screw_hole(tray, px, py, plate_t)

    glass_front = H - top
    inside = tagged(rect_module(c), (0, 0, glass_front), (-1, 0, 0), (0, 0, 1))
    inside.append(("prism", box(-prism / 2, prism / 2, ya - prism / 2, ya + prism / 2, H - seat, H - seat + prism),
                   "prism"))
    inside += tagged(supermini(), (0, (by0 + by1) / 2, plate_t + 1.5), (0, 1, 0), (0, 0, 1))
    screen = {"center": (0, ya, H - seat + prism / 2), "normal": (0, -1, 0), "up": (0, 0, 1),
              "width": aw, "height": ah, "display": "holo",
              "panel": {"center": (0, ya, glass_front + 0.02), "normal": (0, 0, 1), "up": (0, -1, 0), "mirror": True},
              "prism": {"center": (0, ya, H - seat + prism / 2), "size": prism}}
    usb = {"center": port, "dir": port_out, "up": port_up, "open": USB_OPEN, "recess": USB_RECESS}
    parts = [("base", shell, "倒过来打（顶面贴床），棱镜座朝下，不用支撑；后端是敞开的开口（托盘的端壁嵌进去），前端内壁有 2 根螺丝柱", (0, 0, 1)),
             ("tray", tray, "端壁外面朝下平放（USB 套筒朝上，不用支撑）；装法：主控放到垫条上，托盘连主控一起从底座底下推上去，端壁嵌进后面的开口，2 颗 M2×8 自攻螺丝从托盘底面沉头孔拧进前端螺丝柱", (0, 1, 0))]
    explode = {"module_": (0, -1, 0), "prism": (0, 0, 1), "board_": (-1, 0, 0), "tray": (0, 1, 0)}
    return parts, inside, screen, usb, outer, explode


def round_puck(v, c):
    """圆形仪表盘：薄圆盘后仰 15°，坐在一个小底座上。圆屏的尾巴（排针）从圆盘底下的缺口伸进底座，
    主控平躺在底座后半部，USB 从底座后面出。圆盘后面一块圆盖压住屏。"""
    tilt = c.get("tilt_deg", 15)
    r_pcb = c["module_pcb_d"] / 2
    tw, _ = c["tail"]
    tail_bottom = -(c["module_len"] - r_pcb)
    glass_t, tape_t, pcb_t, parts_t, stack = stack_of(c)
    active_d = v["active_area_mm"]["width"]
    glass_d = c.get("glass_d", active_d + 3)
    R = r_pcb + CLR + WALL
    T = WALL - LIP + stack + 0.4 + 1.6   # 前壁 + 模块 + 间隙 + 后盖

    # 圆盘（未倾斜时：正面在 y=0，往 +y 是厚度方向，圆心在原点）。
    def disc(radius, y0, y1):
        return cq.Workplane("XZ").workplane(offset=-y0).circle(radius).extrude(-(y1 - y0))

    dial = disc(R, 0, T)
    dial = dial.faces("<Y").edges().fillet(1.6)
    dial = dial.faces(">Y").edges().fillet(0.8)
    dial = dial.cut(disc(R - WALL, WALL, T + 1))
    dial = dial.cut(bevel_window((0, 0, 0), (0, -1, 0), active_d + 1.0, active_d + 1.0, WALL - LIP, circle=True))
    dial = dial.cut(disc(glass_d / 2 + 0.2, WALL - LIP, WALL + 0.01))
    dial = dial.cut(box(-6.3, 6.3, WALL - LIP, WALL + 0.01, -glass_d / 2 - 2.7, -glass_d / 2 + 2))  # 玻璃下面的绑定凸台
    # 尾巴缺口：圆盘底部开一个口，尾巴从这里伸下去，一直通到盘后。
    dial = dial.cut(box(-(tw / 2 + CLR), tw / 2 + CLR, WALL - LIP, T + 1, tail_bottom - 3, -R + WALL + 4))
    # 两个定位柱插进尾巴上的安装孔。
    hx, hy = c["holes"]["spacing_x"] / 2, tail_bottom + c["holes"]["from_bottom"]
    pcb_front = WALL - LIP + glass_t + tape_t
    cover = disc(R - WALL - 0.2, T - 1.6, T)
    # 尾巴下面那段由底座包住，所以定位柱做在底座里（见下面）。

    def tilt_up(solid):
        return solid.rotate((0, 0, 0), (1, 0, 0), -tilt)

    # 底座：圆盘下沿插进底座顶面 3mm，尾巴整条藏在底座里；主控在底座后半部。
    floor_t = MAGNET[1] + 0.8
    embed = 3.0
    pcb_back = WALL - LIP + glass_t + tape_t + pcb_t + parts_t
    dial_low = rotate_x((0, 0, -R), -tilt)
    tail_front = rotate_x((0, WALL - LIP + glass_t + tape_t, tail_bottom), -tilt)
    tail_low = rotate_x((0, pcb_back, tail_bottom), -tilt)
    tail_back = rotate_x((0, pcb_back, -r_pcb + 4), -tilt)
    foot_h = max(floor_t + 0.8 + embed + (dial_low[2] - tail_low[2]),
                 floor_t + 1.5 + BOARD["pcb"] + BOARD["parts"] + 1.0 + WALL)
    lift = foot_h - embed - dial_low[2]
    dial_t = tilt_up(dial).translate((0, 0, lift))
    bb = dial_t.val().BoundingBox()
    fy0 = tail_front[1] - CLR - WALL - 0.5
    fy1 = max(fy0 + 34.0, tail_back[1] + 2.0 + BOARD["l"] + BOARD["usb_out"] + WALL, bb.ymax + 4.0)
    fw = max(2 * R * 0.78, BOARD["w"] + 2 * (WALL + CLR) + 10)
    foot = box(-fw / 2, fw / 2, fy0, fy1, 0, foot_h).edges("|Z").fillet(4.0)
    foot = foot.faces(">Z").edges().fillet(1.5)
    foot = foot.faces("<Z").edges().fillet(0.8)
    foot_cavity = box(-fw / 2 + WALL, fw / 2 - WALL, fy0 + WALL, fy1 - WALL, -1, foot_h - WALL).edges("|Z").fillet(2.2)
    shell = dial_t.union(foot).cut(foot_cavity)
    # 圆盘内腔和底座内腔接通：尾巴缺口往下延伸，只开在底座内腔范围里（前壁不动）。
    tail_slot = tilt_up(box(-(tw / 2 + CLR), tw / 2 + CLR, WALL - LIP, T + 12, tail_bottom - 12, -R + WALL + 4))
    shell = shell.cut(tail_slot.translate((0, 0, lift)).intersect(
        box(-fw, fw, fy0 + WALL, fy1, floor_t + 0.2, foot_h + 30)))
    # 后盖从圆盘背后装进去：圆盘下半截埋在底座里，盖子那一圈（连同往后的装入路径）要从底座里让出来。
    shell = shell.cut(tilt_up(disc(R - WALL, T - 1.6 - 0.01, T + 12)).translate((0, 0, lift)))
    # 盖子装入的路径穿过底座顶皮，所以盖子后面那一整条顶皮做成独立的顶盖 lid：先装屏、装后盖，再把顶盖从底座后端的开口
    # 顺着顶面往前推到顶住后盖背面，下面两侧各有一条托条托住它。这样圆盘后面没有任何洞。
    behind = rotate_x((0, T, 0), -tilt)
    behind = (behind[0], behind[1], behind[2] + lift)
    back_dir = rotate_x((0, 1, 0), -tilt)
    skin_z = foot_h - WALL
    lid = (foot.intersect(box(-(fw / 2 - WALL - 0.2), fw / 2 - WALL - 0.2, fy0, fy1 - WALL - 0.4, skin_z, foot_h + 1))
           .intersect(half_space(tuple(b + 0.2 * d for b, d in zip(behind, back_dir)), back_dir)))
    shell = shell.cut(box(-(fw / 2 - WALL), fw / 2 - WALL, fy0, fy1, skin_z - 0.01, foot_h + 1)
                      .intersect(half_space(behind, back_dir)))
    for sx in (-1, 1):
        ledge = box(min(sx * (fw / 2 - WALL - 1.2), sx * (fw / 2 - WALL + 0.1)), max(sx * (fw / 2 - WALL - 1.2), sx * (fw / 2 - WALL + 0.1)),
                    fy0, fy1 - WALL - 0.2, skin_z - 1.0, skin_z)
        shell = shell.union(ledge.intersect(half_space(behind, back_dir)))
    for x in (-hx, hx):
        stand = (cq.Workplane("XZ").workplane(offset=-(WALL - 0.2)).center(x, hy).circle(1.8).extrude(-(pcb_front - WALL + 0.2)))
        pin = cq.Workplane("XZ").workplane(offset=-pcb_front).center(x, hy).circle(0.88).extrude(-(pcb_t + 0.4))
        post = tilt_up(stand.union(pin)).translate((0, 0, lift))
        shell = shell.union(post)
    # 后端壁整块开口（上下通透），托盘的端壁嵌进去，四周留 0.2 的缝；侧壁内的螺丝柱把托盘顶住。
    shell = shell.cut(box(-(fw / 2 - WALL), fw / 2 - WALL, fy1 - WALL - 0.2, fy1 + 1, -1, foot_h + 1))
    posts = [(sx * (fw / 2 - WALL - 2.0), fy0 + 17.5) for sx in (-1, 1)]
    for px, py in posts:
        shell = shell.union(screw_post(px, py, floor_t, floor_t + 5.0, wall_dir=(math.copysign(2.3, px), 0), r=2.0))
    mouth = fy1 - USB_RECESS
    by1 = mouth - BOARD["usb_out"]
    by0 = by1 - BOARD["l"]
    usb_z = floor_t + 1.5 + BOARD["pcb"] + USB_SHELL[1] / 2
    px_ = fw / 2 - WALL - 0.2
    py0, py1 = fy0 + WALL + 0.2, fy1 - WALL + 0.05
    pw, pd = 2 * px_, py1 - py0
    plate = box(-px_, px_, py0, py1, 0, floor_t).edges("|Z").fillet(2.4)
    cap = box(-px_, px_, fy1 - WALL, fy1, 0, foot_h).intersect(foot)
    cap = chamfer_back(cap, (0, 1, 0), 0.2)
    port, port_out, port_up = (0, fy1, usb_z), (0, 1, 0), (0, 0, 1)
    cap = cap.cut(usb_cutter(port, port_out, port_up, WALL))
    cap = cap.cut(usb_pocket(port, port_out, port_up, WALL))
    below = half_space((0, fy1 - 10, floor_t + 1.5 + BOARD["pcb"]), (0, 0, -1))
    cap = cap.union(usb_collar(port, port_out, port_up, WALL, cuts=[below]))
    tray = plate.union(cap).union(rails(0, by0, by1, floor_t))
    magnets = [(sx * 8.5, y) for sx in (-1, 1) for y in (py0 + 6.5, py1 - 6.5)]
    feet = [(0, py0 + 4.0), (0, py1 - 12.0)]
    assert_apart([(x, y, MAGNET[0] / 2) for x, y in magnets] + [(x, y, FOOT[0] / 2) for x, y in feet]
                 + [(x, y, SCREW["head"] / 2) for x, y in posts])
    tray = magnets_from_bottom(tray, magnets)
    tray = feet_recess(tray, feet)
    for px, py in posts:
        tray = screw_hole(tray, px, py, floor_t)
    cover = tilt_up(cover).translate((0, 0, lift))

    def tilted(origin):
        p = rotate_x(origin, -tilt)
        return (p[0], p[1], p[2] + lift)

    n = rotate_x((0, -1, 0), -tilt)
    up = rotate_x((0, 0, 1), -tilt)
    inside = tagged(round_module(c), tilted((0, WALL - LIP, 0)), (1, 0, 0), n)
    inside += tagged(supermini(), (0, (by0 + by1) / 2, floor_t + 1.5), (0, 1, 0), (0, 0, 1))
    screen = {"center": tilted((0, WALL - LIP - 0.02, 0)), "normal": n, "up": up,
              "width": active_d, "height": active_d, "display": "surface", "round": True}
    usb = {"center": port, "dir": port_out, "up": port_up, "open": USB_OPEN, "recess": USB_RECESS}
    parts = [("shell", shell, "底座朝下直接打；圆窗上沿有一段悬空，可以加一点支撑或接受轻微下垂；底座后端是敞开的开口（托盘的端壁嵌进去），侧壁内有 2 根螺丝柱", (0, 0, 1)),
             ("cover", cover, "平放", n),
             ("lid", lid, "顶面朝下平放；装法：屏和后盖装好后，从底座后端的开口顺着顶面往前推到顶住后盖背面，点胶固定（下面两侧有托条）", (0, 0, 1)),
             ("tray", tray, "端壁外面朝下平放（USB 套筒朝上，不用支撑）；装法：主控放到垫条上，托盘连主控一起从底座底下推上去，端壁嵌进后面的开口，2 颗 M2×8 自攻螺丝从托盘底面沉头孔拧进侧壁螺丝柱", (0, 1, 0))]
    envelope = tilt_up(disc(R, 0, T)).translate((0, 0, lift)).union(foot)
    explode = {"module_": tuple(n), "cover": tuple(-k for k in n), "lid": (0, 1, 0),
               "board_": (-1, 0, 0), "tray": (1, 0, 0)}
    return parts, inside, screen, usb, envelope, explode


FAMILIES = {"wedge": wedge, "pebble": pebble, "glass_stand": glass_stand,
            "holo_cube": holo_cube, "round_puck": round_puck}


# ---------- 输出 ----------

def mesh_json(stl_path):
    """二进制 STL → 网页用的 JSON（三角形顶点，float32 小端，base64）。网页发布不认 .stl，认 .json。"""
    import base64
    import struct

    data = stl_path.read_bytes()
    (count,) = struct.unpack_from("<I", data, 80)
    positions = bytearray()
    for index in range(count):
        offset = 84 + index * 50 + 12  # 跳过每个三角形开头的法线
        positions += data[offset:offset + 36]
    path = stl_path.with_suffix(".mesh.json")
    path.write_text(json.dumps({"triangles": count, "positions": base64.b64encode(bytes(positions)).decode("ascii")}),
                    encoding="utf-8")
    return path.name


def size_of(solid):
    bb = solid.val().BoundingBox()
    return [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)]


def rounded(value):
    if isinstance(value, (tuple, list)):
        return [rounded(x) for x in value]
    if isinstance(value, dict):
        return {k: rounded(x) for k, x in value.items()}
    if isinstance(value, float):
        return round(value, 3)
    return value


def build(key, variant):
    c = variant["case"]
    parts, inside, screen, usb, envelope, explode = FAMILIES[c["family"]](variant, c)
    from check_fit import (explode_ratio, find_clashes, find_explode_box_overlaps, find_explode_clashes, find_visible_guts, resolve_explode)
    clashes = find_clashes(c["family"], parts, inside, envelope)
    if clashes:
        raise SystemExit(f"{key} 有穿模，先修好再出图：" + "；".join(f"{h['a']}×{h['b']} {h['mm3']}mm³" for h in clashes))
    guts, sight_stats = find_visible_guts(c["family"], parts, inside, screen, usb)
    if guts:
        raise SystemExit(f"{key} 从外面看得到内部零件，先修好再出图：" + "；".join(
            f"{g['part']}（{g['count']} 条光线，例：从方位 {g['view_az']}° 仰角 {g['view_el']}° 看，约在 {g['at']}）" for g in guts))
    offsets, order = resolve_explode(explode, parts, inside)
    explode_hits = find_explode_clashes(parts, inside, offsets) + [
        {"a": h["a"], "b": h["b"], "mm3": f"包围盒间距只有 {h['gap']}"} for h in find_explode_box_overlaps(parts, inside, offsets, explode)]
    if explode_hits:
        raise SystemExit(f"{key} 爆炸图里零件互相穿：" + "；".join(f"{h['a']}×{h['b']} {h['mm3']}mm³" for h in explode_hits))
    ratio, size_before, size_after = explode_ratio(parts, inside, offsets)
    out = HERE / key
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("vis_*.stl")) + list(out.glob("vis_*.mesh.json")):
        old.unlink()
    records, assembly = [], cq.Assembly(name=f"cue-mini-{key}")
    total_g = total_h = 0.0
    for name, solid, orientation, axis in parts:
        assert solid.val().isValid(), f"{key}/{name} 实体无效"
        cq.exporters.export(solid, str(out / f"{name}.stl"), tolerance=0.02, angularTolerance=0.08)
        volume = solid.val().Volume()
        grams = volume / 1000 * PLA_DENSITY
        hours = volume / FLOW_MM3_S / 3600
        total_g += grams
        total_h += hours
        records.append({"name": name, "file": f"{name}.stl", "mesh": mesh_json(out / f"{name}.stl"),
                        "orientation": orientation, "print_axis": rounded(list(axis)),
                        "size_mm": size_of(solid), "volume_cm3": round(volume / 1000, 2),
                        "grams": round(grams, 1), "print_h": round(hours, 2),
                        "explode": rounded(list(offsets[name]))})
        assembly.add(solid, name=name, color=cq.Color(0.93, 0.93, 0.9))
    visuals = []
    for name, solid, material in inside:
        cq.exporters.export(solid, str(out / f"vis_{name}.stl"), tolerance=0.02, angularTolerance=0.1)
        color, opacity = MATERIALS[material]
        visuals.append({"name": name, "file": f"vis_{name}.stl", "mesh": mesh_json(out / f"vis_{name}.stl"),
                        "material": material, "color": color, "opacity": opacity,
                        "explode": rounded(list(offsets[name]))})
        assembly.add(solid, name=f"vis_{name}", color=cq.Color(color))
    assembly.export(str(out / "case.step"))
    everything = parts[0][1]
    for _, solid, _, _ in parts[1:]:
        everything = everything.union(solid)
    info = {
        "variant": key, "family": c["family"], "parts": records, "visual": visuals,
        "screen": rounded(screen), "usb": rounded(usb),
        "explode_order": order,
        "explode_info": {"size_assembled_mm": size_before, "size_exploded_mm": size_after, "ratio": round(ratio, 2),
                         "note": "explode = 展示用爆炸图里每个零件的位移向量（mm，和 STL 同一个坐标系），外壳为 0；每组零件都排到外壳包围盒外面、互相留 5mm 空隙，沿各自的拆开方向排成一条线；explode_order = 装配顺序"},
        "sight_check": {"rays": sight_stats["rays"], "visible_guts": 0},
        "overall_mm": size_of(everything),
        "print_total": {"grams": round(total_g, 1), "hours": round(total_h, 2),
                        "method": f"体积 ÷ {FLOW_MM3_S:g} mm³/s 估算，PLA 1.24 g/cm³；以切片软件为准"},
        "measure_first": c.get("measure", []),
        "settings": "PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好",
        "dims_source": c.get("dims_source", ""),
    }
    (out / "case.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    legacy_visual = [(name, solid, *MATERIALS[material]) for name, solid, material in inside]
    return info, [(n, s, o) for n, s, o, _ in parts], legacy_visual, screen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--variant")
    parser.add_argument("--preview", action="store_true", help="顺便渲染 preview.png（较慢）")
    args = parser.parse_args()
    variants = json.loads(VARIANTS_PATH.read_text(encoding="utf-8"))
    keys = list(variants) if args.all else [args.variant]
    for key in keys:
        info, parts, visual, screen = build(key, variants[key])
        sizes = "  ".join(f"{p['name']} {p['size_mm'][0]}×{p['size_mm'][1]}×{p['size_mm'][2]}" for p in info["parts"])
        print(f"{key:7s} {info['family']:11s} 整体 {info['overall_mm']}  {sizes}  "
              f"≈{info['print_total']['grams']} g / {info['print_total']['hours']} h")
        if args.preview:
            from preview import render_preview
            render_preview(key, parts, visual, screen, HERE / key / "preview.png")


if __name__ == "__main__":
    import sys
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    main()
