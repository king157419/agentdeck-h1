"""Cue Mini 外壳：按 mini/variants.json 里每款的 case 字段生成可打印的 STL、STEP、网页预览数据和预览图。

运行（要用装了 CadQuery 的环境）：
    D:\\conda\\envs\\cad\\python.exe mini/hw/case.py --all
    D:\\conda\\envs\\cad\\python.exe mini/hw/case.py --variant plus

尺寸都是常见模块的典型值。收到实物后用卡尺量，改 variants.json 里该款的 case 字段，再跑一遍。
坐标：X 向右，Y 向后（观看者在 -Y 一侧），Z 向上，单位 mm。
"""

import argparse
import json
import math
from pathlib import Path

import cadquery as cq

HERE = Path(__file__).resolve().parent
VARIANTS_PATH = HERE.parent / "variants.json"

WALL = 1.8          # 壁厚
CLR = 0.3           # 配合间隙
PLA_DENSITY = 1.24  # g/cm³
FLOW_MM3_S = 5.0    # 估算打印时长用的平均挤出速度（含空走），普通 FDM、0.2mm 层高的保守值
BOARD = {"w": 18.0, "l": 22.6, "pcb": 1.0, "parts": 3.2}  # ESP32-S3 SuperMini，USB-C 在短边
USB = (12.5, 7.0)   # USB-C 线头（含塑料外壳）要穿过的开孔
MAGNET = (6.2, 3.2)  # 6×3mm 磁铁槽：直径、深度


# ---------- 小工具 ----------

def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)))


def magnets_from_bottom(solid, points):
    for x, y in points:
        solid = solid.cut(cq.Workplane("XY").center(x, y).circle(MAGNET[0] / 2).extrude(MAGNET[1]))
    return solid


def board_visual(x0, y0, z0, along="y", usb_dir=+1):
    """主控板示意：PCB + USB-C 座。along 指板子长边方向，usb_dir 指 USB 口朝向。"""
    l, w, pcb = BOARD["l"], BOARD["w"], BOARD["pcb"]
    if along == "y":
        pcb_box = box(x0 - w / 2, x0 + w / 2, y0, y0 + l, z0, z0 + pcb)
        uy = y0 + l - 7.3 if usb_dir > 0 else y0
        usb = box(x0 - 4.5, x0 + 4.5, uy, uy + 7.3, z0 + pcb, z0 + pcb + 3.2)
    else:
        pcb_box = box(x0, x0 + l, y0 - w / 2, y0 + w / 2, z0, z0 + pcb)
        ux = x0 + l - 7.3 if usb_dir > 0 else x0
        usb = box(ux, ux + 7.3, y0 - 4.5, y0 + 4.5, z0 + pcb, z0 + pcb + 3.2)
    return pcb_box.union(usb)


def rails(x_center, y0, y1, z0, along="y"):
    """主控板下面两根垫条（板子悬空 1.5mm，背面焊点不碰底）。"""
    half = BOARD["w"] / 2 - 1
    if along == "y":
        return (box(x_center - half - 1, x_center - half + 1, y0, y1, z0, z0 + 1.5)
                .union(box(x_center + half - 1, x_center + half + 1, y0, y1, z0, z0 + 1.5)))
    return (box(y0, y1, x_center - half - 1, x_center - half + 1, z0, z0 + 1.5)
            .union(box(y0, y1, x_center + half - 1, x_center + half + 1, z0, z0 + 1.5)))


def plane_cut(origin, normal, width, height, depth, xdir=(1, 0, 0), rounded=0.0, circle=False):
    """在任意平面上画矩形 / 圆角矩形 / 圆，沿法线反方向（往里）拉伸 depth，返回实体。"""
    workplane = cq.Workplane(cq.Plane(origin=origin, xDir=xdir, normal=normal))
    if circle:
        return workplane.circle(width / 2).extrude(-depth)
    if rounded:
        sketch = cq.Sketch().rect(width, height).vertices().fillet(rounded)
        return workplane.placeSketch(sketch).extrude(-depth)
    return workplane.rect(width, height).extrude(-depth)


def rotate_x(point, degrees):
    a = math.radians(degrees)
    x, y, z = point
    return (x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a))


# ---------- 5 个造型家族 ----------

def wedge(v, c):
    """小显示器造型：前面板后仰，屏模块从里面贴在前面板上，主控平躺在底部，USB 从后盖出。"""
    t = math.radians(c.get("tilt_deg", 15))
    pcb_w, pcb_h = c["module_pcb"]
    mod_t = c.get("module_thickness", 4.0)
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    gw, gh = c.get("module_glass", (aw + 2.0, ah + 4.0))
    floor_t = MAGNET[1] + 0.6
    W = pcb_w + 2 * (WALL + CLR)
    H = floor_t + CLR + pcb_h * math.cos(t) + WALL + 3
    board_top = floor_t + 1.5 + BOARD["pcb"] + BOARD["parts"]
    module_back = (WALL + mod_t) / math.cos(t) + board_top * math.tan(t) + 1
    D = max(module_back + BOARD["l"] + 0.5 + WALL, H * math.tan(t) + 12)
    profile = [(0, 0), (D, 0), (D, H), (H * math.tan(t), H)]

    outer = cq.Workplane("YZ").polyline(profile).close().extrude(W).translate((-W / 2, 0, 0))
    inner = (cq.Workplane("YZ").polyline(profile).close().offset2D(-WALL)
             .extrude(W - 2 * WALL).translate((-W / 2 + WALL, 0, 0)))
    shell = outer.cut(inner).union(box(-W / 2, W / 2, 0, D, 0, floor_t).intersect(outer))
    # 后面开口，装后盖。
    shell = shell.cut(box(-W / 2 + WALL, W / 2 - WALL, D - WALL - 0.1, D + 1, floor_t, H - WALL))
    # 后盖的两颗螺丝柱。
    boss_x, boss_z = W / 2 - WALL - 2.8, floor_t + 3.0
    for sx in (-1, 1):
        boss = (cq.Workplane("XZ").workplane(offset=-(D - WALL - 7)).center(sx * boss_x, boss_z)
                .circle(2.8).extrude(-7))
        hole = (cq.Workplane("XZ").workplane(offset=-(D - WALL - 7)).center(sx * boss_x, boss_z)
                .circle(0.85).extrude(-7.5))
        shell = shell.union(boss).cut(hole)
    # 主控垫条。
    by1 = D - WALL - 0.5
    by0 = by1 - BOARD["l"]
    shell = shell.union(rails(0, by0, by1, floor_t))

    # 前面板：可视窗 + 玻璃定位凹槽。u 是沿前面板从底边往上的距离。
    n = (0, -math.cos(t), math.sin(t))
    up = (0, math.sin(t), math.cos(t))

    def face(u, depth=0.0):
        return (0, u * math.sin(t) + depth * math.cos(t), u * math.cos(t) - depth * math.sin(t))

    u_bottom = (floor_t + WALL * math.sin(t)) / math.cos(t)
    u_pcb = u_bottom + CLR + pcb_h / 2
    u_active = u_pcb + c.get("active_offset", 0.0)
    u_glass = u_pcb + c.get("glass_offset", c.get("active_offset", 0.0))
    shell = shell.cut(plane_cut(face(u_active, -0.5), n, aw + 1.0, ah + 1.0, WALL + 1.0))
    recess = cq.Workplane(cq.Plane(face(u_glass, WALL), (1, 0, 0), n)).rect(gw + 0.4, gh + 0.4).extrude(0.8)
    shell = shell.cut(recess)

    # 后盖：带 USB 口和两个螺丝孔。
    bw, bz0, bz1 = W - 2 * WALL - 0.4, floor_t + 0.2, H - WALL - 0.2
    back = box(-bw / 2, bw / 2, D - WALL, D, bz0, bz1)
    usb_z = floor_t + 1.5 + BOARD["pcb"] + 1.6
    back = back.cut(plane_cut((0, D + 0.5, usb_z), (0, 1, 0), USB[0], USB[1], WALL + 1.0, rounded=2.0))
    for sx in (-1, 1):
        back = back.cut(plane_cut((sx * boss_x, D + 0.5, boss_z), (0, 1, 0), 2.3, 2.3, WALL + 1.0,
                                  circle=True))

    module = cq.Workplane(cq.Plane(face(u_pcb, WALL), (1, 0, 0), n)).rect(pcb_w, pcb_h).extrude(-mod_t)
    board = board_visual(0, by0, floor_t + 1.5, "y", +1)
    screen = {"center": face(u_active, WALL - 0.8 - 0.05), "normal": n, "up": up,
              "width": aw, "height": ah, "display": "surface"}
    parts = [("shell", shell, "底面朝下直接打，前面板后仰 15°，不用支撑；屏窗上沿是桥接"),
             ("back", back, "平放，外面朝下")]
    visual = [("module", module, "#1D2633", 1.0), ("board", board, "#1F5E8C", 1.0)]
    return parts, visual, screen


def pebble(v, c):
    """nano：躺在桌上的小斜块，顶面朝你倾斜。一体板从后面的开口滑进去，
    贴着顶面躺在两条侧边托条上，USB 口正好露在后面开口里，线直接插。一个零件，不用螺丝。"""
    a = math.radians(c.get("tilt_deg", 20))
    bw, bl, bt = c["board"]
    aw, ah = c["oled_active"]
    W = bw + 2 * (WALL + CLR)
    top_len = bl + CLR + WALL + WALL / math.cos(a)
    L = top_len * math.cos(a)
    h_front = WALL + bt / math.cos(a) + 1.8 + 1.0  # 前端：顶皮 + 板厚 + 托条 + 底皮
    h_back = h_front + L * math.tan(a)
    profile = [(0, 0), (L, 0), (L, h_back), (0, h_front)]
    outer = cq.Workplane("YZ").polyline(profile).close().extrude(W).translate((-W / 2, 0, 0))
    inner = (cq.Workplane("YZ").polyline(profile).close().offset2D(-WALL)
             .extrude(W - 2 * WALL).translate((-W / 2 + WALL, 0, 0)))
    shell = outer.cut(inner)

    n = (0, -math.sin(a), math.cos(a))        # 顶面外法线
    along = (0, math.cos(a), math.sin(a))     # 沿顶面往后

    def top(s, depth=0.0):  # 顶面上离前沿 s 的点，再往里 depth
        return (0, s * along[1] - depth * n[1], h_front + s * along[2] - depth * n[2])

    s0 = WALL / math.cos(a) + CLR          # 板子前沿（顶在前壁上）
    s_mid = s0 + bl / 2
    # 两条托条：贴着左右侧壁，托住板子两边。
    for sx in (-1, 1):
        inner_wall = W / 2 - WALL
        ledge_w = inner_wall - (bw / 2 - 1.5)
        ledge = (cq.Workplane(cq.Plane(top(s_mid, WALL + bt + CLR), (1, 0, 0), n))
                 .center(sx * (inner_wall - ledge_w / 2), 0).rect(ledge_w, bl + 4).extrude(-1.8))
        shell = shell.union(ledge.intersect(outer))
    # 后面开口：板子从这里滑进去，USB 口也从这里插线。
    z_top = top(top_len, WALL)[2] + 0.4
    z_bottom = z_top - bt / math.cos(a) - 0.8
    shell = shell.cut(box(-(bw / 2 + CLR), bw / 2 + CLR, L - WALL - 0.5, L + 1, z_bottom, z_top))
    # 屏窗。
    s_active = s0 + c.get("oled_from_front", 4.0) + ah / 2
    shell = shell.cut(plane_cut(top(s_active, -0.5), n, aw + 0.6, ah + 0.6, WALL + 1.0))
    # 两颗磁铁：后半部底下够高，放两根小柱子。
    for sx in (-1, 1):
        shell = shell.union(box(sx * 6 - 4.5, sx * 6 + 4.5, L - WALL - 12, L - WALL - 3, 0, MAGNET[1] + 0.8))
    shell = magnets_from_bottom(shell, [(sx * 6, L - WALL - 7.5) for sx in (-1, 1)])

    board = (cq.Workplane(cq.Plane(top(s_mid, WALL), along, n)).rect(bl, bw).extrude(-bt))
    screen = {"center": top(s_active, WALL - 0.05), "normal": n, "up": along,
              "width": aw, "height": ah, "display": "surface"}
    parts = [("shell", shell, "侧放打印（左侧面贴床）：外形是侧面轮廓拉出来的，不用支撑；屏窗是一小段桥接")]
    visual = [("board", board, "#1F5E8C", 1.0)]
    return parts, visual, screen


def glass_stand(v, c):
    """透明屏：底座藏主控和转接板，顶上一条窄缝把玻璃竖着夹住。"""
    gw, gh, gt = c["glass"]
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    adapter = c["adapter"]
    W = max(gw + 2 * (WALL + 8), adapter[0] + BOARD["l"] + 2 * WALL + 4)
    D = max(adapter[1], BOARD["w"]) + 2 * (WALL + CLR) + 2
    H, top, plate_t, ledge, slot_y = 18.0, 2.4, MAGNET[1] + 0.8, 2.1, -2.0
    shell = box(-W / 2, W / 2, -D / 2, D / 2, 0, H).cut(
        box(-W / 2 + WALL, W / 2 - WALL, -D / 2 + WALL, D / 2 - WALL, -1, H - top))
    for sx in (-1, 1):  # 玻璃两端的托块
        x_in, x_out = sx * (gw / 2 - 6), sx * (gw / 2 + 1.5)
        shell = shell.union(box(min(x_in, x_out), max(x_in, x_out), slot_y - 4, slot_y + 4,
                                H - top - ledge, H - top))
    shell = shell.cut(box(-(gw / 2 + 0.3), gw / 2 + 0.3, slot_y - (gt / 2 + 0.2), slot_y + gt / 2 + 0.2,
                          H - top - ledge, H + 1))
    usb_z = plate_t + 1.5 + BOARD["pcb"] + 1.6
    shell = shell.cut(plane_cut((W / 2 + 0.5, 0, usb_z), (1, 0, 0), USB[0], USB[1], WALL + 1.0,
                                xdir=(0, 1, 0), rounded=2.0))
    pw, pd = W - 2 * WALL - 0.4, D - 2 * WALL - 0.4
    plate = box(-pw / 2, pw / 2, -pd / 2, pd / 2, 0, plate_t)
    plate = magnets_from_bottom(plate, [(sx * (pw / 2 - 6), sy * (pd / 2 - 5))
                                        for sx in (-1, 1) for sy in (-1, 1)])
    bx1 = W / 2 - WALL - 0.5
    bx0 = bx1 - BOARD["l"]
    plate = plate.union(rails(0, bx0, bx1, plate_t, along="x"))

    glass_z0 = H - top - ledge
    glass = box(-gw / 2, gw / 2, slot_y - gt / 2, slot_y + gt / 2, glass_z0, glass_z0 + gh)
    adapter_vis = box(-W / 2 + WALL + 1, -W / 2 + WALL + 1 + adapter[0], -adapter[1] / 2, adapter[1] / 2,
                      plate_t + 2, plate_t + 2 + adapter[2])
    board = board_visual(bx0, 0, plate_t + 1.5, "x", +1)
    z_active = glass_z0 + c.get("active_from_bottom", (gh - ah) / 2) + ah / 2
    screen = {"center": (0, slot_y - gt / 2 - 0.05, z_active), "normal": (0, -1, 0), "up": (0, 0, 1),
              "width": aw, "height": ah, "display": "glass"}
    parts = [("base", shell, "倒过来打（顶面贴床），玻璃缝朝下，不用支撑"),
             ("plate", plate, "平放，垫条朝上")]
    visual = [("glass", glass, "#BFE7F5", 0.25), ("adapter", adapter_vis, "#1D2633", 1.0),
              ("board", board, "#1F5E8C", 1.0)]
    return parts, visual, screen


def holo_cube(v, c):
    """仿 HoloCubic：底座里屏幕朝上，上面放 25.4mm 分光棱镜，画面浮在棱镜里。"""
    pcb_w, pcb_l = c["module_pcb"]
    mod_t = c.get("module_thickness", 4.0)
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    prism = v.get("prism_mm", 25.4)
    W = max(pcb_w + 2 * (WALL + CLR), prism + 0.6 + 2 * 2.0)
    D = pcb_l + 2 * (WALL + CLR)
    top, plate_t = 4.0, MAGNET[1] + 0.8
    H = plate_t + 1.5 + BOARD["pcb"] + BOARD["parts"] + 2 + mod_t + top
    ya = c.get("active_offset", 0.0)
    shell = box(-W / 2, W / 2, -D / 2, D / 2, 0, H).cut(
        box(-W / 2 + WALL, W / 2 - WALL, -D / 2 + WALL, D / 2 - WALL, -1, H - top))
    shell = shell.cut(box(-(prism + 0.6) / 2, (prism + 0.6) / 2, ya - (prism + 0.6) / 2,
                          ya + (prism + 0.6) / 2, H - 3.0, H + 1))
    shell = shell.cut(box(-(aw + 0.4) / 2, (aw + 0.4) / 2, ya - (ah + 0.4) / 2, ya + (ah + 0.4) / 2,
                          H - top - 1, H))
    usb_z = plate_t + 1.5 + BOARD["pcb"] + 1.6
    shell = shell.cut(plane_cut((0, D / 2 + 0.5, usb_z), (0, 1, 0), USB[0], USB[1], WALL + 1.0,
                                rounded=2.0))
    pw, pd = W - 2 * WALL - 0.4, D - 2 * WALL - 0.4
    plate = box(-pw / 2, pw / 2, -pd / 2, pd / 2, 0, plate_t)
    plate = magnets_from_bottom(plate, [(sx * (pw / 2 - 5), sy * (pd / 2 - 5))
                                        for sx in (-1, 1) for sy in (-1, 1)])
    by1 = D / 2 - WALL - 0.5
    by0 = by1 - BOARD["l"]
    plate = plate.union(rails(0, by0, by1, plate_t))

    module = box(-pcb_w / 2, pcb_w / 2, -pcb_l / 2, pcb_l / 2, H - top - mod_t, H - top)
    prism_vis = box(-prism / 2, prism / 2, ya - prism / 2, ya + prism / 2, H - 3.0, H - 3.0 + prism)
    board = board_visual(0, by0, plate_t + 1.5, "y", +1)
    screen = {"center": (0, ya, H - 3.0 + prism / 2), "normal": (0, -1, 0), "up": (0, 0, 1),
              "width": aw, "height": ah, "display": "holo"}
    parts = [("base", shell, "倒过来打（顶面贴床），棱镜座朝下，不用支撑"),
             ("plate", plate, "平放，垫条朝上")]
    visual = [("prism", prism_vis, "#D9F2FA", 0.22), ("module", module, "#1D2633", 1.0),
              ("board", board, "#1F5E8C", 1.0)]
    return parts, visual, screen


def round_puck(v, c):
    """圆形仪表盘：圆盘后仰，下面一块小底座（藏磁铁），USB 从右侧出。"""
    tilt = c.get("tilt_deg", 15)
    pcb_d = c["module_pcb_d"]
    mod_t = c.get("module_thickness", 4.0)
    active_d = v["active_area_mm"]["width"]
    glass_d = c.get("glass_d", active_d + 3)
    R = pcb_d / 2 + WALL + CLR + 0.5
    y_board = WALL + mod_t + 1.0
    usb_y = y_board + BOARD["pcb"] + 1.6
    T = max(usb_y + USB[1] / 2 + 2.0 + 0.5, WALL + mod_t + 1 + BOARD["pcb"] + BOARD["parts"] + 1 + 2.0)

    def disc(radius, y0, y1):  # 轴沿 Y 的圆柱
        return cq.Workplane("XZ").workplane(offset=-y0).circle(radius).extrude(-(y1 - y0))

    shell = disc(R, 0, T).cut(disc(R - WALL, WALL, T + 1))
    shell = shell.cut(disc((active_d + 1.0) / 2, -1, WALL + 1))
    shell = shell.cut(disc(glass_d / 2 + 0.2, WALL - 0.8, WALL + 0.01))
    shell = shell.cut(box(R - WALL - 2, R + 1, usb_y - USB[1] / 2, usb_y + USB[1] / 2,
                          -USB[0] / 2, USB[0] / 2))  # 右侧 USB 口
    cover = disc(R - WALL - 0.2, T - 2.0, T)
    module = disc(pcb_d / 2, WALL, WALL + mod_t)
    # 主控板竖着贴在屏模块后面（板面朝后），USB 口朝右。先平放画好，再绕 X 轴转 -90° 立起来。
    board = board_visual(-BOARD["l"] / 2, 0, 0, "x", +1).rotate((0, 0, 0), (1, 0, 0), -90)
    board = board.translate((0, y_board, 0))

    def place(solid, lift):
        return solid.rotate((0, 0, 0), (1, 0, 0), -tilt).translate((0, 0, lift))

    tilted = shell.rotate((0, 0, 0), (1, 0, 0), -tilt)
    bb = tilted.val().BoundingBox()
    foot_h = MAGNET[1] + 4.0
    lift = foot_h - 1.2 - bb.zmin
    shell = place(shell, lift)
    bb = shell.val().BoundingBox()
    foot = box(-R * 0.62, R * 0.62, bb.ymin + 1.5, bb.ymax - 1.5, 0, foot_h)
    foot = magnets_from_bottom(foot, [(sx * R * 0.38, sy * (bb.ymax - bb.ymin) * 0.22 + (bb.ymin + bb.ymax) / 2)
                                      for sx in (-1, 1) for sy in (-1, 1)])
    shell = shell.union(foot)
    cover = place(cover, lift)
    module = place(module, lift)
    board = place(board, lift)
    center = rotate_x((0, WALL - 0.8 - 0.05, 0), -tilt)
    screen = {"center": (center[0], center[1], center[2] + lift),
              "normal": rotate_x((0, -1, 0), -tilt), "up": rotate_x((0, 0, 1), -tilt),
              "width": active_d, "height": active_d, "display": "surface", "round": True}
    parts = [("shell", shell, "底座朝下直接打；圆窗上沿有一段悬空，可以加一点支撑或接受轻微下垂"),
             ("cover", cover, "平放")]
    visual = [("module", module, "#1D2633", 1.0), ("board", board, "#1F5E8C", 1.0)]
    return parts, visual, screen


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


def build(key, variant):
    c = variant["case"]
    parts, visual, screen = FAMILIES[c["family"]](variant, c)
    out = HERE / key
    out.mkdir(parents=True, exist_ok=True)
    records, assembly = [], cq.Assembly(name=f"cue-mini-{key}")
    total_g = total_h = 0.0
    for name, solid, orientation in parts:
        cq.exporters.export(solid, str(out / f"{name}.stl"), tolerance=0.05, angularTolerance=0.15)
        volume = solid.val().Volume()
        grams = volume / 1000 * PLA_DENSITY
        hours = volume / FLOW_MM3_S / 3600
        total_g += grams
        total_h += hours
        records.append({"name": name, "file": f"{name}.stl", "mesh": mesh_json(out / f"{name}.stl"),
                        "orientation": orientation,
                        "size_mm": size_of(solid), "volume_cm3": round(volume / 1000, 2),
                        "grams": round(grams, 1), "print_h": round(hours, 2)})
        assembly.add(solid, name=name, color=cq.Color(0.93, 0.93, 0.9))
    visuals = []
    for name, solid, color, opacity in visual:
        cq.exporters.export(solid, str(out / f"vis_{name}.stl"), tolerance=0.05, angularTolerance=0.15)
        visuals.append({"name": name, "file": f"vis_{name}.stl", "mesh": mesh_json(out / f"vis_{name}.stl"),
                        "color": color, "opacity": opacity})
    assembly.export(str(out / "case.step"))
    everything = parts[0][1]
    for _, solid, _ in parts[1:]:
        everything = everything.union(solid)
    info = {
        "variant": key, "family": c["family"], "parts": records, "visual": visuals,
        "screen": {k: (list(map(lambda x: round(x, 3), value)) if isinstance(value, tuple) else value)
                   for k, value in screen.items()},
        "overall_mm": size_of(everything),
        "print_total": {"grams": round(total_g, 1), "hours": round(total_h, 2),
                        "method": f"体积 ÷ {FLOW_MM3_S:g} mm³/s 估算，PLA 1.24 g/cm³；以切片软件为准"},
        "measure_first": c.get("measure", []),
        "settings": "PLA，0.2mm 层高，3 圈壁，15% 填充；屏窗和孔位按 0.3mm 间隙留好",
    }
    (out / "case.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return info, parts, visual, screen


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
