r"""Cue Mini 尺寸图：从 case.py 同一套 CAD 实体投影出视图（实线 = 看得见的边，虚线 = 被挡住的边），
标上尺寸，存成 DXF（任何 CAD 软件都能打开、能量）和 SVG（网页上看）。

运行：D:\conda\envs\cad\python.exe mini/hw/drawings.py [--variant square]
输出：mini/hw/<款>/drawing_display.{dxf,svg}（屏 / 一体板）、drawing_case.{dxf,svg}（外壳），
      mini/hw/drawings/supermini.{dxf,svg}（6 款共用的主控板）。

颜色：深色尺寸 = 卖家 / 厂家图纸上的数；橙色、带 ≈ 的 = 文字规格推算或估计的，到货先用卡尺量。
哪些是估计的，写在 variants.json 每款 case 字段的 "estimated" 里。
"""

import argparse
import json
import sys
from pathlib import Path

import cadquery as cq
import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext, config, layout, svg
from ezdxf.enums import TextEntityAlignment
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepLib import BRepLib
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

import case as C

HERE = Path(__file__).resolve().parent
SHARED = HERE / "drawings"
INK, GREY, EST, BLUE = (52, 50, 46), (150, 146, 138), (200, 118, 36), (92, 122, 160)
PAPER = "#FBFAF7"

# 视图方向：(朝向看图的人的方向, 图上 x 轴)。图上 y 轴 = 前者 × 后者。
FRONT_OF_MODULE = ((0, 0, 1), (1, 0, 0))     # 屏模块正面（看玻璃）：图上 (x, y)
SIDE_OF_MODULE = ((-1, 0, 0), (0, 0, 1))     # 从左边看：图上 (z, y)，玻璃在右
BOARD_TOP = ((0, 0, 1), (1, 0, 0))           # 主控板元件面：图上 (x, y)
BOARD_SIDE = ((0, -1, 0), (1, 0, 0))         # 主控板侧面：图上 (x, z)
CASE_FRONT = ((0, -1, 0), (1, 0, 0))         # 外壳正面：图上 (x, z)
CASE_LEFT = ((-1, 0, 0), (0, -1, 0))         # 外壳左侧：图上 (-y, z)，正面在右
CASE_TOP = ((0, 0, 1), (1, 0, 0))            # 外壳俯视：图上 (x, y)，后面在上


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def to2d(point, view):
    direction, xdir = view
    ydir = cross(direction, xdir)
    return (sum(p * q for p, q in zip(point, xdir)), sum(p * q for p, q in zip(point, ydir)))


def project(shape, view):
    """正投影（隐藏线消除）：返回 (看得见的线, 被挡住的线)，每条线是图上的点列。光滑过渡边（圆角的切线边）不画。"""
    direction, xdir = view
    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*direction), gp_Dir(*xdir))))
    hlr.Update()
    hlr.Hide()
    out = HLRBRep_HLRToShape(hlr)

    def lines(compounds):
        result = []
        for compound in compounds:
            if compound.IsNull():
                continue
            BRepLib.BuildCurves3d_s(compound, 1e-6)
            for edge in cq.Shape.cast(compound).Edges():
                curve = BRepAdaptor_Curve(edge.wrapped)
                points = GCPnts_QuasiUniformDeflection(curve, 0.005, curve.FirstParameter(), curve.LastParameter())
                if points.IsDone() and points.NbPoints() >= 2:
                    result.append([(points.Value(i).X(), points.Value(i).Y())
                                   for i in range(1, points.NbPoints() + 1)])
        return result

    return lines([out.VCompound(), out.OutLineVCompound()]), lines([out.HCompound(), out.OutLineHCompound()])


def compound(solids):
    return cq.Compound.makeCompound([s.findSolid() if isinstance(s, cq.Workplane) else s for s in solids])


class Sheet:
    """一张图：若干视图 + 尺寸 + 文字。坐标就是真实毫米（1:1 画，出图时再缩放）。"""

    def __init__(self, title, text_h):
        self.doc = ezdxf.new("R2010", setup=True, units=ezdxf.units.MM)
        self.msp = self.doc.modelspace()
        self.h = text_h
        self.title = title
        doc = self.doc
        doc.styles.add("CN", font="Deng.ttf")
        doc.linetypes.add("DASH", pattern=[text_h * 1.4, text_h * 0.9, -text_h * 0.5], description="__ __")
        for name, color, weight, linetype in (("outline", INK, 35, "Continuous"), ("hidden", GREY, 18, "DASH"),
                                              ("active", BLUE, 18, "DASH"), ("dim", INK, 13, "Continuous"),
                                              ("estimate", EST, 13, "Continuous"), ("text", INK, 13, "Continuous"),
                                              ("note", GREY, 13, "Continuous")):
            layer = doc.layers.add(name)
            layer.rgb = color
            layer.dxf.lineweight = weight
            layer.dxf.linetype = linetype
        style = doc.dimstyles.new("CUE")
        for key, value in {"dimtxt": text_h, "dimasz": text_h * 0.75, "dimexe": text_h * 0.5,
                           "dimexo": text_h * 0.4, "dimgap": text_h * 0.3, "dimdec": 2, "dimtad": 1,
                           "dimtxsty": "CN", "dimzin": 8, "dimclrd": 256, "dimclre": 256, "dimclrt": 256,
                           "dimtih": 0, "dimtoh": 0}.items():
            style.dxf.set(key, value)
        self.cursor_y = 0.0

    def view(self, shape, view, origin, label=None, label_gap=1.2):
        """把实体按 view 投影，放到图上 origin（视图坐标原点落在这里）；返回把 3D 点换成图上点的函数和范围。"""
        visible, hidden = project(shape, view)
        ox, oy = origin
        for points, layer in [(p, "hidden") for p in hidden] + [(p, "outline") for p in visible]:
            self.msp.add_lwpolyline([(x + ox, y + oy) for x, y in points], dxfattribs={"layer": layer})
        xs = [x for line in visible + hidden for x, _ in line]
        ys = [y for line in visible + hidden for _, y in line]
        box = (min(xs) + ox, min(ys) + oy, max(xs) + ox, max(ys) + oy)
        if label:
            self.text(label, ((box[0] + box[2]) / 2, box[3] + self.h * label_gap), center=True, size=self.h * 1.1)
        return (lambda point: tuple(a + b for a, b in zip(to2d(point, view), origin))), box

    def bounds_of(self, shape, view):
        visible, hidden = project(shape, view)
        xs = [x for line in visible + hidden for x, _ in line]
        ys = [y for line in visible + hidden for _, y in line]
        return min(xs), min(ys), max(xs), max(ys)

    def _layer(self, estimated):
        return "estimate" if estimated else "dim"

    def hdim(self, p1, p2, y, estimated=False, text="<>"):
        dim = self.msp.add_linear_dim(base=(p1[0], y), p1=p1, p2=p2, angle=0, dimstyle="CUE",
                                      text=("≈" + text) if estimated else text,
                                      dxfattribs={"layer": self._layer(estimated)})
        dim.render()

    def vdim(self, p1, p2, x, estimated=False, text="<>"):
        dim = self.msp.add_linear_dim(base=(x, p1[1]), p1=p1, p2=p2, angle=90, dimstyle="CUE",
                                      text=("≈" + text) if estimated else text,
                                      dxfattribs={"layer": self._layer(estimated)})
        dim.render()

    def diameter(self, center, radius, angle=45, estimated=False, text="Ø<>"):
        dim = self.msp.add_diameter_dim(center=center, radius=radius, angle=angle, dimstyle="CUE",
                                        text=("≈" + text) if estimated else text,
                                        dxfattribs={"layer": self._layer(estimated)})
        dim.render()

    def rect(self, center, width, height, layer="active"):
        x, y = center
        self.msp.add_lwpolyline([(x - width / 2, y - height / 2), (x + width / 2, y - height / 2),
                                 (x + width / 2, y + height / 2), (x - width / 2, y + height / 2)],
                                close=True, dxfattribs={"layer": layer})

    def circle(self, center, radius, layer="active"):
        self.msp.add_circle(center, radius, dxfattribs={"layer": layer})

    def text(self, value, position, center=False, size=None, layer="text"):
        entity = self.msp.add_text(value, height=size or self.h, dxfattribs={"style": "CN", "layer": layer})
        entity.set_placement(position, align=TextEntityAlignment.BOTTOM_CENTER if center
                             else TextEntityAlignment.BOTTOM_LEFT)

    def notes(self, lines, position, size=None):
        x, y = position
        step = (size or self.h) * 1.7
        for index, line in enumerate(lines):
            estimated = line.startswith("≈")
            self.text(line, (x, y - index * step), size=size, layer="estimate" if estimated else "note")

    def save(self, stem):
        stem.parent.mkdir(parents=True, exist_ok=True)
        lo_x, lo_y, hi_x, hi_y = self._extent()
        self.text(self.title, (lo_x, lo_y - self.h * 3.2), size=self.h * 1.15)
        self.text("单位 mm · 实线 = 看得见的边，虚线 = 被挡住的边，蓝色虚线 = 屏幕可视区 · "
                  "深色尺寸来自图纸，橙色 ≈ 是推算 / 估计（到货先量）",
                  (lo_x, lo_y - self.h * 5.0), size=self.h * 0.8, layer="note")
        self.doc.saveas(stem.with_suffix(".dxf"))
        backend = svg.SVGBackend()
        settings = config.Configuration(background_policy=config.BackgroundPolicy.CUSTOM,
                                        custom_bg_color=PAPER, color_policy=config.ColorPolicy.COLOR,
                                        min_lineweight=0.12, lineweight_scaling=1.6)
        Frontend(RenderContext(self.doc), backend, config=settings).draw_layout(self.msp)
        page = layout.Page(0, 0, layout.Units.mm, margins=layout.Margins.all(self.h * 2))
        stem.with_suffix(".svg").write_text(backend.get_string(page), encoding="utf-8")

    def _extent(self):
        from ezdxf import bbox
        box = bbox.extents(self.msp)
        return box.extmin.x, box.extmin.y, box.extmax.x, box.extmax.y


# ---------- 屏模块 ----------

def est(c, key):
    return key in c.get("estimated", [])


def stack_note(c):
    glass_t, tape_t, pcb_t, parts_t, total = C.stack_of(c)
    mark = "≈" if any(est(c, k) for k in ("glass_t", "tape_t", "pcb_t", "parts_t")) else ""
    return f"{mark}厚度：玻璃 {glass_t:g} + 胶 {tape_t:g} + PCB {pcb_t:g} + 背面元件 {parts_t:g} = {total:g}"


def rect_module_sheet(key, v):
    c = v["case"]
    h = 1.5
    sheet = Sheet(f"{v['name']} · 屏模块 {v['display']}（{v['width']}×{v['height']}，{v['driver']}）", h)
    shape = compound([solid for _, solid, _ in C.rect_module(c)])
    pw, ph = c["module_pcb"]
    gw, gh = c["module_glass"]
    gdy = c.get("glass_offset", 0.0)
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    ay = c.get("active_offset", 0.0)
    f, _ = sheet.view(shape, FRONT_OF_MODULE, (0, 0), "正面（看玻璃）", label_gap=8.5)
    sheet.rect(f((0, ay, 0)), aw, ah)
    # 外框尺寸
    sheet.hdim(f((-pw / 2, -ph / 2, 0)), f((pw / 2, -ph / 2, 0)), -ph / 2 - h * 4.5, est(c, "module_pcb"))
    sheet.vdim(f((-pw / 2, -ph / 2, 0)), f((-pw / 2, ph / 2, 0)), -pw / 2 - h * 6.5, est(c, "module_pcb"))
    sheet.hdim(f((-gw / 2, gdy + gh / 2, 0)), f((gw / 2, gdy + gh / 2, 0)), ph / 2 + h * 2.5, est(c, "module_glass"))
    sheet.vdim(f((gw / 2, gdy - gh / 2, 0)), f((gw / 2, gdy + gh / 2, 0)), pw / 2 + h * 3.0, est(c, "module_glass"))
    sheet.hdim(f((-aw / 2, ay + ah / 2, 0)), f((aw / 2, ay + ah / 2, 0)), ph / 2 + h * 5.2, est(c, "active_area"))
    sheet.vdim(f((aw / 2, ay - ah / 2, 0)), f((aw / 2, ay + ah / 2, 0)), pw / 2 + h * 6.2, est(c, "active_area"))
    # 可视区下沿离 PCB 下沿（排针那头）——外壳开窗位置就靠它
    sheet.vdim(f((-aw / 2, -ph / 2, 0)), f((-aw / 2, ay - ah / 2, 0)), -pw / 2 - h * 3.0, est(c, "active_offset"))
    holes = c.get("holes")
    if holes:
        sx, sy = holes["spacing"]
        sheet.hdim(f((-sx / 2, -sy / 2, 0)), f((sx / 2, -sy / 2, 0)), -ph / 2 - h * 2.2, est(c, "holes"))
        sheet.vdim(f((sx / 2, -sy / 2, 0)), f((sx / 2, sy / 2, 0)), pw / 2 + h * 9.4, est(c, "holes"))
        sheet.diameter(f((sx / 2, sy / 2, 0)), holes["d"] / 2, angle=45, estimated=est(c, "holes"), text="4×Ø<>")
    n = c.get("header_pins", 8)
    # 侧面
    x_side = pw / 2 + h * 16 - sheet.bounds_of(shape, SIDE_OF_MODULE)[0]
    s, box = sheet.view(shape, SIDE_OF_MODULE, (x_side, 0), "侧面", label_gap=5.5)
    glass_t, tape_t, pcb_t, parts_t, total = C.stack_of(c)
    thick = any(est(c, k) for k in ("glass_t", "tape_t", "pcb_t", "parts_t"))
    sheet.hdim(s((0, -ph / 2, -total)), s((0, -ph / 2, 0)), -ph / 2 - h * 4.5, thick)
    sheet.hdim(s((0, gdy + gh / 2, -glass_t)), s((0, gdy + gh / 2, 0)), ph / 2 + h * 2.5, est(c, "glass_t"))
    sheet.notes([f"排针 {n} 针，间距 2.54，在模块下边",
                 stack_note(c)] + [f"≈{item}" for item in c.get("measure", [])[:2]],
                (-pw / 2 - h * 6.5, -ph / 2 - h * 9))
    return sheet


def round_module_sheet(key, v):
    c = v["case"]
    h = 1.5
    sheet = Sheet(f"{v['name']} · 圆形屏模块 {v['display']}（{v['width']}×{v['height']}，{v['driver']}）", h)
    shape = compound([solid for _, solid, _ in C.round_module(c)])
    r = c["module_pcb_d"] / 2
    tw, th = c["tail"]
    bottom = -(c["module_len"] - r)
    ad = v["active_area_mm"]["width"]
    f, _ = sheet.view(shape, FRONT_OF_MODULE, (0, 0), "正面（看玻璃）", label_gap=3)
    sheet.circle(f((0, 0, 0)), ad / 2)
    sheet.diameter(f((0, 0, 0)), r, angle=35, estimated=est(c, "module_pcb_d"), text="PCB Ø<>")
    sheet.diameter(f((0, 0, 0)), c["glass_d"] / 2, angle=145, estimated=est(c, "glass_d"), text="玻璃 Ø<>")
    sheet.diameter(f((0, 0, 0)), ad / 2, angle=215, estimated=est(c, "active_area"), text="可视 Ø<>")
    sheet.hdim(f((-tw / 2, bottom, 0)), f((tw / 2, bottom, 0)), bottom - h * 4.5, est(c, "tail"))
    sheet.vdim(f((-r, bottom, 0)), f((-r, r, 0)), -r - h * 4, est(c, "module_len"))
    sheet.vdim(f((tw / 2, bottom, 0)), f((tw / 2, bottom + th, 0)), r + h * 3, est(c, "tail"))
    hx, hy = c["holes"]["spacing_x"] / 2, bottom + c["holes"]["from_bottom"]
    sheet.hdim(f((-hx, hy, 0)), f((hx, hy, 0)), bottom - h * 2.2, est(c, "holes"))
    sheet.diameter(f((hx, hy, 0)), c["holes"]["d"] / 2, angle=-30, estimated=est(c, "holes"), text="2×Ø<>")
    x_side = r + h * 14 - sheet.bounds_of(shape, SIDE_OF_MODULE)[0]
    s, _ = sheet.view(shape, SIDE_OF_MODULE, (x_side, 0), "侧面")
    glass_t, tape_t, pcb_t, parts_t, total = C.stack_of(c)
    sheet.hdim(s((0, bottom, -total)), s((0, bottom, 0)), bottom - h * 4.5,
               any(est(c, k) for k in ("glass_t", "tape_t", "pcb_t", "parts_t")))
    sheet.notes([f"排针 {c.get('header_pins', 8)} 针，间距 2.54，在尾巴下边", stack_note(c)],
                (-r - h * 4, bottom - h * 9))
    return sheet


def transparent_sheet(key, v):
    """1.51 寸透明 OLED：玻璃 + 排线 + 转接板（转接板单独画在右边）。"""
    c = v["case"]
    h = 1.5
    sheet = Sheet(f"{v['name']} · 透明屏 {v['display']}（{v['width']}×{v['height']}，{v['driver']}）", h)
    gw, gh, gt = c["glass"]
    aw, ah = v["active_area_mm"]["width"], v["active_area_mm"]["height"]
    a0 = c.get("active_from_bottom", 7.6)
    strip = c.get("opaque_strip_mm", 0.0)
    fpc_len = 12.0
    glass = C.box(-gw / 2, gw / 2, 0, gh, -gt, 0)
    fw = c.get("fpc_w", 12.0) / 2
    fpc = C.box(-fw, fw, -fpc_len, 0.5, -gt - 0.12, -gt)
    shape = compound([glass, fpc])
    f, _ = sheet.view(shape, FRONT_OF_MODULE, (0, 0), "玻璃正面", label_gap=8.5)
    sheet.rect(f((0, a0 + ah / 2, 0)), aw, ah)
    if strip:
        sheet.rect(f((0, a0 - strip / 2, 0)), aw, strip, layer="hidden")
    sheet.hdim(f((-gw / 2, gh, 0)), f((gw / 2, gh, 0)), gh + h * 2.5, est(c, "glass"))
    sheet.vdim(f((-gw / 2, 0, 0)), f((-gw / 2, gh, 0)), -gw / 2 - h * 6.5, est(c, "glass"))
    sheet.hdim(f((-aw / 2, a0 + ah, 0)), f((aw / 2, a0 + ah, 0)), gh + h * 5.2, est(c, "active_area"))
    sheet.vdim(f((aw / 2, a0, 0)), f((aw / 2, a0 + ah, 0)), gw / 2 + h * 3.0, est(c, "active_area"))
    sheet.vdim(f((-aw / 2, 0, 0)), f((-aw / 2, a0, 0)), -gw / 2 - h * 3.0, est(c, "active_from_bottom"))
    sheet.hdim(f((-fw, -fpc_len, 0)), f((fw, -fpc_len, 0)), -fpc_len - h * 2.5, est(c, "fpc"))
    x_side = gw / 2 + h * 12 - sheet.bounds_of(shape, SIDE_OF_MODULE)[0]
    s, _ = sheet.view(shape, SIDE_OF_MODULE, (x_side, 0), "侧面", label_gap=5.5)
    sheet.hdim(s((0, gh, -gt)), s((0, gh, 0)), gh + h * 2.5, est(c, "glass"))
    aw_, ad_, at_ = c["adapter"]
    # Waveshare STEP：7 针 PH2.0 座在一头（8.5×18，高 5.6），排线座在另一头（4.5×16.1，离板边 1.5）；
    # 4 个 Ø3 孔，离长边 2.5，孔距 20.5×17.5，孔心离 7 针那头 11.0 / 31.5。
    holes = [(-aw_ / 2 + 11.0, sy * (ad_ / 2 - 2.5)) for sy in (-1, 1)] + \
            [(-aw_ / 2 + 31.5, sy * (ad_ / 2 - 2.5)) for sy in (-1, 1)]
    adapter = C.box(-aw_ / 2, aw_ / 2, -ad_ / 2, ad_ / 2, 0, at_)
    for hx, hy in holes:
        adapter = adapter.cut(C.cyl_z(hx, hy, -1, at_ + 1, 3.0))
    adapter = adapter.union(C.box(-aw_ / 2, -aw_ / 2 + 8.5, -9.0, 9.0, at_, at_ + 5.6))
    adapter = adapter.union(C.box(aw_ / 2 - 1.5 - 4.5, aw_ / 2 - 1.5, -8.05, 8.05, at_, at_ + 2.0))
    x_ad = x_side + h * 12 + aw_ / 2
    y_ad = gh - ad_ / 2
    a, _ = sheet.view(adapter.findSolid(), BOARD_TOP, (x_ad, y_ad), "转接板（俯视）", label_gap=5.5)
    (h1x, h1y), (_, h2y), (h3x, _) = holes[0], holes[1], holes[2]
    sheet.hdim(a((h1x, h2y, 0)), a((h3x, h2y, 0)), y_ad + ad_ / 2 + h * 2.5, est(c, "adapter"))
    sheet.vdim(a((h1x, h1y, 0)), a((h1x, h2y, 0)), x_ad - aw_ / 2 - h * 3, est(c, "adapter"))
    sheet.diameter(a(holes[3] + (0,)), 1.5, angle=40, estimated=est(c, "adapter"), text="4×Ø<>")
    sheet.hdim(a((-aw_ / 2, -ad_ / 2, 0)), a((aw_ / 2, -ad_ / 2, 0)), y_ad - ad_ / 2 - h * 3, est(c, "adapter"))
    sheet.vdim(a((aw_ / 2, -ad_ / 2, 0)), a((aw_ / 2, ad_ / 2, 0)), x_ad + aw_ / 2 + h * 3, est(c, "adapter"))
    sheet.notes([("≈" if est(c, "fpc") else "") + f"排线宽 {2 * fw:g}，插在转接板的连接器上",
                 f"可视区下面 {strip:g} mm 一条不透明的黑边（排线那头）" if strip else "",
                 f"{'≈' if est(c, 'adapter') else ''}转接板 {aw_:g}×{ad_:g}，板厚 {at_:g}"],
                (-gw / 2 - h * 6.5, -fpc_len - h * 7))
    return sheet


def board_sheet(stem, title, items, length, width, usb_out, h=1.3, estimated=(), extra=None):
    """主控板：上面是侧面，下面是元件面（俯视）。items 是 case.py 画的零件，局部坐标：原点在 PCB 底面中心，USB 朝 +x。"""
    sheet = Sheet(title, h)
    shape = compound([solid for _, solid, _ in items])
    top_box = sheet.bounds_of(shape, BOARD_TOP)
    t, _ = sheet.view(shape, BOARD_TOP, (0, 0), "元件面", label_gap=5)
    side_box = sheet.bounds_of(shape, BOARD_SIDE)
    y_side = top_box[3] + h * 9 - side_box[1]
    s, _ = sheet.view(shape, BOARD_SIDE, (0, y_side), "侧面")
    e = lambda key: key in estimated
    sheet.hdim(t((-length / 2, -width / 2, 0)), t((length / 2, -width / 2, 0)), -width / 2 - h * 3, e("size"))
    sheet.vdim(t((-length / 2, -width / 2, 0)), t((-length / 2, width / 2, 0)), -length / 2 - h * 3.5, e("size"))
    sheet.hdim(t((length / 2, width / 2, 0)), t((length / 2 + usb_out, width / 2, 0)), width / 2 + h * 2.5, e("usb"))
    sw, sh, _ = C.USB_SHELL
    pcb_t = 1.0
    sheet.vdim(s((length / 2 + usb_out, 0, 0)), s((length / 2 + usb_out, 0, pcb_t + sh)),
               length / 2 + usb_out + h * 3, e("height"))
    sheet.vdim(s((-length / 2, 0, 0)), s((-length / 2, 0, pcb_t)), -length / 2 - h * 3.5, e("pcb_t"))
    if extra:
        extra(sheet, t, s)
    return sheet


def supermini_sheet():
    b = C.BOARD
    sheet = board_sheet(SHARED / "supermini",
                        "ESP32-S3 SuperMini（6 款共用的主控板）", C.supermini(), b["l"], b["w"], b["usb_out"],
                        estimated=("usb", "height", "pcb_t"))
    sheet.notes(["两边各 8 个焊盘，间距 2.54", "≈USB-C 母座伸出板边的长度、元件高度按照片推算"],
                (-b["l"] / 2 - 1.3 * 3.5, -b["w"] / 2 - 1.3 * 8))
    return sheet


def c3_sheet(key, v):
    c = v["case"]
    bw, bl, bt = c["board"]
    aw, ah = c["oled_active"]

    def extra(sheet, t, s):
        x_active = -bl / 2 + c.get("oled_from_front", 3.0) + ah / 2
        sheet.rect(t((x_active, 0, 0)), ah, aw)
        sheet.hdim(t((-bl / 2, aw / 2, 0)), t((x_active - ah / 2, aw / 2, 0)), bw / 2 + h * 2.5,
                   est(c, "oled_from_front"))
        sheet.notes([f"≈板载 0.42 寸 OLED，可视区 {aw:g}×{ah:g}（{v['width']}×{v['height']}）",
                     f"≈整体厚度按 {bt:g} 留空间"], (-bl / 2 - h * 3.5, -bw / 2 - h * 8))

    h = 1.3
    return board_sheet(HERE / key / "drawing_display", f"{v['name']} · ESP32-C3 0.42 寸 OLED 一体板",
                       C.c3_oled_board(c), bl, bw, 1.0, h=h, estimated=("usb", "height", "pcb_t", "size"),
                       extra=extra)


# ---------- 外壳 ----------

def case_sheet(key, v):
    c = v["case"]
    parts, inside, screen, usb, envelope, _ = C.FAMILIES[c["family"]](v, c)
    shape = compound([solid for _, solid, *_ in parts])
    h = 2.0
    sheet = Sheet(f"{v['name']} · 外壳（{len(parts)} 个打印件，装好的样子）", h)
    front_box = sheet.bounds_of(shape, CASE_FRONT)
    left_box = sheet.bounds_of(shape, CASE_LEFT)
    top_box = sheet.bounds_of(shape, CASE_TOP)
    f, fb = sheet.view(shape, CASE_FRONT, (0, 0), "正面")
    x_left = fb[2] + h * 10 - left_box[0]
    l, lb = sheet.view(shape, CASE_LEFT, (x_left, 0), "左侧")
    y_top = fb[1] - h * 9 - top_box[3]
    t, tb = sheet.view(shape, CASE_TOP, (0, y_top), "俯视（后面朝上）")
    bb = shape.BoundingBox()
    sheet.hdim((fb[0], fb[1]), (fb[2], fb[1]), fb[1] - h * 2.5)
    sheet.vdim((fb[0], fb[1]), (fb[0], fb[3]), fb[0] - h * 3)
    sheet.hdim((lb[0], lb[1]), (lb[2], lb[1]), lb[1] - h * 2.5)
    tilt = c.get("tilt_deg")
    lines = [f"整体 {bb.xlen:.1f} × {bb.ylen:.1f} × {bb.zlen:.1f}（宽 × 深 × 高）"]
    if screen.get("display") == "surface":
        lines.append(f"屏窗 {v['active_area_mm']['width'] + 1.0:g} × {v['active_area_mm']['height'] + 1.0:g}，外口倒角 45°")
    if tilt:
        lines.append(f"屏幕面后仰 {tilt}°")
    lines.append(f"USB-C 口 {C.USB_OPEN[0]:g} × {C.USB_OPEN[1]:g}（全圆头，外沿倒 {C.USB_CHAMFER:g}），母座口退进外表面 {C.USB_RECESS:g}，里面有套筒")
    if c["family"] == "pebble":
        lines.append("后面是独立的后盖（带 USB 口），板子先从后面开口滑进去再压上后盖，1 颗螺丝从底面拧上")
    elif c["family"] == "wedge":
        lines.append("后面是独立的后盖，2 颗螺丝从底面拧上")
    else:
        lines.append("底板和 USB 端壁是一个托盘，从底下推上去，2 颗螺丝从底面拧上")
    lines.append("间隙 0.3，壁厚 1.8；打印方向见装配说明")
    sheet.notes(lines, (lb[0], tb[3]))
    return sheet


def build(key, v):
    c = v["case"]
    family = c["family"]
    outputs = []
    if family == "pebble":
        c3_sheet(key, v).save(HERE / key / "drawing_display")
    elif family == "round_puck":
        round_module_sheet(key, v).save(HERE / key / "drawing_display")
    elif family == "glass_stand":
        transparent_sheet(key, v).save(HERE / key / "drawing_display")
    else:
        rect_module_sheet(key, v).save(HERE / key / "drawing_display")
    outputs.append("drawing_display")
    case_sheet(key, v).save(HERE / key / "drawing_case")
    outputs.append("drawing_case")
    return outputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant")
    args = parser.parse_args()
    variants = json.loads(C.VARIANTS_PATH.read_text(encoding="utf-8"))
    keys = [args.variant] if args.variant else list(variants)
    supermini_sheet().save(SHARED / "supermini")
    print("drawings/supermini.svg")
    for key in keys:
        print(key, build(key, variants[key]))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    main()
