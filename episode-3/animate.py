"""Tiny cloud story, Episode 3: "The Ringmaster's Whistle" (25 seconds, 9:16).

Run from the workspace folder:
  tools/Blender.app/Contents/MacOS/Blender --background --factory-startup \
    --python-exit-code 1 --python episode-3/animate.py -- --frames 0-599

Options: --frames A-B | a,b,c   --step N (every Nth frame)   --scale PERCENT   --out DIR
Every frame is computed from its time alone, so ranges can render in any order or in parallel.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import characters as C  # noqa: E402

FPS = 24
LENGTH = 25.0


# ---------- easing ----------

def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ramp(t, a, b):
    """0 before a, 1 after b, smooth between."""
    u = clamp((t - a) / (b - a))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def vlerp(a, b, u):
    return Vector(a).lerp(Vector(b), u)


def pulse(t, a, b):
    """Up and back down once between a and b."""
    return math.sin(math.pi * clamp((t - a) / (b - a))) if a < t < b else 0.0


# ---------- extra props ----------

def flat(name, points, mat, y):
    """A flat shape in the XZ plane."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, z) for x, z in points], [], [tuple(range(len(points)))])
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def disc(cx, cz, rx, rz, n=40):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cz + rz * math.sin(2 * math.pi * i / n)) for i in range(n)]


def shade_material():
    """Flat see-through black for the ringmaster's shadow."""
    m = bpy.data.materials.new("shade")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    dark = nt.nodes.new("ShaderNodeEmission")
    dark.inputs["Color"].default_value = C.srgb("#14060f")
    mix.inputs[0].default_value = 0.82
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(dark.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    return m


def shadow_figure():
    """Top hat, big ears and a curly moustache. Origin at its feet, about 3 units tall."""
    before = set(bpy.context.scene.objects)
    m = shade_material()
    # Each part sits a hair further forward so overlaps do not flicker.
    parts = [
        [(-0.75, 0), (0.75, 0), (0.42, 1.35), (-0.42, 1.35)],
        disc(0, 1.6, 0.55, 0.45),
        disc(-0.62, 2.0, 0.34, 0.36), disc(0.62, 2.0, 0.34, 0.36),
        [(-0.6, 2.0), (0.6, 2.0), (0.6, 2.12), (-0.6, 2.12)],
        [(-0.36, 2.08), (0.36, 2.08), (0.44, 3.0), (-0.44, 3.0)],
    ]
    for i, pts in enumerate(parts):
        flat("shadow_part", pts, m, -0.001 * i)
    for s in (-1, 1):
        C.tube("shadow_curl", [(0, -0.02, 1.45), (s * 0.5, -0.02, 1.3), (s * 0.95, -0.02, 1.42),
                               (s * 1.02, -0.02, 1.75), (s * 0.82, -0.02, 1.72)], 0.09, m,
               taper=[1.3, 1.2, 0.8, 0.5, 0.2])
    return C.group("Shadow", before)


def rainbow():
    before = set(bpy.context.scene.objects)
    colours = ("#ff4f5e", "#ffa13d", "#ffe04a", "#5fd46a", "#4aa8ff", "#9b6bff")
    for i, hex_color in enumerate(colours):
        r = 0.95 - i * 0.065
        pts = [(r * math.cos(a), 0, r * math.sin(a)) for a in (math.pi * k / 12 for k in range(13))]
        C.tube("bow_band", pts, 0.034, C.material(f"rain_{i}", hex_color, rough=0.5, emit=0.9))
    return C.group("Rainbow", before)


def tightrope():
    before = set(bpy.context.scene.objects)
    rope = C.material("rope", "#f6dfae", rough=0.6, emit=0.45)
    post = C.material("post", "#b81f2b", rough=0.5)
    C.tube("rope", [(-3.0, 0, 0), (0, 0, -0.16), (3.0, 0, 0)], 0.04, rope)
    for s in (-1, 1):
        C.cylinder("platform", (s * 3.0, 0, -0.12), 0.45, 0.2, post)
        C.cylinder("pole", (s * 3.0, 0, -2.2), 0.08, 4.2, post)
        C.ball("knob", (s * 3.0, 0, 0.06), 0.14, C.M["gold"])
    return C.group("Tightrope", before)


def end_card(cam):
    curve = bpy.data.curves.new("card", "FONT")
    curve.body = "Episode 4?"
    curve.align_x = curve.align_y = "CENTER"
    curve.size = 1.0
    curve.offset = 0.022
    o = bpy.data.objects.new("card", curve)
    bpy.context.collection.objects.link(o)
    curve.materials.append(C.material("card_face", "#fff6d8", emit=2.2))
    back = o.copy()
    back.data = curve.copy()
    back.data.offset = 0.075
    back.data.materials.clear()
    back.data.materials.append(C.material("card_edge", "#5a1438", rough=1))
    bpy.context.collection.objects.link(back)
    back.parent, back.location = o, (0, 0, -0.02)
    o.parent = cam
    return o, back


# ---------- scene handles ----------

def tree(o):
    yield o
    for child in o.children:
        yield from tree(child)


def show(o, visible):
    for item in tree(o):
        item.hide_render = not visible


def named(root, prefix):
    return [o for o in root.children if o.name.split(".")[0] == prefix]


class Scene:
    def __init__(self, scale):
        cast, self.cam = C.stage(scale)
        self.berry, self.ele, self.mouse = cast["Berry"], cast["Elephant"], cast["Mouse"]
        sc = bpy.context.scene
        sc.eevee.taa_render_samples = 12
        sc.eevee.use_raytracing = False
        sc.render.image_settings.quality = 93

        # Lights and glowing bulbs, with their normal strengths, so the tent can go dark.
        self.lights = [(o.data, o.data.energy) for o in sc.objects if o.type == "LIGHT"]
        self.bulb = bpy.data.materials["bulb"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        self.world = sc.world.node_tree.nodes["Background"].inputs[1]
        self.curtain = sc.objects["curtain_r"]
        self.wall_light = next(o for o in sc.objects if o.type == "LIGHT" and o.data == self.lights[3][0])
        self.flash = self.add_light("flash", "#cfe4ff")
        self.spot = self.add_light("moon", "#fff0d0")

        # Elephant: resting trunk, and a second pose curled up over his eyes.
        rest_names = ("trunk", "trunk_tip", "nostril")
        self.trunk_rest = [o for o in self.ele.children if o.name.split(".")[0] in rest_names]
        before = set(sc.objects)
        self.trunk_up = C.trunk_mesh(((0, -1.05, 2.3), (0.35, -1.5, 2.05), (0.72, -1.62, 2.45), (0.5, -1.62, 2.8),
                                      (-0.05, -1.58, 2.78), (-0.6, -1.42, 2.75)),
                                     bpy.data.materials["elephant_plain"], bpy.data.materials["elephant_brow"])
        for o in set(sc.objects) - before:
            o.parent = self.ele

        self.berry_arm = sorted(named(self.berry, "berry_arm"), key=lambda o: o.location.x)[1]
        self.arm_home = self.berry_arm.location.copy()
        self.badge = named(self.mouse, "badge")[0]
        self.badge.parent = None
        self.hat = [(o, o.location.copy()) for n in ("hat_brim", "hat_crown", "hat_band") for o in named(self.mouse, n)]
        eyes = ("eye", "iris", "pupil", "glint", "glint2")
        self.mouse_eyes = [(o, o.scale.copy()) for n in eyes for o in named(self.mouse, n)]

        self.shadow = shadow_figure()
        self.rainbow = rainbow()
        self.rope = tightrope()
        self.card, self.card_edge = end_card(self.cam)

        drop = C.material("drop", "#8fd0ff", rough=0.1, emit=0.9)
        self.drops = [C.ball("drop", (0, 0, 0), (0.045, 0.045, 0.09), drop, seg=12) for _ in range(9)]
        zap = C.material("zap", "#fff27a", emit=9)
        self.bolts = [C.tube("bolt", [(0, 0, 0), (0.16, 0, 0.24), (0.02, 0, 0.3), (0.2, 0, 0.6)], 0.035, zap,
                             taper=[0.3, 1, 1, 0.3]) for _ in range(4)]
        for bolt in self.bolts:
            for p in bolt.data.splines[0].bezier_points:
                p.handle_left_type = p.handle_right_type = "VECTOR"

    def add_light(self, name, hex_color):
        data = bpy.data.lights.new(name, "POINT")
        data.color = C.srgb(hex_color)[:3]
        data.energy = 0
        data.shadow_soft_size = 0.6
        o = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(o)
        return o

    def place(self, root, pos, turn=0.0, lean=0.0, size=1.0, squash=0.0):
        root.location = pos
        root.rotation_euler = (lean, 0, turn)
        base = (C.ELEPHANT_SCALE if root is self.ele else 1.0) * size
        root.scale = (base * (1 + squash * 0.6), base * (1 + squash * 0.6), base * (1 - squash))

    def look(self, pos, target, lens):
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        self.cam.data.lens = lens


ELE_AT = Vector((-0.9, 0.7, 0))
BERRY_START = Vector((1.35, -2.0, 0))
BERRY_EAR = Vector((1.7, 0.25, 3.3))    # snuggled into his ear
BERRY_PEEK = Vector((1.95, -0.1, 3.8))  # leaning out of the ear
BERRY_DOWN = Vector((-0.55, -2.6, 0))
MOUSE_AT = Vector((1.3, -2.9, 0))


def pose(s, t):
    """Set everything for time t (seconds)."""
    # ----- tent light: dim until the job offer, bright for the hiccup -----
    mood = lerp(0.6, 1.0, ramp(t, 17.0, 20.6)) - 0.45 * ramp(t, 21.4, 21.8) * (1 - ramp(t, 22.9, 23.1))
    flash = 0.0
    if 14.0 <= t < 15.3:
        flash = (1 - ramp(t, 14.35, 15.3)) * (0.55 if 14.12 < t < 14.2 else 1.0)
    for data, energy in s.lights:
        data.energy = energy * (mood + flash * 1.1)
    # Throw light on the back wall so the shadow reads.
    wall, energy = s.lights[3]
    looming = ramp(t, 5.9, 6.4) * (1 - ramp(t, 10.2, 10.8))
    wall.energy = energy * (mood + 8 * looming)
    s.wall_light.location = vlerp((0, 1.5, 4.5), (2.8, 0.6, 5.8), looming)
    # Draw the right-hand curtain back so the shadow has bare canvas to climb.
    s.curtain.location.x = 3.0 if 6.0 <= t < 13.0 else 0.0
    s.bulb.default_value = 14 * clamp(mood + flash, 0.15, 1.2)
    s.world.default_value = 0.35 * (mood + flash)

    # ----- elephant -----
    bow = 1 - ramp(t, 1.0, 1.25)
    hop = pulse(t, 1.05, 1.7)
    fear = pulse(t, 7.2, 12.6) and ramp(t, 7.2, 7.7) * (1 - ramp(t, 12.0, 12.6))
    up = ramp(t, 21.6, 22.4)
    shiver = math.sin(t * 38) * 0.012 * fear
    breathe = math.sin(t * 2.2) * 0.006
    s.place(s.ele, ELE_AT + Vector((shiver, 0, hop * 0.45)), turn=-0.06,
            lean=0.13 * bow - 0.05 * up + 0.03 * fear, squash=breathe + 0.04 * fear - 0.03 * hop)
    covering = 7.55 < t < 12.2
    for o in s.trunk_rest:
        o.hide_render = covering
    for o in s.trunk_up:
        o.hide_render = not covering

    # ----- Berry -----
    s.berry_arm.location = s.arm_home
    squash, lean, turn, size = math.sin(t * 3.1) * 0.012, 0.0, 0.1, 1.0
    if t < 3.0:
        pos = BERRY_START + Vector((0, 0, pulse(t, 1.05, 1.65) * 0.8))
        lean = 0.3 * bow
        squash += -0.1 * pulse(t, 1.05, 1.35) + 0.14 * pulse(t, 1.6, 1.9)
        turn = -0.15
    elif t < 4.4:
        u = ramp(t, 3.35, 4.2)
        pos = BERRY_START.lerp(BERRY_EAR, u) + Vector((0, 0, math.sin(math.pi * u) * 2.0))
        size = lerp(1.0, 0.62, u)
        squash += 0.18 * pulse(t, 3.0, 3.35) - 0.15 * pulse(t, 3.35, 3.9)
        turn = -0.3 * u
    elif t < 16.0:
        peek = ramp(t, 13.0, 13.7)
        pos = BERRY_EAR.lerp(BERRY_PEEK, peek) + Vector((0, 0, math.sin(t * 5) * 0.015))
        size, turn = 0.62, -0.1
        squash += 0.22 * pulse(t, 13.85, 14.0) - 0.2 * pulse(t, 14.0, 14.4)  # hiccup
        pos = pos + Vector((0, 0, 0.3 * pulse(t, 14.0, 14.45)))
    else:
        u = ramp(t, 16.0, 16.8)
        pos = BERRY_PEEK.lerp(BERRY_DOWN, u) + Vector((0, 0, math.sin(math.pi * u) * 0.9))
        size = lerp(0.62, 1.0, u)
        turn = lerp(-0.1, 0.42, u) - 0.3 * ramp(t, 22.9, 23.2)
        squash += 0.16 * pulse(t, 16.8, 17.15)
        lean = -0.16 * up * (1 - ramp(t, 22.9, 23.2))
        squash += 0.13 * pulse(t, 22.45, 22.85) - 0.06 * pulse(t, 22.85, 23.1)  # gulp
        me = ramp(t, 18.0, 18.35) * (1 - ramp(t, 19.0, 19.35))  # "me?"
        s.berry_arm.location = s.arm_home.lerp(Vector((0.2, -0.78, 0.66)), me)
        lean += 0.09 * pulse(t, 23.6, 24.6)
        turn += 0.07 * math.sin((t - 23) * 4.2) * ramp(t, 23.2, 23.6)
    s.place(s.berry, pos, turn=turn, lean=lean, size=size, squash=squash)

    # ----- rain from her hiding place -----
    raining = 4.7 < t < 13.2
    for i, d in enumerate(s.drops):
        phase = (t * 1.5 + i * 0.37) % 1.0
        d.hide_render = not raining
        d.location = (1.75 + (i % 3) * 0.28 - 0.28, -0.3 - (i % 2) * 0.1, 3.1 - phase * 2.4)

    # ----- hiccup lightning -----
    zapping = 14.0 <= t < 14.55
    for i, bolt in enumerate(s.bolts):
        bolt.hide_render = not zapping or (int(t * 24) + i) % 3 == 0
        a = (-1.15, -0.45, 0.45, 1.15)[i]
        bolt.location = pos + Vector((math.sin(a) * 1.05, -0.5, 1.25 + math.cos(a) * 0.95))
        bolt.rotation_euler = (0, a, 0)
        bolt.scale = (1.25,) * 3
    s.flash.location = pos + Vector((0, -1.6, 1.6))
    s.flash.data.energy = 900 * flash

    # ----- the shadow climbs the wall, then shrinks to nothing much -----
    show(s.shadow, 6.0 <= t < 10.7)
    climb = ramp(t, 6.0, 9.4)
    shrink = ramp(t, 9.9, 10.7)
    step = abs(math.sin((t - 6) * math.pi * 1.25)) * 0.14 * (1 - shrink)
    big = vlerp((4.4, 3.05, 0.2), (3.7, 3.05, 1.6), climb)
    s.shadow.location = big.lerp(Vector((2.5, -0.5, 0.0)), shrink) + Vector((0, 0, step))
    s.shadow.scale = (lerp(lerp(1.3, 2.05, climb), 0.3, shrink),) * 3

    # ----- ringmaster -----
    present = t >= 10.55
    show(s.mouse, present)
    pop = ramp(t, 10.55, 10.95)
    walk = ramp(t, 11.0, 12.7)
    mpos = vlerp((2.5, -1.0, 0), MOUSE_AT, walk)
    mpos.z = abs(math.sin(t * 11)) * 0.09 * (1 - ramp(t, 12.4, 12.8)) * pop
    nod = pulse(t, 19.1, 19.45) + pulse(t, 19.5, 19.85)
    s.place(s.mouse, mpos, turn=lerp(-0.1, -0.5, ramp(t, 16.2, 17.0)),
            lean=0.22 * nod - 0.14 * up, size=max(0.01, pop + 0.15 * pulse(t, 10.7, 11.15)))
    wide = 1 + 0.35 * ramp(t, 14.05, 14.2) * (1 - ramp(t, 15.8, 16.2))
    for o, scale in s.mouse_eyes:
        o.scale = scale * wide
    off = ramp(t, 16.3, 17.0) * (1 - ramp(t, 21.0, 21.5))  # hat off for the offer
    for o, home in s.hat:
        o.location = home + Vector((-0.62, -0.18, -0.34)) * off + Vector((0, 0, 0.35 * math.sin(math.pi * off)))

    # ----- the star badge: out of the hat, offered, pinned on her scarf -----
    s.badge.hide_render = not 16.9 <= t
    in_hat = mpos + Vector((-0.5, -0.4, 1.3))
    offered = mpos + Vector((-0.6, -0.55, 1.05))
    bpy.context.view_layer.update()
    pinned = s.berry.matrix_world @ Vector((-0.2, -0.93, 0.55))
    held = in_hat.lerp(offered, ramp(t, 17.0, 17.8)) + Vector((0, 0, 0.05 * math.sin(t * 6)))
    fly = ramp(t, 20.0, 20.7)
    s.badge.location = held.lerp(pinned, fly) + Vector((0, -0.4, 0.3)) * math.sin(math.pi * fly)
    s.badge.scale = (lerp(0.2, 0.2, fly) * ramp(t, 16.9, 17.3) + 0.09 * pulse(t, 20.6, 21.1) - 0.05 * fly,) * 3
    s.badge.rotation_euler = (math.pi / 2, math.sin(math.pi * fly) * 3.0 + 0.1, turn * fly)

    # ----- rainbow -----
    grow = ramp(t, 20.8, 21.5)
    show(s.rainbow, grow > 0.01)
    s.rainbow.location = pos + Vector((0, 0.1, 2.55))
    s.rainbow.scale = (max(0.01, grow),) * 3

    # ----- tightrope and its spotlight -----
    show(s.rope, t >= 20.9)
    s.rope.location = (0.2, 1.0, 7.1)
    lit = 1.0 if t >= 21.6 else 0.0
    s.spot.location = (0.2, -0.8, 8.4)
    s.spot.data.energy = 2200 * lit
    for o in s.rope.children:
        o.hide_render = not 21.6 <= t < 23.0

    # ----- end card -----
    card = ramp(t, 23.45, 24.0)
    for o in (s.card, s.card_edge):
        o.hide_render = card <= 0.01
    camera(s, t, pos)
    k = s.cam.data.lens / 50
    s.card.location = (0, -1.27 / k, -5)  # nearer than Berry, so nothing covers it
    s.card.scale = (0.27 / k * (card + 0.14 * pulse(t, 23.7, 24.2)),) * 3
    s.card.rotation_euler = (0, 0, 0)


def camera(s, t, berry):
    """Cuts between set-ups, each with a slow drift."""
    def drift(a, b, pos0, pos1, tgt0, tgt1, lens):
        u = ramp(t, a, b)
        s.look(vlerp(pos0, pos1, u), vlerp(tgt0, tgt1, u), lens)

    if t < 3.0:
        drift(0, 3, (0.2, -21, 3.5), (0.2, -19.5, 3.4), (0.1, 0, 3.1), (0.1, 0, 3.0), 52)
    elif t < 6.0:
        drift(3.4, 5.6, (0.2, -20, 3.6), (1.2, -16.5, 4.0), (0.3, 0, 3.0), (1.2, 0, 3.7), 55)
    elif t < 13.0:
        # One continuous shot: the shadow climbs, shrinks, and becomes a mouse.
        if t < 9.8:
            drift(6, 9.8, (1.2, -22, 3.6), (1.8, -21.5, 3.9), (1.2, 0, 3.3), (1.8, 0, 3.8), 52)
        else:
            drift(10.4, 12.8, (1.8, -21.5, 3.9), (1.3, -14.5, 2.2), (1.8, 0, 3.8), (0.9, 0, 1.6), 52)
    elif t < 15.1:
        drift(13, 15, (1.9, -12.0, 4.7), (2.0, -10.6, 4.6), (1.9, 0, 4.4), (2.0, 0, 4.5), 66)
    elif t < 16.0:
        drift(15.1, 16, (1.15, -10.5, 1.5), (1.15, -10.0, 1.45), (1.1, -2.9, 1.1), (1.1, -2.9, 1.1), 70)
    elif t < 21.4:
        drift(16, 20.5, (0.3, -16.5, 3.0), (0.3, -14.0, 2.5), (0.35, -2.0, 1.9), (0.2, -2.4, 1.6), 58)
    elif t < 23.0:
        drift(21.6, 22.3, (0.2, -18, 2.8), (0.2, -23, 3.6), (0.2, -2.0, 2.0), (0.2, 0, 4.2), 46)
    else:
        face = berry + Vector((0, 0, 1.3))
        drift(23, 25, face + Vector((0.3, -10.0, 0.45)), face + Vector((0.2, -8.6, 0.35)), face, face, 66)


# ---------- main ----------

def parse_frames(text):
    frames = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        frames += range(int(a), int(b or a) + 1)
    return frames


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"--frames": f"0-{int(LENGTH * FPS) - 1}", "--step": "1", "--scale": "100",
            "--out": os.path.join(C.HERE, "frames")}
    for i in range(0, len(argv), 2):
        if argv[i] not in opts:
            raise SystemExit(f"Unknown option: {argv[i]}")
        opts[argv[i]] = argv[i + 1]

    s = Scene(int(opts["--scale"]))
    sc = bpy.context.scene
    os.makedirs(opts["--out"], exist_ok=True)
    for frame in parse_frames(opts["--frames"])[::int(opts["--step"])]:
        pose(s, frame / FPS)
        sc.render.filepath = os.path.join(opts["--out"], f"{frame:04d}.jpg")
        bpy.ops.render.render(write_still=True)
        print(f"FRAME {frame}", flush=True)


if __name__ == "__main__":
    main()
