"""THE GENGA DUMMY: the Quaternius mannequin dressed in Genga colours.

  - one body colour per character, in cast order (CAST below): BLUE, LILAC, MINT, CORAL, SUN
  - joints in Genga ink
  - a small Genga G on the chest (white, or Genga ink / blue on the light bodies so it still reads)
  - a white eye-dot on the face that shows exactly where the head is looking

    import genga_dummy as gd
    a = gd.Dummy("ANNA", (0, 0.6, 0), yaw=180, cast=0)     # blue
    b = gd.Dummy("BEN",  (0.9, 0, 0), yaw=-90, cast=1)     # lilac
    print(gd.clay_key([a, b], {"ANNA": "the woman", "BEN": "the man"}))   # the line for the prompt

A Dummy is a genga_kit.Man, so clip(), ik(), look(), move() and hold() all work the same.
Facing gotcha (again, because it matters): at yaw 0 a dummy faces -Y and ITS RIGHT HAND IS AT WORLD -X.
"""
import math
import os
import re
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genga_kit as gk  # noqa: E402

INK = "#1A1B22"
WHITE = "#FFFFFF"
# The cast palette: (word for the prompt, body hex, mark hex).
# BLUE and LILAC are the Genga brand colours. MINT, CORAL and SUN are the three companions picked to sit
# with them: the same soft, saturated "candy" weight, spread round the colour wheel (blue 240, lilac 252,
# mint 160, coral 0, sun 46 degrees), so five figures stay apart in a clay render and on the cream stage
# (no cream or white body: it would vanish into the cyc). In grey, blue is the darkest and sun the lightest.
# See docs/cast.jpg.
# One plain word each, so the video prompt can name them.
CAST = [
    ("BLUE", "#5555FF", WHITE),     # Genga blue: the lead
    ("LILAC", "#A892FF", WHITE),    # Genga lilac
    ("MINT", "#2FCB94", WHITE),     # cool green-teal, far from both blues
    ("CORAL", "#FF6B6B", WHITE),    # warm pink-red, the opposite of mint
    ("SUN", "#FFD447", "#5555FF"),  # warm yellow, the lightest body; Genga-blue G
]

# The official Genga G mark (genga-g-vector.svg, 502 x 491), so the chest mark is the real one.
G_PATH = (
    "M202.713 3.03893C165.853 10.5617 140.701 20.4262 112.453 38.4372C89.2829 53.2106 72.4823 68.2335 54.954 "
    "89.8524C29.8479 120.818 14.1201 153.423 5.64109 192.084C0.101884 217.341 -1.14163 236.211 0.967722 262.995C2.42034 "
    "281.441 4.33463 292.85 8.71093 309.143C19.3996 348.934 42.5681 388.59 73.8748 420.683C82.3728 429.394 102.634 "
    "445.806 113.378 452.682C149.563 475.842 190.244 488.942 231.982 490.878C245.573 491.508 270.497 489.626 283.693 "
    "486.974C320.036 479.669 349.857 465.241 375.798 442.413C385.161 434.174 387.592 431.539 400.741 415.376C404.97 "
    "410.178 413.368 412.679 414.068 419.345L415.799 435.826C417.8 454.882 434.86 468.707 453.903 466.704L462.873 "
    "465.76C486.87 463.236 504.279 441.723 501.757 417.708L482.194 231.446C479.281 203.711 454.452 183.59 426.737 "
    "186.505L281.388 201.793C256.038 204.46 237.666 227.213 240.384 252.575C243.11 278.009 265.827 296.48 291.262 "
    "293.945L372.417 285.854C377.594 285.337 380.904 291.237 377.769 295.392C332.325 355.602 325.95 362.837 308.578 "
    "373.92C294.18 383.104 279.162 388.492 260.436 391.189C213.972 397.883 171.35 382.672 137.4 347.282C85.2447 "
    "292.915 84.4672 202.069 135.68 146.313C160.004 119.83 189.91 105.011 226.888 101.12C251.434 98.536 274.569 101.589 "
    "296.305 110.281C299.3 111.478 302.111 113.081 304.762 114.917L311.773 119.772C333.61 134.896 363.424 130.493 "
    "379.964 109.701L380.923 108.495C397.85 87.218 395.004 56.0053 371.825 41.806C332.346 17.6213 286.57 1.09248 "
    "245.556 0.0189669C236.718 -0.212958 209.11 1.73365 202.713 3.03893Z"
)
G_W, G_H = 502.0, 491.0


# ---------------------------------------------------------------- the G mark as a mesh
def _svg_segments(d):
    toks = re.findall(r"[MCLZmclz]|-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    i, cmd, cur, start = 0, None, None, None
    segs = []                          # ("L", p0, p1) / ("C", p0, c1, c2, p1)
    def num():
        nonlocal i
        v = float(toks[i]); i += 1
        return v
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in "Zz":
                if cur != start:
                    segs.append(("L", cur, start))
                cur = start
                continue
        if cmd == "M":
            cur = start = (num(), num()); cmd = "L"
        elif cmd == "L":
            p = (num(), num()); segs.append(("L", cur, p)); cur = p
        elif cmd == "C":
            c1, c2, p = (num(), num()), (num(), num()), (num(), num())
            segs.append(("C", cur, c1, c2, p)); cur = p
        else:
            raise ValueError(f"unsupported path command {cmd}")
    return segs


def g_mark(name="Genga G", height=0.1, depth=0.003, colour=WHITE, glow=0.0):
    """the official G as a thin solid, centred on the origin, facing -Y (its front), `height` metres tall"""
    if name in bpy.data.objects:
        o = bpy.data.objects[name].copy()
        gk.put(o)
        return o
    s = height / G_H
    def P(p):                           # SVG (x right, y down) -> local (x right, z up), centred
        return Vector(((p[0] - G_W / 2) * s, 0.0, (G_H / 2 - p[1]) * s))
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = depth / 2
    cu.resolution_u = 10
    segs = _svg_segments(G_PATH)
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(segs) - 1)
    pts = sp.bezier_points
    # 2D curves live in the XY plane: build in XY, then stand it up
    def xy(v):
        return Vector((v.x, v.z, 0))
    for k, seg in enumerate(segs):
        bp = pts[k]
        p0 = xy(P(seg[1]))
        bp.co = p0
        bp.handle_left_type = bp.handle_right_type = "FREE"
        if seg[0] == "C":
            bp.handle_right = xy(P(seg[2]))
        else:
            bp.handle_right = p0.lerp(xy(P(seg[2])), 1 / 3)
    for k, seg in enumerate(segs):       # each segment's end handle sits on the next point
        nxt = pts[(k + 1) % len(segs)]
        end = xy(P(seg[-1]))
        nxt.handle_left = xy(P(seg[3])) if seg[0] == "C" else end.lerp(xy(P(seg[1])), 1 / 3)
    sp.use_cyclic_u = True
    tmp = bpy.data.objects.new(name + " curve", cu)
    gk.put(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.transform(Matrix.Rotation(math.radians(90), 4, "X"))      # stand up: its face now looks toward -Y
    for p in me.polygons:
        p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    m = gk.emit(colour, glow, "G glow") if glow else gk.mat(colour, 0.35, name=f"G {colour}")
    o.data.materials.append(m)
    gk.put(o)
    return o


# ---------------------------------------------------------------- the dummy
_SURF = {}


def _surface(rig_arm, rig_mesh):
    """rest-pose ray hits on the source mannequin: chest and face points + normals, in armature space"""
    if _SURF:
        return _SURF
    for pb in rig_arm.pose.bones:
        pb.matrix_basis.identity()
    if rig_arm.animation_data:
        rig_arm.animation_data.action = None
    tmpcol = gk.COL
    tmpcol.objects.link(rig_arm)
    tmpcol.objects.link(rig_mesh)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(rig_mesh, dg)
    inv = rig_mesh.matrix_world.inverted()
    def hit(z, x=0.0):
        o = inv @ Vector((x, -1.0, z))
        d = (inv.to_3x3() @ Vector((0, 1, 0))).normalized()
        loc, nor, _i, _d = bvh.ray_cast(o, d)
        return (rig_mesh.matrix_world @ loc, (rig_mesh.matrix_world.to_3x3() @ nor).normalized())
    b = rig_arm.data.bones
    chest_z = b["spine_03"].head_local.z + 0.62 * (b["spine_03"].tail_local.z - b["spine_03"].head_local.z)
    head_z = b["Head"].head_local.z
    top = max((rig_mesh.matrix_world @ v.co).z for v in rig_mesh.data.vertices)
    eye_z = head_z + 0.52 * (top - head_z)
    _SURF["chest"] = hit(chest_z)
    _SURF["eye"] = hit(eye_z)
    tmpcol.objects.unlink(rig_arm)
    tmpcol.objects.unlink(rig_mesh)
    return _SURF


def _place_on_bone(obj, arm, bone, world_rest):
    """parent obj to a bone, keeping `world_rest` (its world matrix while the rig is in rest pose)"""
    obj.parent = arm
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    bpy.context.view_layer.update()
    obj.matrix_world = world_rest


def _frame(point, normal, up=Vector((0, 0, 1))):
    """a matrix at `point` whose -Y axis is the surface normal (the G's face looks along it)"""
    fwd = -normal.normalized()                 # local +Y points INTO the body
    x = fwd.cross(up).normalized()
    if x.length < 1e-6:
        x = Vector((1, 0, 0))
    z = x.cross(fwd).normalized()
    m = Matrix((x, fwd, z)).transposed().to_4x4()
    m.translation = point
    return m


class Dummy(gk.Man):
    """a Genga dummy. cast = index into CAST (0 blue, 1 lilac, 2 mint, 3 coral, 4 sun),
    or pass colour='#hex' for a custom body (the mark turns white or ink by itself).
    height = metres to the top of the head (overrides scale): height=3.8 for a giant, 1.2 for a child."""

    def __init__(self, name, loc, yaw=0.0, cast=0, scale=1.0, colour=None, mark=True, eye=True, height=None):
        word, body, mark_hex = CAST[cast % len(CAST)]
        if colour:
            body = colour
            mark_hex = INK if _luma(colour) > 0.8 else WHITE
            word = name.upper()
        self.colour_word, self.body_hex = word, body
        super().__init__(name, loc, yaw, scale, height=height)
        for pb in self.arm.pose.bones:                     # make sure we measure in rest pose
            pb.matrix_basis.identity()
        body_m = gk.mat(body, 0.36, coat=0.25, name=f"dummy {word.lower()}")
        joint_m = gk.mat(INK, 0.32, coat=0.4, name="dummy ink joints")
        self.paint(body, INK, body_mat=body_m, joint_mat=joint_m)
        bpy.context.view_layer.update()
        rig = gk._rig()
        surf = _surface(rig["arm"], rig["mesh"])
        to_world = self.arm.matrix_world.copy()
        self.mark = self.eye = None
        if mark:
            p, n = surf["chest"]
            g = g_mark("Genga G", height=0.075, depth=0.006, colour=mark_hex)
            g.name = f"{name} G mark"
            g.data = g.data.copy()
            g.data.materials[0] = gk.mat(mark_hex, 0.3, name=f"G {mark_hex}")
            rest = to_world @ _frame(p + n * 0.009, n)
            _place_on_bone(g, self.arm, "spine_03", rest)
            self.mark = g
        if eye:
            p, n = surf["eye"]
            e = gk.sphere(f"{name} eye-dot", (0, 0, 0), 0.017, gk.emit(WHITE, 1.6, "eye-dot"), scale=(1, 0.45, 1))
            rest = to_world @ _frame(p + n * 0.002, n)
            _place_on_bone(e, self.arm, "Head", rest)
            self.eye = e

    def prompt_name(self):
        return self.colour_word


def _luma(hexc):
    r, g, b = gk.lin(hexc)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def clay_key(dummies, roles):
    """'CLAY KEY: BLUE = the woman. LILAC = the man.' for the video prompt"""
    parts = [f"{d.colour_word} = {roles.get(d.name, d.name)}" for d in dummies]
    return "CLAY KEY: " + ". ".join(parts) + "."
