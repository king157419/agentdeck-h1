"""给每款外壳渲染一张预览图（matplotlib，无需显卡）：外壳 + 内部零件 + 贴上“干活中”场景的画面。

由 case.py --preview 调用；结果是 mini/hw/<id>/preview.png，给装配说明和网页做兜底图。
"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from PIL import Image  # noqa: E402

HERE = Path(__file__).resolve().parent
FRAMES = HERE.parent / "sim" / "frames"
VARIANTS = json.loads((HERE.parent / "variants.json").read_text(encoding="utf-8"))
LIGHT = np.array([-0.35, -0.75, 0.85])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def triangles(solid):
    vertices, faces = solid.val().tessellate(0.08, 0.25)
    points = np.array([(v.x, v.y, v.z) for v in vertices])
    return points[np.array(faces)]


def shaded(tri, color, alpha):
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    length = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = normals / np.where(length == 0, 1, length)
    shade = 0.42 + 0.58 * np.abs(normals @ LIGHT)
    base = np.array(matplotlib.colors.to_rgb(color))
    rgb = np.clip(base[None, :] * shade[:, None], 0, 1)
    return np.c_[rgb, np.full(len(rgb), alpha)]


def screen_quads(key, screen, scenario="working", cells=72):
    """把场景画面切成小方格，贴到外壳的屏幕位置。黑色在透明屏上当作透明，不画。"""
    variant = VARIANTS[key]
    image = Image.open(FRAMES / key / f"{scenario}.png")
    color = variant.get("pixel_color")
    if image.mode == "1":
        lit = Image.new("RGB", image.size, color or "#FFFFFF")
        base = Image.new("RGB", image.size, "#05080C")
        image = Image.composite(lit, base, image.convert("L"))
    image = image.convert("RGB")
    columns = min(cells, image.width)
    rows = max(1, round(columns * image.height / image.width))
    small = np.asarray(image.resize((columns, rows), Image.Resampling.BOX)) / 255.0
    center = np.array(screen["center"])
    normal = np.array(screen["normal"])
    up = np.array(screen["up"])
    right = np.cross(up, normal)
    right = right / np.linalg.norm(right)
    width, height = screen["width"], screen["height"]
    see_through = variant["transparent"]
    quads, colors = [], []
    lift = normal * 0.06
    for row in range(rows):
        for column in range(columns):
            rgb = small[row, column]
            u0, u1 = column / columns - 0.5, (column + 1) / columns - 0.5
            v0, v1 = 0.5 - (row + 1) / rows, 0.5 - row / rows
            if screen.get("round") and ((u0 + u1) ** 2 + (v0 + v1) ** 2) > 1.0:
                continue
            if see_through and rgb.max() < 0.08:
                continue
            corners = [center + lift + right * (u * width) + up * (v * height)
                       for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
            quads.append(corners)
            colors.append((*rgb, 1.0))
    return quads, colors


def render_preview(key, parts, visual, screen, path, elev=20, azim=-62):
    figure = plt.figure(figsize=(4.4, 4.4), dpi=160)
    axes = figure.add_subplot(projection="3d")
    # 所有多边形放进同一个集合：matplotlib 只在集合内部按深度排序，分开放会互相乱挡。
    # 再剔掉背对镜头的三角形；实心屏后面的模块和主控本来就看不见，不画。
    camera = np.array([np.cos(np.radians(elev)) * np.cos(np.radians(azim)),
                       np.cos(np.radians(elev)) * np.sin(np.radians(azim)),
                       np.sin(np.radians(elev))])
    everything, polygons, colors = [], [], []
    layers = [] if screen["display"] == "surface" else [
        (solid, color, alpha) for _, solid, color, alpha in visual if alpha < 1.0]
    layers += [(solid, "#E9E6DF", 1.0) for _, solid, _ in parts]
    for solid, color, alpha in layers:
        tri = triangles(solid)
        everything.append(tri.reshape(-1, 3))
        facing = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]) @ camera > 0
        if alpha < 1.0:
            facing[:] = True  # 透明的棱镜 / 玻璃前后面都要画
        polygons.extend(list(tri[facing]))
        colors.extend(list(shaded(tri[facing], color, alpha)))
    quads, quad_colors = screen_quads(key, screen)
    polygons.extend(np.array(quad) for quad in quads)
    colors.extend(quad_colors)
    axes.add_collection3d(Poly3DCollection(polygons, facecolors=colors, edgecolors="none"))
    points = np.vstack(everything)
    low, high = points.min(axis=0), points.max(axis=0)
    middle, span = (low + high) / 2, (high - low).max() / 2 * 1.05
    axes.set_xlim(middle[0] - span, middle[0] + span)
    axes.set_ylim(middle[1] - span, middle[1] + span)
    axes.set_zlim(middle[2] - span, middle[2] + span)
    axes.set_box_aspect((1, 1, 1))
    axes.view_init(elev=elev, azim=azim)
    axes.set_axis_off()
    figure.subplots_adjust(0, 0, 1, 1)
    figure.savefig(path, facecolor="white")
    plt.close(figure)
