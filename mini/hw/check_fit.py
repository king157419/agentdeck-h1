r"""外壳干涉检查（相当于 CAD 软件里的“干涉检查”）。

查四件事：
1. 穿模：外壳零件、内部零件两两求交，交出来的体积超过阈值就是穿模；
2. 露出：内部零件超出外壳外形的部分（棱镜、透明屏玻璃这类本来就露在外面的除外）；
3. 视线：从球面上很多个视点 + 对着 USB 口 / 屏窗密集发射光线，第一个碰到的是 PCB / 芯片 / 排线就算“看得见内脏”；
4. 爆炸图：每个零件按 case.json 的 explode 向量退开后，零件之间不能互相穿，整体最长边不超过装好最长边的 3.5 倍；每组零件的包围盒都在外壳包围盒外面，和别的组留 5mm 以上空隙。

运行：D:\conda\envs\cad\python.exe mini/hw/check_fit.py [--variant square]
有问题时退出码为 1。case.py 每次生成前也会查，有穿模就不出图。
"""

import argparse
import itertools
import json
import sys

THRESHOLD = 0.02  # mm³：小于这个算贴合面上的数值误差
# 设计上就露在外壳外面的内部零件。
OUTSIDE_OK = {"glass_stand": {"oled_glass", "oled_fpc"}, "holo_cube": {"prism"}}


def group_of(name):
    """同一个零件的子部件（PCB 和它上面的焊盘、元件）本来就挨在一起，不互相查。"""
    for prefix in ("module_", "board_", "oled_", "adapter_"):
        if name.startswith(prefix):
            return prefix
    return name


def boxes_touch(a, b, pad=0.01):
    p, q = a.BoundingBox(), b.BoundingBox()
    return not (p.xmax < q.xmin - pad or q.xmax < p.xmin - pad or p.ymax < q.ymin - pad or q.ymax < p.ymin - pad
                or p.zmax < q.zmin - pad or q.zmax < p.zmin - pad)


def _record(a, b, shape):
    volume = shape.Volume()
    if volume <= THRESHOLD:
        return None
    bb = shape.BoundingBox()
    return {"a": a, "b": b, "mm3": round(volume, 3),
            "where": [round(v, 2) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)]}


def find_clashes(family, parts, inside, envelope):
    """parts / inside 是 case.py 各造型函数的返回值，envelope 是外壳的整体外形（实心）。"""
    items = [(name, solid.findSolid(), "part") for name, solid, *_ in parts]
    items += [(name, solid.findSolid(), "inside") for name, solid, _ in inside]
    found = []
    for (na, a, ka), (nb, b, kb) in itertools.combinations(items, 2):
        if ka == kb == "inside" and group_of(na) == group_of(nb):
            continue
        if boxes_touch(a, b):
            hit = _record(na, nb, a.intersect(b))
            if hit:
                found.append(hit)
    outside_ok = OUTSIDE_OK.get(family, set())
    shape = envelope.findSolid()
    for name, solid, kind in items:
        if kind == "inside" and name not in outside_ok:
            hit = _record(name, "外壳外面", solid.cut(shape))
            if hit:
                found.append(hit)
    return found



# ---------- 视线检查：从外面能不能直接看到 PCB、芯片、排线这些“内脏” ----------

GUTS = {"pcb_blue", "pcb_black", "chip", "gold", "fpc"}
# 设计上就露在外面的内部零件（透明 OLED 玻璃和它的排线、分光棱镜）：它们挡在前面时不算。
SIGHT_EXEMPT = {"glass_stand": {"oled_glass", "oled_fpc"}, "holo_cube": {"prism"}}
SIGHT_TIME_LIMIT = 60.0


def _fibonacci(count, max_angle_deg=180.0):
    """球面（或以 +z 为轴的锥）上均匀分布的 count 个单位向量。"""
    import numpy as np
    cos_max = np.cos(np.radians(max_angle_deg))
    k = np.arange(count) + 0.5
    z = 1 - k / count * (1 - cos_max)
    phi = np.pi * (1 + 5 ** 0.5) * k
    r = np.sqrt(1 - z * z)
    return np.c_[r * np.cos(phi), r * np.sin(phi), z]


def _basis(n):
    import numpy as np
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def _build_tree(items):
    """items = [(name, shape, material)] → vtk 求交树 + 每个三角形属于哪个零件。"""
    import numpy as np
    import vtk
    from vtk.util import numpy_support as ns
    points, tris, owner = [], [], []
    base = 0
    for index, (name, shape, material) in enumerate(items):
        vertices, faces = shape.tessellate(0.1, 0.35)
        points.append(np.array([(v.x, v.y, v.z) for v in vertices], float))
        face = np.array(faces, np.int64) + base
        tris.append(face)
        owner.append(np.full(len(face), index))
        base += len(vertices)
    points, tris, owner = np.vstack(points), np.vstack(tris), np.concatenate(owner)
    poly = vtk.vtkPolyData()
    pts = vtk.vtkPoints()
    pts.SetData(ns.numpy_to_vtk(points, deep=True))
    poly.SetPoints(pts)
    cells = np.hstack([np.full((len(tris), 1), 3, np.int64), tris]).ravel()
    array = vtk.vtkCellArray()
    array.ImportLegacyFormat(ns.numpy_to_vtkIdTypeArray(cells, deep=True))
    poly.SetPolys(array)
    tree = vtk.vtkModifiedBSPTree()
    tree.SetDataSet(poly)
    tree.BuildLocator()
    return tree, owner, points


def find_visible_guts(family, parts, inside, screen, usb, directions=64, grid=22, time_limit=SIGHT_TIME_LIMIT):
    """视线检查：从很多个视点往模型里发平行光线，看每条光线【第一个】碰到的内部零件是什么。
    第一个碰到的是 PCB / 芯片 / 金手指 / 排线（GUTS）就算“看得见内脏”，玻璃、母座金属、棱镜挡在前面不算；
    窄于约 0.4mm 的缝（盖板四周 0.2 的分缝）不算（命中后偏 ±0.25 再发 4 条复核）。
    光线有两组：
      1. 整个球面 directions 个方向 × grid×grid 的平行光线网格，盖住整个包围盒；
      2. 对着每个开口（USB-C 口、屏窗）密集发射（0.45mm 间距、±75° 锥内 80 个方向），专门查“从口里能不能看进去”。
    返回 [{part, count, view_az, view_el, at}]，空表示通过。采样不是穷举，网格大约 3mm，所以靠开口那组密集光线来查小洞。"""
    import time
    import numpy as np
    import vtk
    t0 = time.time()
    exempt = SIGHT_EXEMPT.get(family, set())
    items = [(name, solid.findSolid(), None) for name, solid, *_ in parts]
    items += [(name, solid.findSolid(), material) for name, solid, material in inside]
    tree, owner, points = _build_tree(items)
    lo, hi = points.min(axis=0), points.max(axis=0)
    center, radius = (lo + hi) / 2, float(np.linalg.norm(hi - lo))
    t, x, pc, sub, cid = vtk.mutable(0.0), [0.0] * 3, [0.0] * 3, vtk.mutable(0), vtk.mutable(0)
    found = {}
    rays = 0

    def first_guts(origin, direction, length):
        if tree.IntersectWithLine(origin.tolist(), (origin + direction * length).tolist(), 1e-6, t, x, pc, sub, cid):
            name, _, material = items[owner[int(cid)]]
            if material in GUTS and name not in exempt:
                return name
        return None

    def shoot(origin, direction, length):
        nonlocal rays
        rays += 1
        name = first_guts(origin, direction, length)
        if name:
            # 缝太窄（盖板四周 0.2 的分缝）不算“看得见”：上下左右各偏 0.25 再发 4 条，至少 3 条也看到才算。
            u, w = _basis(direction)
            if sum(first_guts(origin + off, direction, length) is not None for off in
                   (u * 0.25, -u * 0.25, w * 0.25, -w * 0.25)) >= 3:
                first_guts(origin, direction, length)   # 把 x 重新指回原光线的命中点
                record = found.setdefault(name, {"part": name, "count": 0})
                record["count"] += 1
                if "at" not in record:
                    view = -direction
                    record["view_az"] = round(float(np.degrees(np.arctan2(view[1], view[0]))))
                    record["view_el"] = round(float(np.degrees(np.arcsin(max(-1, min(1, view[2]))))))
                    record["at"] = [round(v, 1) for v in x]

    # 1. 整个球面
    corners = np.array([[a, b, c] for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])])
    for d in -_fibonacci(directions):
        u, w = _basis(d)
        pu, pw = (corners - center) @ u, (corners - center) @ w
        for a in np.linspace(pu.min(), pu.max(), grid):
            for b in np.linspace(pw.min(), pw.max(), grid):
                shoot(center + u * a + w * b - d * radius, d, 2 * radius)
    # 2. 对着开口密集发射
    apertures = []
    if usb:
        o, n, up = (np.array(usb[k], float) for k in ("center", "dir", "up"))
        n, up = n / np.linalg.norm(n), up / np.linalg.norm(up)
        wide, high = usb["open"]
        from case import USB_DZ
        apertures.append((o + up * USB_DZ, n, up, wide, high, False))
    if screen and screen.get("display") == "surface":
        n, up = np.array(screen["normal"], float), np.array(screen["up"], float)
        apertures.append((np.array(screen["center"], float), n / np.linalg.norm(n), up / np.linalg.norm(up),
                          screen["width"], screen["height"], bool(screen.get("round"))))
    cone = _fibonacci(80, 75.0)
    for origin, n, up, wide, high, circle in apertures:
        right = np.cross(up, n)
        spacing = 0.45 if wide < 20 else 0.8
        for a in np.arange(-wide / 2 + spacing / 2, wide / 2, spacing):
            for b in np.arange(-high / 2 + spacing / 2, high / 2, spacing):
                if circle and a * a + b * b > (wide / 2) ** 2:
                    continue
                point = origin + right * a + up * b
                for c in cone:
                    view = right * c[0] + up * c[1] + n * c[2]
                    shoot(point + view * 12, -view, 60)
        if time.time() - t0 > time_limit * 3:
            break
    for record in found.values():
        record["rays"] = rays
    return sorted(found.values(), key=lambda r: -r["count"]), {"rays": rays, "seconds": round(time.time() - t0, 1)}


# ---------- 爆炸图：展示用，每组零件沿自己的拆开方向排开，全部在外壳外面 ----------

EXPLODE_MAX_RATIO = 3.5
EXPLODE_GAP = 5.0   # 展示用爆炸图：每组零件之间、和外壳之间至少留这么多 mm 的空隙


def _match(key, name):
    return name == key or (key.endswith("_") and name.startswith(key))


def explode_groups(explode, names):
    """{组名: [零件名]}，按 explode 的顺序（= 装配顺序）；不在 explode 里的零件算外壳。"""
    groups = {k: [n for n in names if _match(k, n)] for k in explode}
    groups["__shell__"] = [n for n in names if not any(_match(k, n) for k in explode)]
    return groups


def _group_box(parts, inside, members, offset=(0.0, 0.0, 0.0)):
    import cadquery as cq
    lo, hi = [1e9] * 3, [-1e9] * 3
    shapes = {name: solid.findSolid() for name, solid, *_ in list(parts) + list(inside)}
    for name in members:
        bb = shapes[name].translate(cq.Vector(*offset)).BoundingBox()
        for i, (x, y) in enumerate(((bb.xmin, bb.xmax), (bb.ymin, bb.ymax), (bb.zmin, bb.zmax))):
            lo[i], hi[i] = min(lo[i], x), max(hi[i], y)
    return lo, hi


def _box_gap(a, b):
    """两个包围盒之间的最大轴向间距（负数 = 三轴都重叠）。"""
    return max(max(a[0][i] - b[1][i], b[0][i] - a[1][i]) for i in range(3))


def resolve_explode(explode, parts, inside):
    """explode 是 {零件名或前缀: 退开方向}，按装配顺序排列（先到先占位）。
    展示用布局：每组沿自己的方向从外壳包围盒退到外面，和外壳、先放好的组之间都留 EXPLODE_GAP；
    返回每个零件的偏移和装配顺序（外壳在最前）。"""
    import math
    names = [n for n, *_ in parts] + [n for n, *_ in inside]
    groups = explode_groups(explode, names)
    offsets = {n: (0.0, 0.0, 0.0) for n in names}
    obstacles = [_group_box(parts, inside, groups["__shell__"])]
    for key, direction in explode.items():
        members = groups[key]
        norm = math.sqrt(sum(v * v for v in direction))
        unit = tuple(v / norm for v in direction)
        s = 0.0
        while True:
            shifted = tuple(u * s for u in unit)
            box = _group_box(parts, inside, members, shifted)
            if all(_box_gap(box, o) >= EXPLODE_GAP for o in obstacles):
                break
            s += 0.25
        for n in members:
            offsets[n] = shifted
        obstacles.append(box)
    order = list(groups["__shell__"])
    for key in explode:
        order += groups[key]
    return offsets, order


def find_explode_box_overlaps(parts, inside, offsets, explode):
    """每个非外壳组爆炸后的包围盒，不能碰外壳包围盒，也不能碰别的组（间距 >= EXPLODE_GAP - 0.01）。"""
    names = [n for n, *_ in parts] + [n for n, *_ in inside]
    groups = explode_groups(explode, names)
    boxes = {k: _group_box(parts, inside, m, offsets[m[0]]) for k, m in groups.items() if m}
    found = []
    for (ka, a), (kb, b) in itertools.combinations(boxes.items(), 2):
        gap = _box_gap(a, b)
        if gap < EXPLODE_GAP - 0.01:
            found.append({"a": ka.replace("__shell__", "外壳"), "b": kb.replace("__shell__", "外壳"), "gap": round(gap, 2)})
    floor = boxes["__shell__"][0][2]
    for k, (lo, _) in boxes.items():
        if lo[2] < floor - 0.01:  # 网页里桌面阴影在装好时的底面，沉到下面就看不见了
            found.append({"a": k, "b": "桌面", "gap": round(lo[2] - floor, 2)})
    return found


def find_explode_clashes(parts, inside, offsets):
    import cadquery as cq
    items = [(name, solid.findSolid(), "part") for name, solid, *_ in parts]
    items += [(name, solid.findSolid(), "inside") for name, solid, _ in inside]
    moved = [(name, shape.translate(cq.Vector(*offsets[name])), kind) for name, shape, kind in items]
    found = []
    for (na, a, ka), (nb, b, kb) in itertools.combinations(moved, 2):
        if ka == kb == "inside" and group_of(na) == group_of(nb):
            continue
        if boxes_touch(a, b):
            hit = _record(na, nb, a.intersect(b))
            if hit:
                found.append(hit)
    return found


def explode_ratio(parts, inside, offsets):
    """爆炸后包围盒最长边 / 装好后最长边，返回比值和两个尺寸。"""
    import cadquery as cq
    def box_of(shifted):
        lo, hi = [1e9] * 3, [-1e9] * 3
        for name, solid, *_ in list(parts) + list(inside):
            bb = solid.findSolid().translate(cq.Vector(*(offsets[name] if shifted else (0, 0, 0)))).BoundingBox()
            for i, (a, b) in enumerate(((bb.xmin, bb.xmax), (bb.ymin, bb.ymax), (bb.zmin, bb.zmax))):
                lo[i], hi[i] = min(lo[i], a), max(hi[i], b)
        return [h - l for l, h in zip(lo, hi)]
    before, after = box_of(False), box_of(True)
    return max(after) / max(before), [round(v, 1) for v in before], [round(v, 1) for v in after]


def clashes(variant):
    from case import FAMILIES
    c = variant["case"]
    parts, inside, _, _, envelope, _ = FAMILIES[c["family"]](variant, c)
    return find_clashes(c["family"], parts, inside, envelope)


def sight(variant):
    from case import FAMILIES
    c = variant["case"]
    parts, inside, screen, usb, _, _ = FAMILIES[c["family"]](variant, c)
    return find_visible_guts(c["family"], parts, inside, screen, usb)


VIEW_ELEVATIONS = (15, 25, 40)
VIEW_AZIMUTHS = (-30, 0, 30)


def screen_visibility(variant):
    """屏幕可见性：从屏幕有效区的 4 个角 + 中心，朝正前方各视点（仰角 × 方位）发光线，看会不会被外壳挡住。
    只有 surface 屏（nano）检查；返回 [{el, az, blocked, total}]，blocked 全 0 才算全屏可见。"""
    import numpy as np
    from case import FAMILIES
    c = variant["case"]
    parts, _, screen, _, _, _ = FAMILIES[c["family"]](variant, c)
    if screen.get("display") != "surface":
        return []
    tree, _, _ = _build_tree([(name, solid.findSolid(), None) for name, solid, *_ in parts])
    import vtk
    t, x, pc, sub, cid = vtk.mutable(0.0), [0.0] * 3, [0.0] * 3, vtk.mutable(0), vtk.mutable(0)
    centre, up = np.array(screen["center"], float), np.array(screen["up"], float)
    normal = np.array(screen["normal"], float)
    right = np.cross(up, normal)
    right /= np.linalg.norm(right)
    hw, hh = screen["width"] / 2 - 0.05, screen["height"] / 2 - 0.05
    points = [centre + sx * hw * right + sy * hh * up for sx, sy in ((0, 0), (-1, -1), (1, -1), (-1, 1), (1, 1))]
    rows = []
    for el in VIEW_ELEVATIONS:
        for az in VIEW_AZIMUTHS:
            e, a = np.radians(el), np.radians(az)
            to_cam = np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])
            blocked = sum(bool(tree.IntersectWithLine(p.tolist(), (p + to_cam * 200).tolist(), 1e-6, t, x, pc, sub, cid))
                          for p in points)
            rows.append({"el": el, "az": az, "blocked": blocked, "total": len(points)})
    return rows


def explode_problems(variant):
    from case import FAMILIES
    c = variant["case"]
    parts, inside, _, _, _, explode = FAMILIES[c["family"]](variant, c)
    offsets, _ = resolve_explode(explode, parts, inside)
    hits = find_explode_clashes(parts, inside, offsets)
    hits += [{"a": h["a"], "b": h["b"], "mm3": f"包围盒间距只有 {h['gap']}mm"} for h in find_explode_box_overlaps(parts, inside, offsets, explode)]
    return hits, explode_ratio(parts, inside, offsets)


def main():
    from case import VARIANTS_PATH
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant")
    args = parser.parse_args()
    variants = json.loads(VARIANTS_PATH.read_text(encoding="utf-8"))
    keys = [args.variant] if args.variant else list(variants)
    bad = 0
    for key in keys:
        found = clashes(variants[key])
        bad += len(found)
        print(f"{key:7s} 穿模 {'OK' if not found else str(len(found)) + ' 处问题'}")
        for hit in found:
            w = hit["where"]
            print(f"    {hit['a']} × {hit['b']}: {hit['mm3']} mm³  范围 x{w[0:2]} y{w[2:4]} z{w[4:6]}")
        guts, stats = sight(variants[key])
        bad += len(guts)
        print(f"{key:7s} 视线 {'OK' if not guts else str(len(guts)) + ' 个内脏零件看得见'}  "
              f"（{stats['rays']} 条光线，{stats['seconds']} 秒）")
        for g in guts:
            print(f"    {g['part']}: {g['count']} 条光线直接看到，例：从方位 {g['view_az']}° 仰角 {g['view_el']}° 看，约在 {g['at']}")
        seen = screen_visibility(variants[key])
        if seen:
            hidden = [r for r in seen if r["blocked"]]
            bad += len(hidden)
            print(f"{key:7s} 屏可见 {'OK' if not hidden else str(len(hidden)) + ' 个视点被挡'}  "
                  f"（仰角 {VIEW_ELEVATIONS} × 方位 {VIEW_AZIMUTHS}，每视点 5 条线，被挡数全 0）")
            for r in hidden:
                print(f"    仰角 {r['el']}° 方位 {r['az']}°: {r['blocked']}/{r['total']} 条被外壳挡住")
        hits, (ratio, before, after) = explode_problems(variants[key])
        bad += len(hits) + (ratio > EXPLODE_MAX_RATIO)
        print(f"{key:7s} 爆炸 {'OK' if not hits else str(len(hits)) + ' 处互相穿'}  包围盒 {before} → {after}（{ratio:.2f}×）")
        for hit in hits:
            print(f"    {hit['a']} × {hit['b']}: {hit['mm3']} mm³")
    return 1 if bad else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
