"""Non-human stand-ins for the clay previs, kept clay-clean: a puddle, a blob mass that rises out of the ground,
and a lumpy creature built on a Genga dummy. Same seed, same shape.

    import genga_blobs as gb
    p = gb.puddle("puddle", (0, 1, gk.ground_z(0, 1)), 0.7, "#2FCB94", seed=3)
    gb.grow(p, 10, 30)                                   # the puddle spreads (whole-scale keys, no flat discs)
    b = gb.rise_from_ground("riser", (0, 1, gk.ground_z(0, 1)), 30, 96, height=1.6, colour="#2FCB94", seed=3)
    c = gb.creature("BEAST", (2, 1, 0), yaw=180, cast=2, height=2.5, seed=5)   # a Dummy: clip()/ik()/look() all work

A rising blob is a metaball: its balls start inside the puddle and swell up through `stages`
(a low lump, a body, a top / head), each a little off-centre so it never reads as a snowman.
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genga_dummy as gd  # noqa: E402
import genga_kit as gk  # noqa: E402

grow, shrink = gk.grow, gk.shrink


def puddle(name, loc, radius=0.6, colour="#2FCB94", seed=1, wobble=0.22, thickness=0.012, gloss=0.18, points=48):
    """a flat, irregular, glossy pool lying on the ground at `loc` (give it gk.ground_z(x, y) for z)"""
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, math.tau) for _ in range(4)]
    amp = [wobble * a for a in (0.55, 0.3, 0.18, 0.1)]

    def r_at(a):
        return radius * (1 + sum(amp[k] * math.sin((k + 2) * a + ph[k]) for k in range(4)))

    def build(bm):
        top, bot = [], []
        for i in range(points):
            a = math.tau * i / points
            r = r_at(a)
            top.append(bm.verts.new((r * math.cos(a), r * math.sin(a), thickness)))
            bot.append(bm.verts.new((r * 1.02 * math.cos(a), r * 1.02 * math.sin(a), 0.0)))
        bm.faces.new(top)
        for i in range(points):
            j = (i + 1) % points
            bm.faces.new((bot[i], bot[j], top[j], top[i]))

    m = gk.mat(colour, gloss, coat=0.6, name=f"puddle {colour}")
    o = gk.mesh_obj(name, build, m, smooth=True)
    o.location = loc
    gk.put(o)
    return o


def rise_from_ground(name, loc, start, end, height=1.6, colour="#2FCB94", seed=1, stages=3, width=0.55,
                     lean=0.12, resolution=0.04):
    """a blob mass that grows out of the ground at `loc` from frame `start` to `end`, stage by stage.
    height = how tall it ends up (metres); width = how fat; lean = how far it slumps to one side.
    Returns the metaball object (parent things to it, or shrink() it away later)."""
    rnd = random.Random(seed)
    mb = bpy.data.metaballs.new(name)
    mb.resolution = resolution * 2
    mb.render_resolution = resolution
    mb.threshold = 0.6
    o = bpy.data.objects.new(name, mb)
    o.location = loc
    gk.put(o)
    o.data.materials.append(gk.mat(colour, 0.32, coat=0.35, name=f"blob {colour}"))
    side = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0))
    side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
    span = max(end - start, stages)
    balls = []
    # the base: a wide, low pool of balls that swells first
    for k in range(5):
        a = math.tau * k / 5 + rnd.uniform(-0.4, 0.4)
        d = width * rnd.uniform(0.3, 0.6)
        balls.append(dict(co=(d * math.cos(a), d * math.sin(a), 0.0), r=width * rnd.uniform(0.55, 0.7),
                          f0=start, f1=start + span * 0.3, scale=(1.3, 1.3, 0.5)))
    # the column: overlapping balls stacked up the lean, each stage's balls rise and swell after the one below,
    # so the mass is always joined to the ground (it climbs out of the puddle, it never floats)
    per = 3
    n = stages * per
    step = height * 0.82 / n
    for i in range(n):
        u = (i + 1) / n
        s = i // per
        z = step * (i + 0.5)
        off = side * lean * height * u * u + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)) * width * 0.16
        r = max(width * (0.95 - 0.45 * u) * rnd.uniform(0.8, 1.15), step * 1.6)
        f0 = start + span * (0.1 + 0.62 * s / stages + 0.06 * (i % per))
        f1 = start + span * (0.28 + 0.72 * (s + 1) / stages)
        balls.append(dict(co=(off.x, off.y, z), r=r, f0=f0, f1=min(f1, end), scale=(1.0, 0.9, 1.0)))
    # a lopsided top lump so the silhouette is never round
    top = balls[-1]
    o2 = Vector(top["co"]) + side.cross(Vector((0, 0, 1))) * top["r"] * 0.5 + Vector((0, 0, top["r"] * 0.35))
    balls.append(dict(co=tuple(o2), r=top["r"] * 0.7, f0=top["f0"] + span * 0.05, f1=top["f1"], scale=(1, 1, 1)))
    for b in balls:
        e = mb.elements.new()
        e.type = "ELLIPSOID"
        e.size_x, e.size_y, e.size_z = b["scale"]
        f0, f1 = int(round(b["f0"])), int(round(b["f1"]))
        e.co = (b["co"][0] * 0.3, b["co"][1] * 0.3, -b["r"])        # starts sunk below the ground, tiny
        e.radius = 0.0
        e.keyframe_insert("co", frame=start - 1 if f0 > start else f0)
        e.keyframe_insert("radius", frame=start - 1 if f0 > start else f0)
        e.keyframe_insert("co", frame=f0)
        e.keyframe_insert("radius", frame=f0)
        over = int(round((f1 - f0) * 0.82))
        e.co = (b["co"][0], b["co"][1], b["co"][2] * 1.04)
        e.radius = b["r"] * 1.06                                    # a little overshoot, then settle
        e.keyframe_insert("co", frame=f0 + over)
        e.keyframe_insert("radius", frame=f0 + over)
        e.co = b["co"]
        e.radius = b["r"]
        e.keyframe_insert("co", frame=f1)
        e.keyframe_insert("radius", frame=f1)
    return o


def lumps(dummy, colour=None, seed=1, count=7, size=1.0):
    """clay lumps sunk into a dummy's back, shoulders, head and arms (parented to its bones, so they act with it).
    Offsets are in his own frame (right / back / up), measured in rest pose, so they sit on the body at any scale."""
    rnd = random.Random(seed)
    arm = dummy.arm
    body = colour or dummy.body_hex
    m = gk.mat(body, 0.38, coat=0.2, name=f"lump {body}")
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    k = arm.scale.z
    right, back, up = gk.right_of(dummy.yaw), -gk.facing(dummy.yaw), Vector((0, 0, 1))
    # (bone, radius, right, back, up): all in metres for a 1.83 m dummy
    spots = [("spine_03", 0.13, 0.0, 0.07, 0.02), ("spine_03", 0.10, 0.10, 0.05, 0.10),
             ("spine_03", 0.10, -0.11, 0.05, 0.08), ("spine_02", 0.12, 0.02, 0.07, 0.0),
             ("Head", 0.07, 0.05, 0.04, 0.12), ("upperarm_l", 0.075, 0.0, 0.02, 0.04),
             ("upperarm_r", 0.08, 0.0, 0.02, 0.04), ("lowerarm_l", 0.055, 0.0, 0.02, 0.02),
             ("lowerarm_r", 0.055, 0.0, 0.02, 0.02), ("neck_01", 0.08, 0.0, 0.06, 0.0)]
    rnd.shuffle(spots)
    made = []
    for bone, r, dx, dy, dz in spots[:count]:
        if bone not in arm.pose.bones:
            continue
        head = arm.matrix_world @ arm.pose.bones[bone].head
        p = head + (right * dx + back * dy + up * dz) * k * size
        rr = r * k * size * rnd.uniform(0.85, 1.2)
        sc = (1.0, rnd.uniform(0.8, 1.0), rnd.uniform(0.8, 1.05))
        sph = gk.sphere(f"{dummy.name} lump {bone}", (0, 0, 0), rr, m, segments=24)
        gd._place_on_bone(sph, arm, bone, Matrix.Translation(p) @ Matrix.Diagonal((*sc, 1.0)))
        made.append(sph)
    return made


def creature(name, loc, yaw=0.0, cast=2, height=2.4, seed=1, colour=None, lumpy=True, hunch=1.12, mark=False):
    """a non-human stand-in: a Genga dummy, broadened and hunched (non-uniform scale), with clay lumps.
    It's still a Dummy, so clip(), ik(), look(), move() work. hunch > 1 = wider and heavier."""
    d = gd.Dummy(name, loc, yaw, cast=cast, colour=colour, height=height, mark=mark)
    if lumpy:
        lumps(d, seed=seed)
    s = d.arm.scale.z
    d.arm.scale = (s * hunch, s * hunch, s)          # broaden after the lumps are placed (they ride along)
    bpy.context.view_layer.update()
    return d
