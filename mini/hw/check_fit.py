r"""外壳干涉检查（相当于 CAD 软件里的“干涉检查”）。

查两件事：
1. 穿模：外壳零件、内部零件两两求交，交出来的体积超过阈值就是穿模；
2. 露出：内部零件超出外壳外形的部分（棱镜、透明屏玻璃这类本来就露在外面的除外）。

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


def clashes(variant):
    from case import FAMILIES
    c = variant["case"]
    parts, inside, _, _, envelope = FAMILIES[c["family"]](variant, c)
    return find_clashes(c["family"], parts, inside, envelope)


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
        print(f"{key:7s} {'OK' if not found else str(len(found)) + ' 处问题'}")
        for hit in found:
            w = hit["where"]
            print(f"    {hit['a']} × {hit['b']}: {hit['mm3']} mm³  范围 x{w[0:2]} y{w[2:4]} z{w[4:6]}")
    return 1 if bad else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
