"""Tiny cloud story, Episode 3: character models and approval stills.

Run from the workspace folder:
  tools/Blender.app/Contents/MacOS/Blender --background --factory-startup \
    --python-exit-code 1 --python episode-3/characters.py -- [shot ...] [--scale 50]

Shots: lineup, berry, elephant, mouse (default: all).
Characters face -Y. One unit is roughly half of Berry's height.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stills")
ELEPHANT_SCALE = 1.5  # he towers over Berry, as on the Episode 2 cover


# ---------- materials ----------

def srgb(hex_color):
    h = hex_color.lstrip("#")
    vals = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in vals) + (1,)


def material(name, color, rough=0.6, sss=0.0, sheen=0.0, metal=0.0, coat=0.0,
             emit=0.0, fuzz=0.0, fuzz_scale=45, spots=()):
    """Principled material. `spots` are soft colour patches: (centre, radius, hex)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = (0.25, 0.15, 0.12)
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = srgb(color)
        b.inputs["Emission Strength"].default_value = emit
    if fuzz or spots:
        coord = nt.nodes.new("ShaderNodeTexCoord")
    if fuzz:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = fuzz_scale
        noise.inputs["Detail"].default_value = 6
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = fuzz
        bump.inputs["Distance"].default_value = 0.03
        nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if spots:
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = srgb(color)
        last = rgb.outputs[0]
        for centre, radius, hex_color in spots:
            dist = nt.nodes.new("ShaderNodeVectorMath")
            dist.operation = "DISTANCE"
            dist.inputs[1].default_value = centre
            nt.links.new(coord.outputs["Object"], dist.inputs[0])
            ramp = nt.nodes.new("ShaderNodeMapRange")
            ramp.interpolation_type = "SMOOTHSTEP"
            ramp.inputs["From Min"].default_value = radius * 0.25
            ramp.inputs["From Max"].default_value = radius
            ramp.inputs["To Min"].default_value = 0.85
            ramp.inputs["To Max"].default_value = 0.0
            nt.links.new(dist.outputs["Value"], ramp.inputs["Value"])
            mix = nt.nodes.new("ShaderNodeMixRGB")
            mix.inputs[2].default_value = srgb(hex_color)
            nt.links.new(ramp.outputs[0], mix.inputs[0])
            nt.links.new(last, mix.inputs[1])
            last = mix.outputs[0]
        nt.links.new(last, b.inputs["Base Color"])
    return m


# ---------- geometry ----------

def smooth(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def ball(name, loc, size, mat, rot=(0, 0, 0), seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size if hasattr(size, "__len__") else (size,) * 3
    if mat:
        o.data.materials.append(mat)
    return smooth(o)


def cylinder(name, loc, radius, depth, mat, top=None, rot=(0, 0, 0), bevel=0.02):
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=radius, radius2=radius if top is None else top,
                                    depth=depth, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    smooth(o)
    mod = o.modifiers.new("bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 4
    return o


def blob(name, balls, mat, voxel=0.035, relax=10):
    """Fuse balls [(x, y, z, size), ...] into one soft plush skin with its origin at 0,0,0."""
    parts = [ball("part", b[:3], b[3], None, seg=32) for b in balls]
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    r = o.modifiers.new("remesh", "REMESH")
    r.mode = "VOXEL"
    r.voxel_size = voxel
    s = o.modifiers.new("smooth", "SMOOTH")
    s.factor = 0.5
    s.iterations = relax
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.object
    o.name = name
    o.data.materials.clear()
    o.data.materials.append(mat)
    return smooth(o)


def tube(name, pts, radius, mat, taper=None, cyclic=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    cu.resolution_u = 10
    cu.use_fill_caps = True
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = sp.bezier_points[i]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
        bp.radius = taper[i] if taper else 1
    sp.use_cyclic_u = cyclic
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    cu.materials.append(mat)
    return o


def front(obj, x, z, lift=0.0):
    """Point on the character's front at (x, z), pushed out by `lift`."""
    hit, loc, nor, _ = obj.ray_cast(Vector((x, -10, z)), Vector((0, 1, 0)))
    if not hit:
        raise ValueError(f"No surface at x={x}, z={z} on {obj.name}")
    return loc + nor * lift, nor


def star(name, loc, size, mat, rot=(math.pi / 2, 0, 0)):
    verts = []
    for z in (-0.12, 0.12):
        for i in range(10):
            r = 1 if i % 2 == 0 else 0.48
            a = math.pi / 2 + i * math.pi / 5
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces = [tuple(range(9, -1, -1)), tuple(range(10, 20))]
    faces += [(i, (i + 1) % 10, 10 + (i + 1) % 10, 10 + i) for i in range(10)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = loc, rot, (size,) * 3
    b = o.modifiers.new("bevel", "BEVEL")
    b.width = 0.07
    b.segments = 3
    return o


def elephant_eye(skin, x, z, w, h, iris, lid=None, lashes=False, gaze=(0, 0)):
    """White eye with a large iris, an upper lid and optional lashes. `gaze` is -1..1 right/up."""
    side = 1 if x > 0 else -1
    p, n = front(skin, x, z)
    yaw = math.atan2(n.x, -n.y) * 0.7
    rot = (0, 0, yaw)
    right = Vector((math.cos(yaw), math.sin(yaw), 0))
    out = Vector((math.sin(yaw), -math.cos(yaw), 0))
    up = Vector((0, 0, 1))
    d = w * 0.6

    def at(r, u, lift=0.0):
        """Point on the eyeball at (r, u), as fractions of its half width and height."""
        depth = math.sqrt(max(0.0, 1 - r * r - u * u))
        return p + right * (r * w) + up * (u * h) + out * (depth * d + lift)

    ball("eye", p, (w, d, h), M["sclera"], rot)
    gx, gz = gaze[0] * 0.3, gaze[1] * 0.25
    for name, size, lift, mat in (("iris", 0.7, 0.0, M[iris]), ("pupil", 0.4, 0.012 * w / 0.13, M["eye"])):
        c = at(gx, gz, lift)
        ball(name, c - out * d * 0.13, (w * size, d * 0.3, h * size), mat, rot)
    ball("glint", at(gx - 0.2, gz + 0.3, d * 0.16), (w * 0.17, d * 0.1, h * 0.16), M["glint"], rot, seg=16)
    ball("glint2", at(gx + 0.22, gz - 0.28, d * 0.15), (w * 0.08, d * 0.08, h * 0.08), M["glint"], rot, seg=16)
    if lid:
        cap = ball("lid", p, (w * 1.1, d * 1.22, h * 1.08), lid, rot)
        bm = bmesh.new()
        bm.from_mesh(cap.data)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.5], context="VERTS")
        bm.to_mesh(cap.data)
        bm.free()
    arc = []
    for deg in (172, 150, 120, 90, 60, 30, 8):
        a = math.radians(deg)
        arc.append(p + right * (w * 1.04 * math.cos(a)) + up * (h * (0.12 + 0.5 * math.sin(a)))
                   + out * d * (0.35 + 0.85 * math.sin(a)))
    if lashes:
        tube("lash_line", arc, w * 0.055, M["lash"], taper=[0.4, 0.9, 1, 1, 1, 0.9, 0.4])
        outer = arc[::-1] if side > 0 else arc
        for i, start in enumerate(outer[:4]):
            sweep = right * side * w * (0.42 - 0.1 * i) + up * h * (0.14 + 0.06 * i) + out * w * 0.12
            tube("lash", [start, start + sweep * 0.55 - up * h * 0.03, start + sweep], w * 0.05, M["lash"],
                 taper=[1.2, 0.8, 0.1])


def eye(skin, x, z, w, h, iris_hex, lash=None, blink=0.0):
    side = 1 if x > 0 else -1
    p, n = front(skin, x, z)
    yaw = math.atan2(n.x, -n.y)
    rot = (0, 0, yaw)
    right = Vector((math.cos(yaw), math.sin(yaw), 0))
    out = Vector((math.sin(yaw), -math.cos(yaw), 0))
    up = Vector((0, 0, 1))
    d = w * 0.42

    def at(r, u, o):
        return p + right * r + up * u + out * o

    ball("eye", p, (w, d, h), M["eye"], rot)
    ball("iris", at(0, -h * 0.16, d * 0.22), (w * 0.8, d * 0.86, h * 0.72), M[iris_hex], rot)
    ball("pupil", at(0, -h * 0.02, d * 0.36), (w * 0.5, d * 0.8, h * 0.5), M["eye"], rot)
    ball("glint", at(-w * 0.28, h * 0.4, d * 0.92), (w * 0.24, d * 0.2, h * 0.22), M["glint"], rot)
    ball("glint2", at(w * 0.3, -h * 0.4, d * 0.95), (w * 0.12, d * 0.15, h * 0.1), M["glint"], rot)
    if lash:
        arc = [at(w * 1.08 * math.cos(a), h * 1.05 * math.sin(a), d * 0.35)
               for a in (math.radians(v) for v in (165, 130, 90, 50, 15))]
        tube("lid", arc, w * 0.1, M["lash"], taper=[0.5, 1, 1.2, 1, 0.5])
        base = 25 if side > 0 else 155
        for i in range(3):
            a = math.radians(base + side * i * 17)
            a0 = at(w * 1.05 * math.cos(a), h * 1.05 * math.sin(a), d * 0.35)
            a1 = at(w * 1.5 * math.cos(a), h * (1.35 * math.sin(a) + 0.12), d * 0.5)
            tube("lash", [a0, (a0 + a1) / 2 - up * 0.01, a1], w * 0.07, M["lash"], taper=[1.2, 0.8, 0.1])


def fur(obj, count, length, thickness=0.006):
    """Short plush fur, grown from the mesh and coloured by its own material."""
    ps = obj.modifiers.new("fur", "PARTICLE_SYSTEM").particle_system
    ps.seed = 3
    st = ps.settings
    st.type = "HAIR"
    st.count = count
    st.hair_length = length
    st.hair_step = 3
    st.use_advanced_hair = True
    st.brownian_factor = length * 0.06
    st.child_type = "INTERPOLATED"
    st.rendered_child_count = 12
    st.child_length = 1.0
    st.roughness_2 = length * 0.05
    st.roughness_endpoint = length * 0.05
    st.root_radius = thickness
    st.tip_radius = thickness * 0.15
    st.radius_scale = 1.0
    st.material = 1
    return obj


def on_face(skin, pts, radius, mat, lift=0.01, taper=None, name="line"):
    return tube(name, [front(skin, x, z, lift)[0] for x, z in pts], radius, mat, taper)


def group(name, before):
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    for o in list(bpy.context.scene.objects):
        if o not in before and o is not root and o.parent is None:
            o.parent = root
    return root


# ---------- characters ----------

def make_materials():
    M.update({
        "eye": material("eye", "#160d22", rough=0.08, coat=1),
        "violet": material("violet", "#6a4fc0", rough=0.15, coat=1, emit=0.12),
        "brown": material("brown", "#8a5430", rough=0.15, coat=1, emit=0.1),
        "sclera": material("sclera", "#fdf8f4", rough=0.15, coat=1, sss=0.1),
        "band": material("band", "#8d1119", rough=0.7, sheen=0.3),
        "glint": material("glint", "#ffffff", emit=2.5),
        "lash": material("lash", "#2b1a3d", rough=0.5),
        "brow": material("brow", "#8d80b5", rough=0.8),
        "mouth": material("mouth", "#5a2338", rough=0.5),
        "berry": material("berry", "#35124f", rough=0.18, coat=1, sss=0.1),
        "leaf": material("leaf", "#4d8a3a", rough=0.5),
        "scarf": material("scarf", "#c01822", rough=0.8, sheen=0.3, fuzz=0.35, fuzz_scale=70),
        "gold": material("gold", "#f0b030", rough=0.25, metal=0.75, emit=0.18),
        "black": material("black", "#1b1720", rough=0.35, sheen=0.3),
        "cream": material("cream", "#fbf1df", rough=0.8),
        "whisker": material("whisker", "#fffaf0", rough=0.7, sheen=0.4),
        "pinkskin": material("pinkskin", "#eda3a0", rough=0.55, sss=0.2),
    })


def berry_the_cloud():
    before = set(bpy.context.scene.objects)
    skin_mat = material("cloud", "#f4f0fb", rough=0.85, sss=0.25, sheen=0.6, fuzz=0.14, fuzz_scale=130,
                        spots=[((-0.52, -0.62, 1.02), 0.27, "#ff7f8c"), ((0.52, -0.62, 1.02), 0.27, "#ff7f8c")])
    skin = blob("berry_body", [
        (0, -0.05, 1.18, (0.8, 0.72, 0.68)),
        (0, 0.05, 1.86, 0.48), (-0.45, 0.08, 1.72, 0.41), (0.45, 0.08, 1.72, 0.41),
        (-0.74, 0.12, 1.3, 0.4), (0.74, 0.12, 1.3, 0.4),
        (-0.6, 0.12, 0.93, 0.36), (0.6, 0.12, 0.93, 0.36),
        (0, 0.5, 1.35, 0.62), (-0.4, 0.42, 1.05, 0.45), (0.4, 0.42, 1.05, 0.45),
        (0, 0, 0.5, (0.58, 0.52, 0.42)),
        (-0.3, -0.04, 0.17, (0.23, 0.26, 0.2)), (0.3, -0.04, 0.17, (0.23, 0.26, 0.2)),
    ], skin_mat, relax=8)
    for s in (-1, 1):
        ball("berry_arm", (s * 0.66, -0.3, 0.5), (0.27, 0.17, 0.16), skin_mat, (0, s * 0.5, s * 0.25))
        eye(skin, s * 0.33, 1.2, 0.135, 0.175, "violet", lash=True)
        on_face(skin, [(s * 0.24, 1.53), (s * 0.34, 1.555), (s * 0.44, 1.5)], 0.02, M["brow"],
                taper=[0.6, 1, 0.4])
    on_face(skin, [(-0.1, 0.985), (-0.05, 0.945), (0, 0.935), (0.05, 0.945), (0.1, 0.985)], 0.018, M["mouth"],
            taper=[0.5, 1, 1, 1, 0.5])

    # Scarf: shrink a ring onto the body just under the face.
    ring = []
    for i in range(36):
        a = 2 * math.pi * i / 36
        z = 0.6 - 0.06 * max(0, -math.sin(a))
        d = Vector((math.cos(a), math.sin(a), 0))
        ok, loc, _, _ = skin.ray_cast(Vector((0, 0, z)) + d * 5, -d)
        ring.append(loc - d * 0.01)
    tube("scarf", ring, 0.095, M["scarf"], cyclic=True)
    knot, _ = front(skin, 0.1, 0.55, 0.1)
    ball("knot", knot, (0.13, 0.1, 0.11), M["scarf"])
    for dx, tilt in ((-0.08, 0.3), (0.1, -0.22)):
        t = cylinder("tail", knot + Vector((dx, -0.01, -0.2)), 0.13, 0.32, M["scarf"], top=0.06, rot=(0.12, tilt, 0))
        t.scale.y = 0.3
    star("scarf_star", knot + Vector((0.12, -0.07, -0.24)), 0.055, M["gold"])

    # The cloudberry hat.
    rnd = random.Random(4)
    c = Vector((0.34, -0.12, 2.27))
    count = 42
    for i in range(count):
        z = 1 - 2 * (i + 0.5) / count
        r = math.sqrt(1 - z * z)
        a = i * 2.39996
        ball("drupe", c + Vector((0.2 * r * math.cos(a), 0.2 * r * math.sin(a), 0.22 * z)),
             0.072 + rnd.random() * 0.012, M["berry"], seg=20)
    for ang in (0.2, 1.7, 3.4, 4.9):
        ball("leaf", c + Vector((0.12 * math.cos(ang), 0.12 * math.sin(ang), 0.28)),
             (0.15, 0.07, 0.018), M["leaf"], (0, -0.25, ang), seg=20)
    tube("stem", [c + Vector((0, 0, 0.24)), c + Vector((0.02, 0, 0.34)), c + Vector((0.07, 0, 0.4))], 0.022, M["leaf"])
    return group("Berry", before)


TRUNK_REST = ((0, -1.05, 2.4), (0, -1.42, 2.05), (0, -1.6, 1.6), (-0.02, -1.68, 1.15),
              (-0.08, -1.84, 0.86), (-0.16, -2.1, 0.82))


def trunk_mesh(points, plain, brow):
    """Ribbed trunk: a smooth path with ring wrinkles that fade towards the tip."""
    before = set(bpy.context.scene.objects)
    path = [Vector(v) for v in points]
    pts, radii = [], []
    steps = 72
    for i in range(steps + 1):
        t = i / steps * (len(path) - 1)
        k = min(int(t), len(path) - 2)
        f = t - k
        a, b, c, d = path[max(k - 1, 0)], path[k], path[k + 1], path[min(k + 2, len(path) - 1)]
        pts.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3))
        u = i / steps
        radii.append((0.42 - 0.24 * u ** 0.8) * (1 + 0.035 * (1 - u) * math.sin(i * math.pi / 2)))
    trunk = tube("trunk", pts, 1.0, plain, taper=radii)
    trunk.data.resolution_u = 2
    bpy.ops.object.select_all(action="DESELECT")
    trunk.select_set(True)
    bpy.context.view_layer.objects.active = trunk
    bpy.ops.object.convert(target="MESH")
    fur(smooth(bpy.context.object), 3000, 0.012, 0.004)
    fur(ball("trunk_tip", pts[-1], radii[-1] * 0.99, plain), 400, 0.012, 0.004)
    toward = Vector((-0.25, -0.97, 0.05)).normalized()
    for s in (-1, 1):
        ball("nostril", pts[-1] + toward * radii[-1] * 0.98 + Vector((s * 0.065, 0, 0)), (0.035, 0.025, 0.05),
             brow, seg=16)
    return [o for o in bpy.context.scene.objects if o not in before]


def elephant():
    """Matches the Episode 2 cover: blue-grey, four legs, cream tusks, violet eyes, star hat."""
    before = set(bpy.context.scene.objects)
    blue = "#8694ac"
    skin_mat = material("elephant", blue, rough=0.9, sss=0.08, sheen=0.3, fuzz=0.2, fuzz_scale=50,
                        spots=[((-0.66, -1.02, 2.32), 0.36, "#e8677a"), ((0.66, -1.02, 2.32), 0.36, "#e8677a")])
    plain = material("elephant_plain", blue, rough=0.9, sss=0.08, sheen=0.3, fuzz=0.2, fuzz_scale=50)
    inner = material("ear_inner", "#8a849f", rough=0.9, sheen=0.3, fuzz=0.2, fuzz_scale=50)
    lid = material("eyelid", "#8197b8", rough=0.8, sheen=0.2)
    brow = material("elephant_brow", "#5f6c84", rough=0.9)
    ivory = material("ivory", "#f3e6d0", rough=0.35, sss=0.15, coat=0.3)

    legs = []
    for x, y in ((-0.52, 0.1), (0.52, 0.1), (-0.52, 2.0), (0.52, 2.0)):
        legs += [(x, y, z, size) for z, size in ((1.35, 0.42), (1.05, 0.38), (0.75, 0.36), (0.45, 0.37),
                                                (0.22, (0.41, 0.43, 0.24)))]
    skin = blob("elephant_body", [
        (0, 1.2, 1.85, (0.98, 1.35, 0.85)), (0, 0.3, 1.85, (0.88, 0.7, 0.8)),
        (0, -0.4, 2.65, (0.88, 0.8, 0.84)), (0, -0.3, 2.95, (0.72, 0.68, 0.62)),
        (-0.48, -0.65, 2.32, 0.42), (0.48, -0.65, 2.32, 0.42),
        (0, -0.98, 2.3, (0.45, 0.36, 0.42)),
    ] + legs, skin_mat, voxel=0.05, relax=10)
    fur(skin, 14000, 0.022, 0.005)

    trunk_mesh(TRUNK_REST, plain, brow)

    for s in (-1, 1):
        rot = (0.12, s * 0.16, s * 0.42)
        ear = ball("ear", (s * 1.42, -0.12, 2.55), (0.82, 0.12, 0.98), plain, rot)
        bpy.context.view_layer.update()
        fur(ear, 4000, 0.022, 0.005)
        ball("ear_in", (s * 1.44, -0.19, 2.5), (0.64, 0.08, 0.78), inner, rot)
        tube("tusk", [(s * 0.42, -1.0, 2.12), (s * 0.66, -1.38, 1.7), (s * 0.74, -1.62, 1.38), (s * 0.64, -1.95, 1.42)],
             0.14, ivory, taper=[1.0, 0.95, 0.75, 0.2])
        for i in range(4):
            a = math.radians(-90 + (i - 1.5) * 32)
            ball("toenail", (s * 0.52 + 0.37 * math.cos(a), 0.1 + 0.39 * math.sin(a), 0.12), (0.11, 0.05, 0.09), ivory,
                 (0, 0, a + math.pi / 2), seg=20)
        elephant_eye(skin, s * 0.42, 2.72, 0.19, 0.2, "violet", lid=lid, lashes=True, gaze=(-0.35, -0.35))
        # Inner ends raised: worried but sweet.
        on_face(skin, [(s * 0.22, 3.12), (s * 0.38, 3.1), (s * 0.56, 2.98)], 0.045, brow, 0.03, taper=[1, 1, 0.4])

    # The too-small top hat with its gold star.
    c = Vector((-0.14, -0.35, 3.56))
    tilt = (0.1, -0.14, 0)
    cylinder("hat_brim", c, 0.33, 0.045, M["scarf"], rot=tilt)
    cylinder("hat_crown", c + Vector((-0.03, -0.02, 0.25)), 0.2, 0.46, M["scarf"], top=0.24, rot=tilt, bevel=0.03)
    cylinder("hat_band", c + Vector((-0.01, -0.01, 0.09)), 0.215, 0.12, M["band"], rot=tilt)
    star("hat_star", c + Vector((0.02, -0.24, 0.12)), 0.1, M["gold"], (math.pi / 2, 0.1, 0))
    return group("Elephant", before)


def ringmaster_mouse():
    before = set(bpy.context.scene.objects)
    pelt = material("mouse", "#b9aaa0", rough=0.9, sss=0.12, sheen=0.6, fuzz=0.2, fuzz_scale=160,
                   spots=[((-0.25, -0.38, 0.93), 0.13, "#ec8f8f"), ((0.25, -0.38, 0.93), 0.13, "#ec8f8f")])
    head = blob("mouse_head", [(0, 0, 1.04, (0.4, 0.36, 0.35)), (0, -0.27, 0.95, (0.22, 0.2, 0.16))],
                pelt, voxel=0.022, relax=8)
    ball("nose", (0, -0.49, 0.99), (0.062, 0.05, 0.05), M["pinkskin"])
    coat = blob("coat", [(0, 0, 0.44, (0.32, 0.27, 0.32)), (0, 0.02, 0.28, (0.34, 0.29, 0.18))],
                M["scarf"], voxel=0.02, relax=6)
    ball("shirt", (0, -0.15, 0.5), (0.13, 0.15, 0.2), M["cream"])
    for z in (0.3, 0.4, 0.5):
        for s in (-1, 1):
            p, _ = front(coat, s * 0.17, z, 0.005)
            ball("button", p, 0.026, M["gold"], seg=16)
    for s in (-1, 1):
        ball("bow", (s * 0.075, -0.33, 0.7), (0.08, 0.035, 0.05), M["black"], (0, s * 0.25, 0))
        ball("ear", (s * 0.4, 0.08, 1.33), (0.22, 0.05, 0.22), pelt, (0, 0, s * 0.3))
        ball("ear_in", (s * 0.4, 0.045, 1.33), (0.165, 0.04, 0.165), M["pinkskin"], (0, 0, s * 0.3))
        eye(head, s * 0.155, 1.08, 0.056, 0.072, "brown", lash=False)
        on_face(head, [(s * 0.08, 1.2), (s * 0.16, 1.235), (s * 0.26, 1.19)], 0.036, M["whisker"], 0.02, [0.7, 1.1, 0.35])
        # Curly moustache.
        tube("moustache", [(s * 0.01, -0.47, 0.915), (s * 0.13, -0.47, 0.875), (s * 0.27, -0.4, 0.87),
                           (s * 0.36, -0.36, 0.94), (s * 0.31, -0.37, 1.0), (s * 0.265, -0.39, 0.955)], 0.045,
             M["whisker"], taper=[1, 1.15, 0.85, 0.55, 0.4, 0.2])
        ball("boot", (s * 0.15, -0.06, 0.07), (0.12, 0.18, 0.08), M["black"])
        ball("epaulette", (s * 0.28, 0, 0.66), (0.1, 0.1, 0.05), M["gold"], (0, s * 0.5, 0))
    # His right arm rests on the whistle, his left holds up the star badge.
    tube("arm", [(-0.27, -0.03, 0.6), (-0.4, -0.16, 0.5), (-0.46, -0.28, 0.56)], 0.08, M["scarf"])
    ball("paw", (-0.47, -0.31, 0.58), 0.075, M["pinkskin"])
    tube("arm", [(0.27, -0.03, 0.6), (0.42, -0.14, 0.58), (0.5, -0.26, 0.76)], 0.08, M["scarf"])
    ball("paw", (0.51, -0.29, 0.8), 0.075, M["pinkskin"])
    star("badge", (0.52, -0.34, 0.97), 0.15, M["gold"], (math.pi / 2, 0.12, 0))
    # A whistle bigger than his head, standing beside him.
    w = Vector((-0.74, -0.3, 0.3))
    cylinder("whistle_body", w, 0.3, 0.3, M["gold"], rot=(math.pi / 2, 0, 0), bevel=0.05)
    cylinder("whistle_hole", w + Vector((0, -0.145, 0)), 0.12, 0.03, M["black"], rot=(math.pi / 2, 0, 0))
    bpy.ops.mesh.primitive_cube_add(size=1, location=w + Vector((-0.26, 0, 0.205)))
    mouthpiece = bpy.context.object
    mouthpiece.scale = (0.5, 0.26, 0.17)
    mouthpiece.data.materials.append(M["gold"])
    bev = mouthpiece.modifiers.new("bevel", "BEVEL")
    bev.width, bev.segments = 0.04, 4
    smooth(mouthpiece)
    # Tall top hat.
    c = Vector((-0.03, 0.02, 1.36))
    tilt = (-0.05, -0.1, 0)
    cylinder("hat_brim", c, 0.31, 0.035, M["black"], rot=tilt)
    cylinder("hat_crown", c + Vector((-0.02, 0.01, 0.22)), 0.19, 0.44, M["black"], top=0.225, rot=tilt, bevel=0.03)
    cylinder("hat_band", c + Vector((-0.007, 0, 0.07)), 0.2, 0.09, M["scarf"], rot=tilt)
    tube("tail", [(0.05, 0.25, 0.2), (0.45, 0.4, 0.1), (0.72, 0.25, 0.22), (0.7, 0.15, 0.45)], 0.035, M["pinkskin"],
         taper=[1.2, 1, 0.7, 0.4])
    return group("Mouse", before)


# ---------- circus set, lights, camera ----------

def circus():
    canvas = material("canvas", "#c9a57c", rough=0.95, fuzz=0.25, fuzz_scale=8)
    floor = material("floor", "#7d5038", rough=0.8, fuzz=0.4, fuzz_scale=12)
    curb = material("curb", "#8e1a22", rough=0.75, fuzz=0.2)
    drape = material("drape", "#4a1f55", rough=0.85, sheen=0.4)
    bulb = material("bulb", "#ffd58a", emit=14)
    wire = material("wire", "#3a2418", rough=0.8)

    def cloth(name, y, mat, waves, depth, x0, x1, z0, z1, hem=0.0):
        nx, nz = 160, 24
        verts, faces = [], []
        for j in range(nz + 1):
            for i in range(nx + 1):
                u, v = i / nx, j / nz
                x = x0 + (x1 - x0) * u
                low = z0 + hem * abs(math.sin(u * math.pi * waves / 2))
                verts.append((x, y + depth * math.sin(u * math.pi * 2 * waves) * (1 - 0.3 * v), low + (z1 - low) * v))
        for j in range(nz):
            for i in range(nx):
                a = j * (nx + 1) + i
                faces.append((a, a + 1, a + nx + 2, a + nx + 1))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.materials.append(mat)
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        return smooth(o)

    cloth("tent_wall", 4.2, canvas, 9, 0.1, -10, 10, 0, 15)
    cloth("valance", 3.6, drape, 12, 0.12, -10, 10, 7.6, 15, hem=0.7)
    cloth("curtain_l", 3.3, curb, 5, 0.18, -10, -4.0, 0, 15)
    cloth("curtain_r", 3.3, curb, 5, 0.18, 4.0, 10, 0, 15)
    bpy.ops.mesh.primitive_plane_add(size=40)
    bpy.context.object.data.materials.append(floor)
    ring = [(5.2 * math.cos(a), -1.9 + 4.6 * math.sin(a), 0.2)
            for a in (2 * math.pi * i / 24 for i in range(24)) if math.sin(a) > -0.3]
    ring.sort(key=lambda p: math.atan2(p[1] + 1.9, p[0]) % (2 * math.pi) if p[1] > -1.9 or p[0] < 0 else -1)
    tube("ring_curb", ring, 0.24, curb)
    for x0, z0, x1, z1, sag in ((-6, 8.6, 6, 7.4, 1.0), (-6, 6.9, 6, 9.0, 0.9)):
        pts = []
        for i in range(17):
            t = i / 16
            p = Vector((x0 + (x1 - x0) * t, 2.8, z0 + (z1 - z0) * t - sag * 4 * t * (1 - t)))
            pts.append(p)
            ball("bulb", p - Vector((0, 0, 0.09)), 0.08, bulb, seg=16)
        tube("wire", pts, 0.012, wire)


def light(kind, loc, target, energy, color, size):
    data = bpy.data.lights.new(kind.lower(), kind)
    data.energy = energy
    data.color = srgb(color)[:3]
    if kind == "AREA":
        data.size = size
    else:
        data.spot_size, data.spot_blend = size, 0.7
        data.shadow_soft_size = 0.5
    o = bpy.data.objects.new(kind.lower(), data)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


SHOTS = {  # camera position, look-at point, lens, characters shown {name: (position, turn)}
    "lineup": ((0, -21, 3.2), (0, 0, 3.5), 58,
               {"Elephant": ((0.25, 0.6, 0), 0.0), "Berry": ((-1.75, -2.9, 0), 0.12), "Mouse": ((1.75, -3.2, 0), -0.12)}),
    "berry": ((0, -10.5, 1.8), (0, 0, 1.45), 70, {"Berry": ((0, 0, 0), 0.0)}),
    "elephant": ((0, -20, 3.4), (0, 0, 3.0), 62, {"Elephant": ((0, 0.6, 0), -0.22)}),
    "mouse": ((0, -8.2, 1.3), (-0.17, 0, 1.0), 70, {"Mouse": ((0, 0, 0), 0.0)}),
}


def stage(scale=100):
    """Build the cast, tent, lights and camera. Returns ({name: root}, camera)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make_materials()
    cast = {"Berry": berry_the_cloud(), "Elephant": elephant(), "Mouse": ringmaster_mouse()}
    cast["Elephant"].scale = (ELEPHANT_SCALE,) * 3
    circus()
    light("SPOT", (-4, -9, 9.5), (0, 0, 2.2), 4200, "#ffdcae", 0.75)
    light("AREA", (5, -6, 4), (0, 0, 1.5), 260, "#c9b6ff", 4)
    light("AREA", (2.5, 3.0, 5.5), (0, 0, 1.8), 420, "#ffb566", 2)
    light("AREA", (0, 1.5, 4.5), (0, 4.2, 2.5), 90, "#ffc98c", 3)

    sc = bpy.context.scene
    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = srgb("#6a4a78")
    bg.inputs[1].default_value = 0.35
    cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 64
    sc.eevee.use_raytracing = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.35
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.resolution_percentage = scale
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 90

    return cast, cam


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    scale = 100
    if "--scale" in argv:
        i = argv.index("--scale")
        scale = int(argv[i + 1])
        del argv[i:i + 2]
    shots = argv or list(SHOTS)
    unknown = set(shots) - set(SHOTS)
    if unknown:
        raise SystemExit(f"Unknown shot: {', '.join(unknown)}")

    cast, cam = stage(scale)
    sc = bpy.context.scene
    os.makedirs(OUT, exist_ok=True)
    for shot in shots:
        pos, target, lens, shown = SHOTS[shot]
        for name, root in cast.items():
            place, turn = shown.get(name, ((0, 0, -50), 0))
            root.location = place
            root.rotation_euler = (0, 0, turn)
        cam.location = pos
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = os.path.join(OUT, f"{shot}.jpg")
        bpy.ops.render.render(write_still=True)


M = {}
if __name__ == "__main__":
    main()
