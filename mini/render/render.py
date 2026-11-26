"""Cue Mini 照片级效果图：在 Blender 里把外壳、屏幕画面、桌面、硬币摆好，用 Cycles 渲染。

读：mini/hw/<款>/case.json 和里面列的 STL（外壳 + 内部零件），mini/sim/frames/<款>/<画面>.png（屏幕上的真实帧），
    mini/variants.json（像素颜色、是不是透明屏）。
写：mini/render/out/<款>_<镜头>_<画面>.png，再转成网页用的 .webp。

运行（Blender 4.5 LTS，装在 D:\\desk\\hardware\\.blender）：
    blender.exe -b --factory-startup -P mini/render/render.py -- --variant square
    blender.exe -b --factory-startup -P mini/render/render.py -- --all --shot hero --scene busy
    加 --fast 先出一张小图看构图（64 采样、960 宽）。

坐标沿用 CAD：X 向右，Y 向后（观看者在 -Y 一侧），Z 向上；CAD 是毫米，这里换成米。
"""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MINI = HERE.parent
OUT = HERE / "out"
MM = 0.001

# 外壳颜色（线性 RGB）。默认燕麦色、全息款炭灰：都是低饱和、不刺眼的颜色（用户 2026-11-25 嫌对比太强）。
DEFAULT_PLA = {"holo": "charcoal"}
PLA_COLORS = {"oat": (0.58, 0.53, 0.45), "sage": (0.38, 0.45, 0.37), "warm_grey": (0.44, 0.42, 0.38),
              "charcoal": (0.075, 0.075, 0.08), "white": (0.80, 0.79, 0.75), "black": (0.035, 0.036, 0.04)}
WEB = HERE / "glb"


# ---------- 场景和渲染设置 ----------

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    return scene


def setup_cycles(scene, samples, width, height):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            break
        except TypeError:
            continue
    prefs.get_devices()
    gpu = False
    for device in prefs.devices:
        device.use = device.type == prefs.compute_device_type
        gpu = gpu or device.use
    scene.cycles.device = "GPU" if gpu else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.01
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPTIX" if gpu else "OPENIMAGEDENOISE"
    except TypeError:
        pass
    scene.cycles.max_bounces = 24
    scene.cycles.glossy_bounces = 12
    scene.cycles.transmission_bounces = 24
    scene.cycles.transparent_max_bounces = 24
    scene.cycles.caustics_reflective = True
    scene.cycles.caustics_refractive = True
    scene.cycles.blur_glossy = 0.5
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.3
    for look in ("AgX - Base Contrast", "None"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            continue
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"


def setup_world(scene, strength=0.4, rotation_deg=120):
    world = bpy.data.worlds.new("studio")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    background = next(n for n in nodes if n.type == "BACKGROUND")
    env = nodes.new("ShaderNodeTexEnvironment")
    hdri = Path(bpy.utils.system_resource("DATAFILES", path="studiolights/world")) / "interior.exr"
    env.image = bpy.data.images.load(str(hdri))
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(rotation_deg)
    coords = nodes.new("ShaderNodeTexCoord")
    links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    links.new(env.outputs["Color"], background.inputs["Color"])
    background.inputs["Strength"].default_value = strength


def area_light(name, location, target, size, energy, color=(1.0, 0.97, 0.93)):
    data = bpy.data.lights.new(name, type="AREA")
    data.shape = "DISK"
    data.size = size
    data.energy = energy
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return obj


# ---------- 材质 ----------

def new_material(name):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    return material, material.node_tree, bsdf


def principled(name, color, roughness=0.5, metallic=0.0, **inputs):
    material, _, bsdf = new_material(name)
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    for key, value in inputs.items():
        bsdf.inputs[key].default_value = value
    return material


def pla_material(color, axis=(0.0, 0.0, 1.0), layer_mm=0.2):
    """哑光 PLA：一点点次表面散射 + 沿打印方向 0.2mm 的层纹（凹凸贴图，按真实层高算）。"""
    material, tree, bsdf = new_material(f"PLA_{axis}")
    nodes, links = tree.nodes, tree.links
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.48
    bsdf.inputs["Subsurface Weight"].default_value = 0.08
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.9, 0.7)
    bsdf.inputs["Subsurface Scale"].default_value = 0.0008
    coords = nodes.new("ShaderNodeTexCoord")
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = tuple(axis)
    scale = nodes.new("ShaderNodeMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = 2 * math.pi / (layer_mm * MM)
    wave = nodes.new("ShaderNodeMath")
    wave.operation = "SINE"
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 900.0
    noise.inputs["Detail"].default_value = 2.0
    mix = nodes.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    mix.inputs[1].default_value = 1.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.00002
    links.new(coords.outputs["Object"], dot.inputs[0])
    links.new(dot.outputs["Value"], scale.inputs[0])
    links.new(scale.outputs[0], wave.inputs[0])
    links.new(wave.outputs[0], mix.inputs[0])
    links.new(noise.outputs["Fac"], mix.inputs[2])
    links.new(mix.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return material


def hex_rgb(value):
    value = value.lstrip("#")
    return tuple((int(value[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def screen_material(image_path, kind, pixel_color=None, strength=3.0, black_level=0.0, mirror_u=False):
    """屏幕：图片按最近邻采样（像素是硬边的），上面是一层会反光的玻璃。
    kind = ips（黑色也微微发亮）/ oled（黑就是黑）/ transparent（没亮的像素是透明的）。"""
    material, tree, bsdf = new_material(f"screen_{kind}")
    nodes, links = tree.nodes, tree.links
    image = bpy.data.images.load(str(image_path))
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.interpolation = "Closest"
    texture.extension = "CLIP"
    if mirror_u:
        coords = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Location"].default_value[0] = 1.0
        mapping.inputs["Scale"].default_value[0] = -1.0
        links.new(coords.outputs["UV"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
    color_out = texture.outputs["Color"]
    if pixel_color:  # 单色 OLED：亮度 × 像素颜色
        tint = nodes.new("ShaderNodeMix")
        tint.data_type = "RGBA"
        tint.blend_type = "MULTIPLY"
        tint.inputs["Factor"].default_value = 1.0
        links.new(color_out, tint.inputs["A"])
        tint.inputs["B"].default_value = (*hex_rgb(pixel_color), 1.0)
        color_out = tint.outputs["Result"]
    if black_level:
        lift = nodes.new("ShaderNodeMix")
        lift.data_type = "RGBA"
        lift.blend_type = "ADD"
        lift.inputs["Factor"].default_value = 1.0
        links.new(color_out, lift.inputs["A"])
        lift.inputs["B"].default_value = (black_level, black_level, black_level * 1.15, 1.0)
        color_out = lift.outputs["Result"]

    if kind == "transparent":
        output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
        nodes.remove(bsdf)
        clear = nodes.new("ShaderNodeBsdfTransparent")
        clear.inputs["Color"].default_value = (0.82, 0.84, 0.85, 1.0)
        glow = nodes.new("ShaderNodeEmission")
        glow.inputs["Strength"].default_value = strength
        links.new(color_out, glow.inputs["Color"])
        add = nodes.new("ShaderNodeAddShader")
        links.new(clear.outputs[0], add.inputs[0])
        links.new(glow.outputs[0], add.inputs[1])
        links.new(add.outputs[0], output.inputs["Surface"])
        return material

    bsdf.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.12  # 屏幕玻璃带减反膜：反光弱，亮的房间里屏幕也不发灰
    bsdf.inputs["Emission Strength"].default_value = strength
    links.new(color_out, bsdf.inputs["Emission Color"])
    return material


def glass_material(name="glass", tint=(0.96, 0.98, 0.98), roughness=0.0):
    return principled(name, tint, roughness=roughness, **{"Transmission Weight": 1.0, "IOR": 1.52})


def splitter_material():
    """分光棱镜对角线上的半透半反膜：一半镜面反射，一半直接透过。"""
    material = bpy.data.materials.new("splitter")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    for node in list(nodes):
        if node.type != "OUTPUT_MATERIAL":
            nodes.remove(node)
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL")
    mirror = nodes.new("ShaderNodeBsdfGlossy")
    mirror.inputs["Roughness"].default_value = 0.0
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.5
    links.new(mirror.outputs[0], mix.inputs[1])
    links.new(clear.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])
    return material


def wood_material():
    """浅色橡木桌面（程序纹理）：拉长的噪声做木纹，再叠一层细碎凹凸。"""
    material, tree, bsdf = new_material("desk_wood")
    nodes, links = tree.nodes, tree.links
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 22.0, 1.0)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.62
    noise.inputs["Distortion"].default_value = 1.6
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.22, 0.155, 0.10, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.30, 0.215, 0.14, 1.0)
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 2600.0
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(fine.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.5
    bsdf.inputs["Coat Weight"].default_value = 0.1
    bsdf.inputs["Coat Roughness"].default_value = 0.18
    return material


# ---------- 几何 ----------

def import_stl(path, material, smooth_deg=35):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.stl_import(filepath=str(path), global_scale=MM)
    obj = bpy.context.selected_objects[0]
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth_deg))
    except RuntimeError:
        pass
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def quad(name, center, normal, up, width, height, material, flip_u=False):
    """一块带 UV 的矩形面片，法线 = normal，图片的上方 = up。flip_u：画面左右翻。"""
    c, n, u = Vector(center), Vector(normal).normalized(), Vector(up).normalized()
    r = u.cross(n).normalized()
    hw, hh = width / 2, height / 2
    corners = [c - r * hw - u * hh, c + r * hw - u * hh, c + r * hw + u * hh, c - r * hw + u * hh]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in corners], [], [(0, 1, 2, 3)])
    uv = mesh.uv_layers.new(name="UVMap")
    uvs = [(1, 0), (0, 0), (0, 1), (1, 1)] if flip_u else [(0, 0), (1, 0), (1, 1), (0, 1)]
    for loop, value in zip(mesh.loops, uvs):
        uv.data[loop.index].uv = value
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def disc(name, center, normal, up, diameter, material, segments=160):
    """圆屏：一片圆形面片，UV 和方形画面对齐（画面四角本来就是黑的）。"""
    c, n, u = Vector(center), Vector(normal).normalized(), Vector(up).normalized()
    r = u.cross(n).normalized()
    radius = diameter / 2
    points = [c] + [c + (r * math.cos(a) + u * math.sin(a)) * radius
                    for a in (2 * math.pi * i / segments for i in range(segments))]
    faces = [(0, i + 1, (i + 1) % segments + 1) for i in range(segments)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(p) for p in points], [], faces)
    uv = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for loop_index in poly.loop_indices:
            p = mesh.vertices[mesh.loops[loop_index].vertex_index].co - c
            uv.data[loop_index].uv = (0.5 + p.dot(r) / diameter, 0.5 + p.dot(u) / diameter)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def box_object(name, center, size, material, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("bevel", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    obj.data.materials.append(material)
    return obj


def coin(location, rotation_deg=0.0):
    """一元硬币：直径 25mm、厚 1.85mm，镀镍钢。放在旁边当比例尺。"""
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=12.5 * MM, depth=1.85 * MM,
                                        location=(location[0], location[1], 0.925 * MM))
    obj = bpy.context.active_object
    obj.name = "coin_1yuan"
    obj.rotation_euler[2] = math.radians(rotation_deg)
    bevel = obj.modifiers.new("bevel", "BEVEL")
    bevel.width = 0.35 * MM
    bevel.segments = 4
    bpy.ops.object.shade_smooth()
    material, tree, bsdf = new_material("nickel")
    bsdf.inputs["Base Color"].default_value = (0.78, 0.77, 0.74, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.22
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4000.0
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.append(material)
    return obj


def usb_cable(port, direction, length=0.16, color=(0.42, 0.42, 0.40)):
    """USB-C 线：插头外壳顶在开孔外面，线先顺着插头方向伸出，再弯下去落到桌面上，往远处走。"""
    p = Vector(port) * MM
    d = Vector(direction).normalized()
    plug_len, plug_w, plug_h = 18 * MM, 11.5 * MM, 6.2 * MM
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))
    side = d.cross(up).normalized()
    up = side.cross(d).normalized()
    plug_center = p + d * (plug_len / 2 + 0.3 * MM)
    material = principled("cable_rubber", color, roughness=0.55)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=plug_center)
    plug = bpy.context.active_object
    plug.name = "usb_plug"
    plug.rotation_mode = "QUATERNION"
    plug.rotation_quaternion = d.to_track_quat("X", "Z")
    plug.scale = (plug_len, plug_w, plug_h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = plug.modifiers.new("bevel", "BEVEL")
    bevel.width = 2.4 * MM
    bevel.segments = 6
    bpy.ops.object.shade_smooth()
    plug.data.materials.append(material)

    start = p + d * plug_len
    flat = Vector((d.x, d.y, 0)).normalized() if Vector((d.x, d.y, 0)).length > 1e-3 else Vector((0, 1, 0))
    radius = 1.9 * MM
    points = [start, start + d * 0.012, start + flat * 0.030 + Vector((0, 0, -start.z * 0.6)),
              Vector((start.x, start.y, 0)) + flat * 0.055 + Vector((0, 0, radius)),
              Vector((start.x, start.y, 0)) + flat * length + side * 0.02 + Vector((0, 0, radius))]
    curve = bpy.data.curves.new("usb_cable", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 6
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bp, point in zip(spline.bezier_points, points):
        bp.co = point
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new("usb_cable", curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return plug, obj


def desk():
    bpy.ops.mesh.primitive_plane_add(size=1.6, location=(0, 0.25, 0))
    obj = bpy.context.active_object
    obj.name = "desk"
    obj.data.materials.append(wood_material())
    return obj


# ---------- 相机 ----------

def world_bounds(objects):
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            lo = Vector(map(min, lo, world))
            hi = Vector(map(max, hi, world))
    return lo, hi


def camera(scene, target, radius, azimuth_deg, elevation_deg, lens=85, fill=0.62, focus=None, fstop=8.0):
    """相机绕目标点转：方位角从正前方（-Y）往左为负；fill = 物体半径占画面高度一半的比例。"""
    data = bpy.data.cameras.new("cam")
    data.lens = lens
    data.sensor_width = 36
    data.sensor_fit = "HORIZONTAL"
    aspect = scene.render.resolution_y / scene.render.resolution_x
    half_v = math.atan((data.sensor_width * aspect / 2) / lens)
    distance = radius / fill / math.tan(half_v)
    az, el = math.radians(azimuth_deg), math.radians(elevation_deg)
    offset = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * distance
    obj = bpy.data.objects.new("cam", data)
    bpy.context.collection.objects.link(obj)
    obj.location = Vector(target) + offset
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    data.clip_start = 0.005
    data.dof.use_dof = True
    data.dof.focus_distance = ((Vector(focus) if focus else Vector(target)) - obj.location).length
    data.dof.aperture_fstop = fstop
    scene.camera = obj
    return obj


# ---------- 每款的装配 ----------

def part_materials():
    """内部零件的真实材质（名字和 case.py 的 MATERIALS 对应）。"""
    return {
        "pcb_blue": principled("pcb_blue", (0.015, 0.06, 0.24), roughness=0.35, **{"Coat Weight": 0.6, "Coat Roughness": 0.1}),
        "pcb_black": principled("pcb_black", (0.010, 0.011, 0.013), roughness=0.4, **{"Coat Weight": 0.5, "Coat Roughness": 0.12}),
        "lcd_glass": principled("lcd_glass", (0.003, 0.003, 0.004), roughness=0.03, **{"IOR": 1.52}),
        "oled_glass": glass_material("oled_glass", tint=(0.88, 0.91, 0.92)),
        "chip": principled("chip", (0.02, 0.02, 0.022), roughness=0.55),
        "metal": principled("metal", (0.80, 0.80, 0.82), roughness=0.22, metallic=1.0),
        "gold": principled("gold", (1.0, 0.76, 0.33), roughness=0.28, metallic=1.0),
        "fpc": principled("fpc", (0.50, 0.21, 0.02), roughness=0.3, **{"Coat Weight": 0.5}),
        "prism": glass_material("prism_glass"),
    }


def web_screen_material(key, scene_name, glow=False, one_sided=False):
    """网页 3D 的屏幕：发光贴图（最近邻采样，像素是硬边的）。画面用网页那套“人眼看到的样子”（view_*.png）：
    透明屏 / 棱镜里的像不亮的地方是透明的（glow=True 时走透明混合）。one_sided：只从正面看得见。"""
    material, tree, bsdf = new_material(f"web_screen_{key}_{'glow' if glow else 'solid'}")
    nodes, links = tree.nodes, tree.links
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(MINI / "sim" / "frames" / key / f"view_{scene_name}.png"))
    texture.interpolation = "Closest"
    texture.extension = "CLIP"
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.08
    bsdf.inputs["Emission Strength"].default_value = 1.0
    links.new(texture.outputs["Color"], bsdf.inputs["Emission Color"])
    if glow:
        links.new(texture.outputs["Alpha"], bsdf.inputs["Alpha"])
        material.surface_render_method = "BLENDED"
    material.use_backface_culling = one_sided
    return material


def tidy_mesh(obj):
    """CAD 导出的三角面合并共点、平面上的碎三角融成大面，网页文件小很多，形状不变。"""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=0.000001)
    bpy.ops.object.mode_set(mode="OBJECT")
    modifier = obj.modifiers.new("planar", "DECIMATE")
    modifier.decimate_type = "DISSOLVE"
    modifier.angle_limit = math.radians(0.5)
    if "pads" in obj.name:  # 焊盘是一圈圈小圆环，面数多但网页上几乎看不见
        collapse = obj.modifiers.new("collapse", "DECIMATE")
        collapse.ratio = 0.25


def build_variant(key, scene_name, pla, web=False):
    variants = json.loads((MINI / "variants.json").read_text(encoding="utf-8"))
    v = variants[key]
    info = json.loads((MINI / "hw" / key / "case.json").read_text(encoding="utf-8"))
    hw = MINI / "hw" / key
    pla_cache = {}

    def pla_for(part):
        axis = tuple(part.get("print_axis", (0, 0, 1)))
        if axis not in pla_cache:
            pla_cache[axis] = (principled(f"PLA_{pla}", PLA_COLORS[pla], roughness=0.62) if web
                               else pla_material(PLA_COLORS[pla], axis))
        return pla_cache[axis]

    case_objects = [import_stl(hw / part["file"], pla_for(part)) for part in info["parts"]]
    mats = part_materials()
    inner = [import_stl(hw / item["file"], mats[item.get("material", "chip")],
                        smooth_deg=10 if item.get("material") in ("prism", "oled_glass", "lcd_glass") else 35)
             for item in info.get("visual", [])]

    s = info["screen"]
    frame = MINI / "sim" / "frames" / key / f"{scene_name}.png"
    pixel = v.get("pixel_color") or None
    if web:
        if s["display"] == "holo":
            panel = s["panel"]
            quad("screen_panel", [x * MM for x in panel["center"]], panel["normal"], panel["up"],
                 s["width"] * MM, s["height"] * MM, web_screen_material(key, scene_name), flip_u=True)
            # 棱镜里那个“浮起来的像”：竖在棱镜中间，只从正面看得见（真实的虚像也只有正面看得到）。
            quad("screen", [x * MM for x in s["center"]], s["normal"], s["up"], s["width"] * MM, s["height"] * MM,
                 web_screen_material(key, scene_name, glow=True, one_sided=True))
        elif s.get("round"):
            disc("screen", [x * MM for x in s["center"]], s["normal"], s["up"], s["width"] * MM,
                 web_screen_material(key, scene_name))
        else:
            quad("screen", [x * MM for x in s["center"]], s["normal"], s["up"], s["width"] * MM, s["height"] * MM,
                 web_screen_material(key, scene_name, glow=s["display"] == "glass"))
        # 网页里“透射玻璃”背景是空的会算成一块白，也挡住棱镜里的像；换成淡淡的半透明玻璃。
        glass = principled("web_glass", (0.80, 0.90, 0.94), roughness=0.04, **{"Alpha": 0.16})
        glass.surface_render_method = "BLENDED"
        glass.use_backface_culling = True
        for obj in inner:
            if obj.data.materials and obj.data.materials[0].name.startswith(("prism", "oled_glass")):
                obj.data.materials[0] = glass
        for obj in case_objects + inner:
            tidy_mesh(obj)
        return v, info, case_objects, inner
    if s["display"] == "holo":
        # 实体屏幕朝上躺在棱镜下面，显示镜像过的画面，人从前面看到的是棱镜对角线反射出来的像。
        panel = s["panel"]
        material = screen_material(frame, "ips", strength=6.0, black_level=0.004, mirror_u=panel.get("mirror", False))
        quad("screen", [x * MM for x in panel["center"]], panel["normal"], panel["up"],
             s["width"] * MM, s["height"] * MM, material)
        pc = Vector(s["prism"]["center"]) * MM
        a = s["prism"]["size"] * MM / 2 - 0.02 * MM
        mesh = bpy.data.meshes.new("splitter")
        mesh.from_pydata([(pc.x - a, pc.y - a, pc.z + a), (pc.x + a, pc.y - a, pc.z + a),
                          (pc.x + a, pc.y + a, pc.z - a), (pc.x - a, pc.y + a, pc.z - a)], [], [(0, 1, 2, 3)])
        mesh.materials.append(splitter_material())
        splitter = bpy.data.objects.new("splitter", mesh)
        bpy.context.collection.objects.link(splitter)
    else:
        kind = "transparent" if s["display"] == "glass" else ("oled" if pixel else "ips")
        strength = {"ips": 3.2, "oled": 4.0, "transparent": 5.0}[kind]
        material = screen_material(frame, kind, pixel_color=pixel, strength=strength,
                                   black_level=0.0035 if kind == "ips" else 0.0)
        if s.get("round"):
            disc("screen", [x * MM for x in s["center"]], s["normal"], s["up"], s["width"] * MM, material)
        else:
            quad("screen", [x * MM for x in s["center"]], s["normal"], s["up"], s["width"] * MM, s["height"] * MM,
                 material)
        strip = s.get("opaque_bottom_mm") or 0
        if strip:  # 透明屏靠排线那几行像素后面是不透明的黑条
            n, u = Vector(s["normal"]), Vector(s["up"])
            center = Vector(s["center"]) * MM - n * 0.05 * MM - u * (s["height"] - strip) / 2 * MM
            quad("opaque_strip", center, s["normal"], s["up"], s["width"] * MM, strip * MM,
                 principled("strip", (0.004, 0.004, 0.005), roughness=0.3))
    return v, info, case_objects, inner


def render(key, shot, scene_name, pla, fast):
    scene = reset()
    width, height = (960, 640) if fast else (1800, 1200)
    setup_cycles(scene, 48 if fast else 384, width, height)
    setup_world(scene)
    v, info, case_objects, inner = build_variant(key, scene_name, pla)
    desk()
    lo, hi = world_bounds(case_objects)
    center = (lo + hi) / 2
    size = hi - lo
    radius = max(size.x, size.y, size.z) / 2 * 1.15
    usb = info.get("usb")
    if usb and shot != "back":  # 背面照不插线，让接口周围看得清楚
        usb_cable(usb["center"], usb["dir"])
    s = info["screen"]
    light_turn = 0.0
    focus = Vector(s["center"]) * MM
    if shot == "section":
        # 剖面图：外壳从正中间切开（只切外壳，屏模块和主控保持完整），从右前方看里面怎么装。
        cutter = box_object("cutter", (0.1, 0, 0), (0.2, 0.6, 0.6), principled("cut", (1, 0, 0)))
        cutter.hide_render = True
        for obj in case_objects:
            modifier = obj.modifiers.new("section", "BOOLEAN")
            modifier.operation = "DIFFERENCE"
            modifier.solver = "EXACT"
            modifier.object = cutter
        camera(scene, center, radius + 8 * MM, azimuth_deg=58, elevation_deg=24, lens=85, fill=0.80,
               focus=center, fstop=16)
    elif shot == "back":
        # 背面 3/4：相机转到 USB-C 口朝的那一侧，再偏 32 度，能同时看见后面和一侧。
        d = Vector(usb["dir"])
        azimuth = math.degrees(math.atan2(d.x, -d.y)) + 32
        lo_all, hi_all = world_bounds(case_objects + inner)
        extent = hi_all - lo_all
        target = (lo_all + hi_all) / 2
        camera(scene, target, max(extent.x, extent.y, extent.z) / 2 * 1.15, azimuth_deg=azimuth,
               elevation_deg=20, lens=85, fill=0.78, focus=Vector(usb["center"]) * MM, fstop=11)
        light_turn = math.radians(azimuth + 28)
    else:
        # 构图：外壳和右边的硬币一起框进画面，物体占画面高度的七成左右。
        coin_x = hi.x + 14 * MM
        coin((coin_x, lo.y - 2 * MM), rotation_deg=20)
        lo_all, hi_all = world_bounds(case_objects + inner)  # 棱镜、透明玻璃比外壳高，也要框进来
        x0, x1 = lo_all.x - 2 * MM, coin_x + 14.5 * MM
        half_w, half_h = (x1 - x0) / 2 + 2 * MM, (hi_all.z - lo_all.z) / 2 * 1.05 + 2 * MM
        target = Vector(((x0 + x1) / 2, center.y, (lo_all.z + hi_all.z) / 2 * 0.9))
        # 全息款要从正面看，斜着看时浮在棱镜里的画面会跑到侧面去。
        azimuth, elevation = (-9, 11) if s["display"] == "holo" else (-28, 19)
        focus = Vector(s["prism"]["center"]) * MM if s["display"] == "holo" else focus
        camera(scene, target, max(half_h / 0.75, half_w / (1.5 * 0.72)), azimuth_deg=azimuth,
               elevation_deg=elevation, lens=85, fill=1.0, focus=focus, fstop=11)
    def turned(x, y, z):  # 背面照里灯光跟着相机转，不然背面是黑的
        c, sn = math.cos(light_turn), math.sin(light_turn)
        return (x * c - y * sn, x * sn + y * c, z)

    area_light("key", turned(-0.22, -0.20, 0.30), center, 0.50, 4.2)
    area_light("rim", turned(0.20, 0.24, 0.16), center, 0.30, 2.6, color=(0.95, 0.97, 1.0))
    area_light("fill", turned(0.25, -0.22, 0.06), center, 0.45, 2.6)
    OUT.mkdir(parents=True, exist_ok=True)
    stem = f"{key}_{shot}_{scene_name}" + ("_fast" if fast else "")
    scene.render.filepath = str(OUT / f"{stem}.png")
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {stem}.png", flush=True)


EXPLODE_FPS = 30
EXPLODE_SECONDS = 1.6
# 零件名 → 网页上显示的中文名（名字相同的零件合成一个标签）
LABELS = {"base": "外壳", "shell": "外壳", "back": "后盖", "cap": "后盖", "cover": "内盖", "lid": "后盖", "tray": "底托",
          "module_glass": "屏幕模块", "module_pcb": "屏幕模块", "module_pads": "屏幕模块", "module_parts": "屏幕模块",
          "module_fpc": "排线", "prism": "棱镜", "board_pcb": "主控板", "board_parts": "主控板", "board_pads": "主控板",
          "board_oled": "OLED 屏", "oled_glass": "透明 OLED", "oled_fpc": "排线",
          "adapter_pcb": "转接板", "adapter_conn": "转接座"}


def to_gltf(v):
    """Blender（Z 向上）→ glTF（Y 向上）。"""
    return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]


def screen_owner(info, key):
    """屏幕面片跟着哪个零件走：全息款的实体屏跟屏模块、棱镜里的像跟棱镜；其他款跟屏幕玻璃。"""
    names = [item["name"] for item in info.get("visual", [])]
    if info["screen"]["display"] == "holo":
        return {"screen_panel": "module_pcb", "screen": "prism"}
    for name in ("module_glass", "board_oled", "oled_glass"):
        if name in names:
            return {"screen": name}
    return {"screen": names[0]}


MINOR_LABELS = {"排线", "转接座", "OLED 屏"}  # 太小或和主控板/转接板挤在一起，标签会叠，不贴


def add_explode_animation(scene, info, key, case_objects, inner):
    """爆炸动画：每个零件沿 case.json 里的 explode 向量退开，按装配顺序的反过来一组一组地拆（先拆后盖，最后是屏）。
    向量相同的零件算一组、一起动；关键帧用贝塞尔，起止缓入缓出。返回给网页贴标签用的数据。"""
    vectors, objects = {}, {}
    for part, obj in zip(info["parts"], case_objects):
        vectors[part["name"]], objects[part["name"]] = part["explode"], obj
    for item, obj in zip(info.get("visual", []), inner):
        vectors[item["name"]], objects[item["name"]] = item["explode"], obj
    for obj in objects.values():  # 先记下装好时的位置，后面加向量
        obj.rotation_mode = "XYZ"
    owners = screen_owner(info, key)
    followers = {name: bpy.data.objects[name] for name in owners if name in bpy.data.objects}
    for name, obj in followers.items():
        vectors[name], objects[name] = vectors[owners[name]], obj
    order = [n for n in reversed(info["explode_order"]) if n in vectors] + list(followers)
    groups = []
    for name in order:
        vec = tuple(vectors[name])
        if any(vec) and vec not in groups:
            groups.append(vec)
    count = len(groups)
    duration = EXPLODE_SECONDS / (1 + 0.35 * (count - 1))
    step = 0.35 * duration
    scene.render.fps = EXPLODE_FPS
    scene.frame_start = 0
    scene.frame_end = round(EXPLODE_SECONDS * EXPLODE_FPS)
    for name, obj in objects.items():
        vec = tuple(vectors[name])
        if not any(vec):
            continue
        t0 = groups.index(vec) * step
        obj.location = (0, 0, 0)
        frames = [(0, 0.0), (t0, 0.0), (t0 + duration, 1.0), (EXPLODE_SECONDS, 1.0)]
        for seconds, amount in frames:
            obj.location = Vector(vec) * MM * amount
            obj.keyframe_insert("location", frame=seconds * EXPLODE_FPS)
        for fcurve in obj.animation_data.action.fcurves:
            for point in fcurve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"
    # 标签：同名标签的零件合在一起，位置放在退开之后的包围盒中心
    boxes = {}
    for name, obj in objects.items():
        label = LABELS.get(name)
        if not label:
            continue
        offset = Vector(vectors[name]) * MM
        corners = [obj.matrix_world @ Vector(c) + offset for c in obj.bound_box]
        lo = Vector(map(min, *[tuple(c) for c in corners]))
        hi = Vector(map(max, *[tuple(c) for c in corners]))
        old = boxes.get(label)
        boxes[label] = (lo, hi) if not old else (Vector(map(min, old[0], lo)), Vector(map(max, old[1], hi)))
    asm = world_bounds(list(objects.values()))
    exp = [Vector(asm[0]), Vector(asm[1])]
    for name, obj in objects.items():
        offset = Vector(vectors[name]) * MM
        for c in obj.bound_box:
            w = obj.matrix_world @ Vector(c) + offset
            exp[0] = Vector(map(min, exp[0], w))
            exp[1] = Vector(map(max, exp[1], w))
    # 退开的零件现在都在外壳外面、互相隔开，标签放包围盒顶面中心（几个零件的标签不容易叠在一起）。
    labels = [{"label": label, "pos": to_gltf(Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, hi.z)))}
              for label, (lo, hi) in boxes.items() if label not in MINOR_LABELS]
    return {"labels": labels, "assembled": [abs(x) for x in to_gltf(asm[1] - asm[0])],
            "exploded": [abs(x) for x in to_gltf(exp[1] - exp[0])],
            "center_assembled": to_gltf((asm[0] + asm[1]) / 2), "center_exploded": to_gltf((exp[0] + exp[1]) / 2)}


def export_glb(key, scene_name, pla):
    """网页 3D 用的 GLB：外壳 + 内部零件 + 屏幕，不带桌面、硬币和线；带一段叫 explode 的爆炸动画。"""
    scene = reset()
    v, info, case_objects, inner = build_variant(key, scene_name, pla, web=True)
    for part, obj in zip(info["parts"], case_objects):
        obj.name = part["name"]
    for item, obj in zip(info.get("visual", []), inner):
        obj.name = item["name"]
    extra = add_explode_animation(scene, info, key, case_objects, inner)
    scene.frame_set(0)
    WEB.mkdir(parents=True, exist_ok=True)
    path = WEB / f"{key}.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_apply=True, export_yup=True,
                              export_cameras=False, export_lights=False, export_image_format="AUTO",
                              export_animations=True, export_animation_mode="SCENE", export_frame_range=True)
    patch_glb_samplers(path)
    # 网页发布不认 .glb：再存一份 base64 的 JSON，网页里解回 GLB 交给 model-viewer。
    import base64
    payload = {"glb": base64.b64encode(path.read_bytes()).decode("ascii"), "duration": EXPLODE_SECONDS, **extra}
    path.with_suffix(".glb.json").write_text(json.dumps(payload), encoding="utf-8")
    print(f"EXPORTED {path.name} {path.stat().st_size // 1024} KB", flush=True)


def patch_glb_samplers(path):
    """屏幕贴图：放大时最近邻（像素边缘是硬的），缩小时三线性过滤（远看不闪）。Blender 只会导出两头都是最近邻。"""
    import struct
    data = path.read_bytes()
    json_len = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + json_len])
    animations = gltf.get("animations", [])
    if animations:  # Blender 给每个物体各存一段动画；合成一段叫 explode 的，网页一次播完
        merged = {"name": "explode", "channels": [], "samplers": []}
        for animation in animations:
            base = len(merged["samplers"])
            merged["samplers"] += animation["samplers"]
            merged["channels"] += [{**c, "sampler": c["sampler"] + base} for c in animation["channels"]]
        gltf["animations"] = [merged]
    for sampler in gltf.get("samplers", []):
        if sampler.get("magFilter") == 9728:
            sampler["minFilter"] = 9987
    text = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    rest = data[20 + json_len:]
    header = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(text) + len(rest))
    path.write_bytes(header + struct.pack("<II", len(text), 0x4E4F534A) + text + rest)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--shot", default="hero")
    parser.add_argument("--scene", default="busy")
    parser.add_argument("--pla", choices=sorted(PLA_COLORS), help="外壳颜色，不填按每款默认")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--glb", action="store_true", help="导出网页 3D 用的 GLB，不渲染")
    args = parser.parse_args(argv)
    variants = json.loads((MINI / "variants.json").read_text(encoding="utf-8"))
    keys = list(variants) if args.all else [args.variant]
    for key in keys:
        pla = args.pla or DEFAULT_PLA.get(key, "oat")
        if args.glb:
            export_glb(key, args.scene, pla)
        else:
            render(key, args.shot, args.scene, pla, args.fast)


main()
