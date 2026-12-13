"""Genga Previs build kit for Blender 5.3. Import it from a scene script:

    import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import genga_kit as gk

Run scene scripts headless, one scene per process (in background mode Blender only evaluates
animation in the active scene):

    blender -b --factory-startup -noaudio --python my_scene.py -- --stills
    blender -b --factory-startup -noaudio --python my_scene.py -- --frames 0,48,95
    blender -b --factory-startup -noaudio --python my_scene.py -- --film --range 0:96

AXES AND FACING (the gotcha that crossed arms once):
  +X right, +Y away from a camera at yaw 0, +Z up, 1 unit = 1 metre.
  A Man at yaw 0 faces -Y (toward that camera). So HIS RIGHT HAND IS AT WORLD -X.
  yaw +90 faces +X, yaw -90 faces -X, yaw 180 faces +Y. Mirror nothing by eye: work it out.

What's here:
  scene setup     args, setup_scene()
  materials       lin(), mat(), emit(), volume(), tex()  (tex = a Poly Haven texture set)
  geometry        box(), cyl(), sphere(), empty(), light(), key(), key_energy(), key_emit(), room(), trim()
  Poly Haven      asset(name, loc, rotz, scale, only=[mesh indices]) with an import cache,
                  bounds(), top_z() (contact heights from the vertices), back_side(), seat_facing_yaw()
  mannequins      class Man: UAL rig copy, tint, clip() NLA layering, ik(), look(), move(), hold()
  one take        remap_keys(), retime_action(), retime_object_nla(), oner_x(), build_oner()
  camera          camera(), truck(), camera_report()
  output          render_frames(), render_film(), encode(), main_render()
"""
import glob
import json
import math
import os
import shutil
import subprocess
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, "setup"))
import common as _C  # noqa: E402  (stdlib only; shared with setup/)

FPS = 24


# ================================================================== args + config
class Args:
    """flags after `--` on the Blender command line"""

    def __init__(self, argv=None):
        argv = sys.argv if argv is None else argv
        self.raw = argv[argv.index("--") + 1:] if "--" in argv else []

    def has(self, flag):
        return flag in self.raw

    def get(self, flag, default=None, cast=str):
        if flag in self.raw:
            i = self.raw.index(flag)
            if i + 1 < len(self.raw):
                return cast(self.raw[i + 1])
        return default

    def frames(self):
        v = self.get("--frames")
        return [int(x) for x in v.split(",")] if v else None

    def range(self, n):
        v = self.get("--range")
        if v:
            a, b = (int(x) for x in v.split(":"))
            return a, b
        return 0, n


ARGS = Args()


def config():
    data = _C.data_dir()
    cfg = _C.load_config(data)
    if not cfg:
        raise SystemExit(f"No Genga Previs config in {data}. Run setup/install.py first (setup/check.py tells you why).")
    return cfg


_CFG = {}


def cfg():
    if not _CFG:
        _CFG.update(config())
    return _CFG


def ph_path():
    return cfg()["polyhaven"]


# ================================================================== scene
SC = None
COL = None


def setup_scene(aspect="9:16", fps=FPS, frames=96, draft=None, name="GENGA PREVIS", engine="EEVEE"):
    """Empty scene, EEVEE, AgX. 9:16 = 720x1280, 16:9 = 1280x720. Returns the scene."""
    global SC, COL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SC = bpy.context.scene
    SC.name = name
    COL = SC.collection
    SC.render.fps = fps
    w, h = (720, 1280) if aspect == "9:16" else (1280, 720) if aspect == "16:9" else (1024, 1024)
    SC.render.resolution_x, SC.render.resolution_y = w, h
    SC.render.resolution_percentage = 100
    SC.frame_start, SC.frame_end = 0, frames - 1
    draft = ARGS.has("--film") if draft is None else draft
    for eng in (("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if engine == "EEVEE" else (engine,)):
        try:
            SC.render.engine = eng
            break
        except TypeError:
            pass
    E = SC.eevee
    for attr, val in (("taa_render_samples", 24 if draft else 64), ("use_shadows", True), ("use_raytracing", True),
                      ("use_volumetric_shadows", True), ("volumetric_tile_size", "4"), ("use_gtao", True),
                      ("shadow_ray_count", 2), ("shadow_step_count", 8), ("use_fast_gi", True)):
        try:
            setattr(E, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        E.ray_tracing_options.resolution_scale = "2"
    except (AttributeError, TypeError):
        pass
    SC.view_settings.view_transform = "AgX"
    for look in (ARGS.get("--look", "AgX - Punchy"), "AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            SC.view_settings.look = look
            break
        except TypeError:
            pass
    SC.render.image_settings.file_format = "PNG"
    SC.render.film_transparent = False
    SC.render.use_motion_blur = ARGS.has("--blur")
    SC.render.motion_blur_shutter = 0.5
    return SC


def _sc():
    global SC, COL
    if SC is None:
        SC = bpy.context.scene
        COL = SC.collection
    return SC


def lin(h):
    """'#RRGGBB' (sRGB) -> linear RGB list"""
    h = h.lstrip("#")
    s = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in s]


def hdri_file(hdri):
    """True = the kit's interior HDRI; a Poly Haven id (e.g. 'kloofendal_43d_clear_puresky') = that HDRI in the
    data folder; anything else = a file path"""
    if hdri is True:
        return cfg().get("hdri")
    if isinstance(hdri, str) and not os.path.isfile(hdri):
        p = os.path.join(ph_path(), f"{hdri}_2k.hdr")
        return p if os.path.isfile(p) else None
    return hdri


def world(hexc="#2A2A2E", strength=0.3, hdri=None, hdri_strength=0.4, rotz=0.0, show_background=True, sky=None,
          tint=0.65):
    """flat colour world, or an HDRI (True = the kit's HDRI, or a Poly Haven id) for light and reflections.
    show_background=False: the HDRI still lights the scene, but the camera sees a flat sky in `hexc`, or a vertical
    gradient sky=(top hex, horizon hex). Use it outdoors: an HDRI's trees and buildings never show behind the clay.
    tint (0-1): how far the HDRI's colour is pulled toward `hexc` (0.65 keeps clay neutral; 0.2 keeps a warm sun)."""
    _sc()
    w = bpy.data.worlds.new("world")
    SC.world = w
    try:
        w.use_nodes = True
    except AttributeError:
        pass
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    if hdri:
        path = hdri_file(hdri)
        if path and os.path.isfile(path):
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = bpy.data.images.load(path, check_existing=True)
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Rotation"].default_value = (0, 0, math.radians(rotz))
            tc = nt.nodes.new("ShaderNodeTexCoord")
            nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
            # tint the HDRI toward the flat colour so it lights without colouring the clay
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs["Factor"].default_value = tint
            nt.links.new(env.outputs["Color"], mix.inputs[6])
            mix.inputs[7].default_value = (*lin(hexc), 1)
            nt.links.new(mix.outputs[2], bg.inputs["Color"])
            bg.inputs["Strength"].default_value = hdri_strength
            if not show_background:
                _camera_sky(nt, bg, hexc, strength, sky)
            return w
    bg.inputs["Color"].default_value = (*lin(hexc), 1)
    bg.inputs["Strength"].default_value = strength
    if sky:
        _camera_sky(nt, bg, hexc, strength, sky)
    return w


def _camera_sky(nt, light_bg, hexc, strength, sky=None):
    """what the camera sees behind everything: a flat colour or a gradient; light still comes from `light_bg`"""
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.inputs["Strength"].default_value = max(strength, 0.6)
    if sky:
        top, horizon = sky
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs[0])      # the view direction: z 0 at the horizon, 1 up
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (*lin(horizon), 1)
        ramp.color_ramp.elements[1].position = 0.4
        ramp.color_ramp.elements[1].color = (*lin(top), 1)
        nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], cam_bg.inputs["Color"])
    else:
        cam_bg.inputs["Color"].default_value = (*lin(hexc), 1)
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(light_bg.outputs[0], mix.inputs[1])
    nt.links.new(cam_bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


# ================================================================== materials
_M = {}


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mat(hexc, rough=0.7, metal=0.0, name=None, alpha=1.0, transmission=0.0, coat=0.0, sheen=0.0):
    key = (hexc, rough, metal, alpha, transmission, coat, sheen)
    if key in _M:
        return _M[key]
    m = bpy.data.materials.new(name or f"m {hexc}")
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = (*lin(hexc), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.25
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*lin(hexc), 1)
    _M[key] = m
    return m


def emit(hexc, strength, name="emit"):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*lin(hexc), 1)
    e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def volume(density, hexc="#FFFFFF", name="haze", anisotropy=0.3):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = density
    v.inputs["Color"].default_value = (*lin(hexc), 1)
    v.inputs["Anisotropy"].default_value = anisotropy
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(v.outputs[0], o.inputs["Volume"])
    return m


def tex(folder, scale=1.0, tint=None, rough=None, name=None, strength=1.0):
    """a Poly Haven texture set (diff/rough/nor_gl jpg), box-projected in object space.
    `tint` multiplies the colour; `strength` < 1 fades the texture toward the tint (clay-ish)."""
    key = ("tex", folder, scale, tint, rough, strength)
    if key in _M:
        return _M[key]
    d = os.path.join(ph_path(), folder)

    def f(kind):
        g = glob.glob(os.path.join(d, f"*_{kind}_*.jpg"))
        return g[0] if g else None

    if not f("diff"):
        print(f"[genga-previs] texture {folder} missing, using flat clay (run setup/install.py)")
        return mat(tint or "#CFCAC2", rough if rough is not None else 0.8)
    m = bpy.data.materials.new(name or folder)
    try:
        m.use_nodes = True
    except AttributeError:
        pass
    nt = m.node_tree
    b = _bsdf(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    def img(path, non_color=False):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        if non_color:
            n.image.colorspace_settings.name = "Non-Color"
        n.projection = "BOX"
        n.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n

    col = img(f("diff")).outputs["Color"]
    if tint:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(col, mix.inputs[6])
        mix.inputs[7].default_value = (*lin(tint), 1)
        col = mix.outputs[2]
    if strength < 1:
        fade = nt.nodes.new("ShaderNodeMix")
        fade.data_type = "RGBA"
        fade.inputs["Factor"].default_value = 1 - strength
        nt.links.new(col, fade.inputs[6])
        fade.inputs[7].default_value = (*lin(tint or "#D8D2C8"), 1)
        col = fade.outputs[2]
    nt.links.new(col, b.inputs["Base Color"])
    if rough is not None:
        b.inputs["Roughness"].default_value = rough
    elif f("rough"):
        nt.links.new(img(f("rough"), True).outputs["Color"], b.inputs["Roughness"])
    if f("nor_gl"):
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.8
        nt.links.new(img(f("nor_gl"), True).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    _M[key] = m
    return m


# ================================================================== geometry
def put(o, parent=None):
    _sc()
    COL.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def mesh_obj(name, build, m, smooth=False, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    build(bm)
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=3, affect="EDGES", profile=0.5)
    bm.to_mesh(me)
    bm.free()
    if smooth or bevel:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    if m:
        o.data.materials.append(m)
    return o


def _rot(rot):
    return Euler([math.radians(a) for a in rot])


def box(name, loc, size, m, rot=(0, 0, 0), parent=None, bevel=0.0):
    def b(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = mesh_obj(name, b, m, bevel=bevel)
    o.location = loc
    o.rotation_euler = _rot(rot)
    return put(o, parent)


def cyl(name, loc, r1, r2, h, m, verts=32, rot=(0, 0, 0), parent=None):
    def b(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r1, radius2=r2, depth=h)
    o = mesh_obj(name, b, m, True)
    o.location = loc
    o.rotation_euler = _rot(rot)
    return put(o, parent)


def sphere(name, loc, r, m, scale=(1, 1, 1), parent=None, segments=32):
    def b(bm):
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=segments // 2, radius=r)
    o = mesh_obj(name, b, m, True)
    o.location = loc
    o.scale = scale
    return put(o, parent)


def empty(name, loc=(0, 0, 0), parent=None, rot=(0, 0, 0), size=0.1):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = size
    o.location = loc
    o.rotation_euler = _rot(rot)
    return put(o, parent)


def point(name, loc):
    return empty(name, loc)


def light(name, kind, loc, energy, hexc="#FFFFFF", rot=(0, 0, 0), size=0.5, spot=None, blend=0.15, parent=None,
          target=None, shadow=True):
    d = bpy.data.lights.new(name, kind)
    d.energy = energy
    d.color = lin(hexc)
    if kind == "AREA":
        d.size = size
    elif kind in ("POINT", "SPOT"):
        d.shadow_soft_size = size
    elif kind == "SUN":
        d.angle = math.radians(size)
    if kind == "SPOT":
        d.spot_size = math.radians(spot or 45)
        d.spot_blend = blend
    try:
        d.use_shadow = shadow
    except AttributeError:
        pass
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = _rot(rot)
    put(o, parent)
    if target is not None:
        aim(o, target)
    return o


def aim(obj, target):
    """point an object's -Z (lights, cameras) at a world point"""
    t = Vector(target) if not hasattr(target, "matrix_world") else target.matrix_world.translation
    d = t - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return obj


def key(o, f, loc=None, rot=None, scale=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=f)
    if rot is not None:
        o.rotation_euler = _rot(rot)
        o.keyframe_insert("rotation_euler", frame=f)
    if scale is not None:
        o.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
        o.keyframe_insert("scale", frame=f)


def key_energy(lo, f, e):
    lo.data.energy = e
    lo.data.keyframe_insert("energy", frame=f)


def key_emit(m, f, v):
    s = next(n for n in m.node_tree.nodes if n.type == "EMISSION").inputs["Strength"]
    s.default_value = v
    s.keyframe_insert("default_value", frame=f)


def room(w, back, front, h, wall_m, floor_m, ceil_m=None, side_m=None, sides=True):
    """floor, back wall, side walls (and a ceiling if ceil_m); the room is open toward -Y (the camera)"""
    box("floor", (0, (back + front) / 2, -0.05), (w + 0.4, back - front, 0.1), floor_m)
    box("back wall", (0, back + 0.05, h / 2), (w + 0.4, 0.1, h), wall_m)
    if sides:
        box("left wall", (-w / 2 - 0.05, (back + front) / 2, h / 2), (0.1, back - front, h), side_m or wall_m)
        box("right wall", (w / 2 + 0.05, (back + front) / 2, h / 2), (0.1, back - front, h), side_m or wall_m)
    if ceil_m:
        box("ceiling", (0, (back + front) / 2, h + 0.05), (w + 0.4, back - front, 0.1), ceil_m)


def trim(w, back, front, h, m, base=0.12, crown=0.08, sides=True):
    """skirting + crown moulding"""
    for z, hh in ((base / 2, base), (h - crown / 2, crown)):
        box("trim back", (0, back - 0.012, z), (w, 0.025, hh), m)
        if sides:
            box("trim left", (-w / 2 + 0.012, (back + front) / 2, z), (0.025, back - front, hh), m)
            box("trim right", (w / 2 - 0.012, (back + front) / 2, z), (0.025, back - front, hh), m)


# ================================================================== Poly Haven assets
_LIB = {}


def _import(name):
    if name in _LIB:
        return _LIB[name]
    hits = glob.glob(os.path.join(ph_path(), name, "*_1k.gltf"))
    if not hits:
        raise SystemExit(f"Poly Haven model '{name}' isn't installed. Run setup/install.py "
                         f"(or add it: any polyhaven.com model id works with the same 1k glTF layout).")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=hits[0])
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        for c in o.users_collection:
            c.objects.unlink(o)
    _LIB[name] = new
    bpy.context.view_layer.update()
    return new


def asset(name, loc=(0, 0, 0), rotz=0.0, scale=1.0, only=None, parent=None, label=None, clay=None):
    """place a copy of a Poly Haven model under an empty. `only` = indices of its mesh objects to keep
    (print asset_parts(name) to see them). `clay` = a hex colour to swap every material for matte clay."""
    src = _import(name)
    meshes = [o for o in src if o.type == "MESH"]
    keep = set(meshes[i].name for i in only) if only is not None else None
    g = empty(label or name, loc, parent, rot=(0, 0, rotz))
    g.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
    mp = {}
    for o in src:
        if o.type == "MESH" and keep is not None and o.name not in keep:
            continue
        c = o.copy()
        put(c)
        if clay and c.type == "MESH":
            c.data = c.data.copy()
            for i in range(len(c.data.materials)):
                c.data.materials[i] = mat(clay, 0.75)
        mp[o] = c
    for o, c in mp.items():
        if o.parent in mp:
            c.parent = mp[o.parent]
            c.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        else:
            c.parent = g
            c.matrix_parent_inverse = Matrix()
            c.matrix_basis = o.matrix_world.copy()
    return g


def asset_parts(name):
    """[(index, mesh name, size)] so you can pick `only=` without guessing"""
    out = []
    for i, o in enumerate(o for o in _import(name) if o.type == "MESH"):
        out.append((i, o.name, tuple(round(v, 3) for v in o.dimensions)))
    return out


def _pts(name, only=None):
    meshes = [o for o in _import(name) if o.type == "MESH"]
    if only is not None:
        meshes = [meshes[i] for i in only]
    return [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]


def bounds(name, only=None):
    """(min Vector, max Vector) of the model as imported (before asset() scale/rotation)"""
    p = _pts(name, only)
    return (Vector((min(v.x for v in p), min(v.y for v in p), min(v.z for v in p))),
            Vector((max(v.x for v in p), max(v.y for v in p), max(v.z for v in p))))


def top_z(name, scale=1.0, only=None, near=None, radius=0.25):
    """MEASURE, DON'T GUESS: the height of a surface to rest things on = highest vertex + 2 mm.
    `near=(x, y)` (model space) only looks at vertices within `radius` of that point (e.g. a chair seat)."""
    p = _pts(name, only)
    if near is not None:
        p = [v for v in p if math.hypot(v.x - near[0], v.y - near[1]) < radius] or p
    s = scale[2] if hasattr(scale, "__len__") else scale
    return max(v.z for v in p) * s + 0.002


def obj_top_z(obj):
    """highest world z of a placed object's meshes (after scale/rotation)"""
    bpy.context.view_layer.update()
    zs = [(o.matrix_world @ v.co).z for o in [obj, *obj.children_recursive] if o.type == "MESH"
          for v in o.data.vertices]
    return max(zs) + 0.002


def back_side(name):
    """+1 if the tall part (a chair's backrest) is at +Y in model space, -1 if at -Y"""
    p = _pts(name)
    top = max(v.z for v in p)
    hi = [v.y for v in p if v.z > 0.75 * top]
    return 1 if sum(hi) / len(hi) > 0 else -1


def seat_facing_yaw(name, person_yaw):
    """rotation for a chair so its seat faces the same way as a person with `person_yaw` (people face local -Y)"""
    return person_yaw + (0 if back_side(name) > 0 else 180)


def chair_for(name, person_xy, person_yaw, back=0.30, label=None, clay=None):
    """put a chair under a seated person: the seat centre sits `back` metres behind their root"""
    x, y = person_xy
    cx = x - back * math.sin(math.radians(person_yaw))
    cy = y + back * math.cos(math.radians(person_yaw))
    return asset(name, (cx, cy, 0), seat_facing_yaw(name, person_yaw), label=label or f"chair {name}", clay=clay)


def facing(yaw):
    """unit vector a person with this yaw faces"""
    r = math.radians(yaw)
    return Vector((math.sin(r), -math.cos(r), 0))


def right_of(yaw):
    """unit vector toward a person's RIGHT hand side (world). At yaw 0 that is -X."""
    r = math.radians(yaw)
    return Vector((-math.cos(r), -math.sin(r), 0))


# ================================================================== mannequins (Quaternius UAL)
_RIG = {}


def _rig():
    if _RIG:
        return _RIG
    c = cfg()
    if not (c.get("ual1") and os.path.isfile(c["ual1"]) and c.get("ual2") and os.path.isfile(c["ual2"])):
        raise SystemExit("The Quaternius animation library isn't installed. Run setup/install.py and follow its steps.")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=c["ual1"])
    new = [o for o in bpy.data.objects if o not in before]
    arm = [o for o in new if o.type == "ARMATURE"][0]
    mesh = [o for o in new if o.type == "MESH" and o.name.startswith("Mannequin")][0]
    before2 = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=c["ual2"])        # UAL2's actions land on the same skeleton
    for o in set(bpy.data.objects) - before2:
        bpy.data.objects.remove(o)
    for o in new:
        for col in list(o.users_collection):
            col.objects.unlink(o)
    _RIG.update(arm=arm, mesh=mesh)
    return _RIG


def rest_height():
    """the mannequin's height at scale 1 (top of the head, metres), measured from the mesh"""
    if "h" not in _RIG:
        m = _rig()["mesh"]
        _RIG["h"] = max((m.matrix_world @ Vector(c)).z for c in m.bound_box)
    return _RIG["h"]


def actions():
    """every animation the library offers (UAL1 + UAL2), sorted"""
    _rig()
    return sorted(a.name for a in bpy.data.actions if not a.name.startswith("A_TPose"))


def _forward_axis(arm, bone):
    """which local axis of `bone` points out of the face (armature -Y) in rest"""
    m = arm.data.bones[bone].matrix_local.to_3x3()
    best = None
    for name, v in (("X", (1, 0, 0)), ("Y", (0, 1, 0)), ("Z", (0, 0, 1))):
        for sgn, pre in ((1, "TRACK_"), (-1, "TRACK_NEGATIVE_")):
            d = (m @ Vector(v)) * sgn
            score = d.dot(Vector((0, -1, 0)))
            if best is None or score > best[0]:
                best = (score, pre + name)
    return best[1]


class Man:
    """one rigged mannequin. Faces local -Y at yaw 0, so HIS RIGHT HAND IS AT WORLD -X at yaw 0.

        m = Man("ANNA", (0, 0.5, 0), yaw=180)
        m.clip("Sitting_Idle_Loop", 0, 96, hold=True)           # base layer
        m.clip("Sitting_Talking_Loop", 24, 72, blend_in=6, blend_out=6)   # stacks on top
        m.ik("r", [(30, (x, y, z), 0.0), (40, (x, y, z), 1.0)])    # right hand to a point
        m.look(target, [(0, 0.9)])                                # head aims at an object
    """

    def __init__(self, name, loc, yaw=0.0, scale=1.0, body="#ECE8E0", joint="#7C7C80", body_rough=0.45, height=None):
        """height (metres, top of the head) overrides scale: height=3.8 for a giant, 1.2 for a child.
        Everything you key in world space (ik targets, move() paths, carry spots) must be sized for him too:
        a walk clip covers ground in proportion to his scale."""
        r = _rig()
        if height:
            scale = height / rest_height()
        self.name = name
        self.arm = r["arm"].copy()
        self.arm.data = r["arm"].data
        self.arm.animation_data_clear()
        self.arm.name = name
        put(self.arm)
        self.mesh = r["mesh"].copy()
        self.mesh.name = name + " body"
        put(self.mesh)
        self.mesh.parent = self.arm
        for md in self.mesh.modifiers:
            if md.type == "ARMATURE":
                md.object = self.arm
        self.mesh.data = r["mesh"].data.copy()
        self.paint(body, joint, body_rough)
        self.arm.location = loc
        self.arm.rotation_mode = "XYZ"
        self.arm.rotation_euler = Euler((0, 0, math.radians(yaw)))
        self.arm.scale = (scale,) * 3
        self.yaw = yaw
        self.s = scale
        self.arm.animation_data_create()
        self.tracks = []
        self.ik_t = {}

    def paint(self, body, joint, body_rough=0.45, body_mat=None, joint_mat=None):
        mats = self.mesh.data.materials
        for i, m in enumerate(mats):
            is_joint = "Joint" in m.name or (hasattr(m, "get") and m.get("genga_joint"))
            if is_joint:
                mats[i] = joint_mat or mat(joint, 0.55)
                mats[i]["genga_joint"] = 1
            else:
                mats[i] = body_mat or mat(body, body_rough)

    def change_body(self, frame, body, joint=None, body_rough=0.4, body_mat=None):
        """a transformation beat: from `frame` on he wears a new body colour (e.g. a white suit), joints too if given.
        Done with a second copy of his mesh that takes over at `frame`, so it renders cleanly with no material keys."""
        new = self.mesh.copy()
        new.data = self.mesh.data.copy()
        new.name = f"{self.name} body from {frame}"
        put(new)
        new.parent = self.arm
        for md in new.modifiers:
            if md.type == "ARMATURE":
                md.object = self.arm
        mats = new.data.materials
        for i, m in enumerate(mats):
            if "Joint" in m.name or (hasattr(m, "get") and m.get("genga_joint")):
                if joint:
                    mats[i] = mat(joint, 0.4)
                    mats[i]["genga_joint"] = 1
            else:
                mats[i] = body_mat or mat(body, body_rough)
        hide_after(self.mesh, frame, children=False)
        hide_until(new, frame, children=False)
        return new

    # --- animation
    def clip(self, action, start, end, a_from=None, a_to=None, speed=1.0, blend_in=0, blend_out=0, hold=False,
             influence=None):
        """an NLA strip on its own track; later tracks play on top of earlier ones.
        influence = [(frame, value), ...] fades a layer in and out."""
        if action not in bpy.data.actions:
            raise SystemExit(f"No action '{action}'. Pick from gk.actions().")
        a = bpy.data.actions[action]
        tr = self.arm.animation_data.nla_tracks.new()
        tr.name = action
        st = tr.strips.new(action, int(start), a)
        try:
            st.action_slot = a.slots[0]
        except (AttributeError, IndexError, TypeError):
            pass
        st.action_frame_start = a.frame_range[0] if a_from is None else a_from
        st.action_frame_end = a.frame_range[1] if a_to is None else a_to
        length = (st.action_frame_end - st.action_frame_start) / speed
        st.scale = 1.0 / speed
        st.repeat = max(1.0, (end - start) / max(length, 1))
        st.frame_end = end
        st.blend_in, st.blend_out = blend_in, blend_out
        st.extrapolation = "HOLD_FORWARD" if hold else "NOTHING"
        st.use_sync_length = False
        if influence:
            st.use_animated_influence = True
            for f, v in influence:
                st.influence = v
                st.keyframe_insert("influence", frame=f)
        self.tracks.append(tr)
        return st

    def pose_at(self, action, frame_in_action, start, end):
        """hold one frame of an action as a pose (e.g. a reach at its furthest point)"""
        return self.clip(action, start, end, a_from=frame_in_action, a_to=frame_in_action + 1, hold=True)

    def ik(self, side, keys, pole=None, chain=2):
        """keys: [(frame, (x,y,z) world or None, influence)]. Drives hand_<side> ('l'/'r') to the point.
        Remember: at yaw 0 his right ('r') hand is at world -X."""
        b = f"lowerarm_{side}"
        if side not in self.ik_t:
            t = empty(f"{self.name} IK {side}")
            c = self.arm.pose.bones[b].constraints.new("IK")
            c.target = t
            c.chain_count = chain
            c.use_tail = True
            if pole is not None:
                p = empty(f"{self.name} pole {side}", pole)
                c.pole_target = p
                c.pole_angle = math.radians(-90)
            self.ik_t[side] = (t, c)
        t, c = self.ik_t[side]
        for f, pos, inf in keys:
            if pos is not None:
                key(t, f, loc=pos)
            c.influence = inf
            c.keyframe_insert("influence", frame=f)
        return t

    def look(self, target, keys, bone="Head", name="look", max_turn=120.0, cap=0.55):
        """damped-track the head at `target` (an object; use point()). keys: [(frame, influence)]
        A head can't turn much past 90 degrees: if the target is more than `max_turn` degrees off his body's facing
        at a key, that key's influence is capped at `cap` (else the head folds into the chest) and a CHECK line says
        so. Turn the body toward it with move() (yaw) for a real look over the shoulder. max_turn=None turns it off."""
        pb = self.arm.pose.bones[bone]
        c = pb.constraints.new("DAMPED_TRACK")
        c.name = name
        c.target = target
        c.track_axis = _forward_axis(self.arm, bone)
        sc = _sc()
        for f, v in keys:
            if max_turn is not None and v > cap:
                sc.frame_set(f)
                fw = self.arm.matrix_world.to_3x3() @ Vector((0, -1, 0))
                d = target.matrix_world.translation - self.arm.matrix_world.translation
                fw.z = d.z = 0
                if fw.length > 1e-6 and d.length > 1e-6 and math.degrees(fw.angle(d)) > max_turn:
                    print(f"[genga-previs] CHECK {self.name}: {target.name} is {math.degrees(fw.angle(d)):.0f} deg "
                          f"off his facing at frame {f}; look capped at {cap} (turn his body with move())")
                    v = cap
            c.influence = v
            c.keyframe_insert("influence", frame=f)
        if keys and max_turn is not None:
            sc.frame_set(0)
        return c

    def move(self, keys):
        """root keys: [(frame, (x,y,z), yaw or None)] for walking, turning, shifting in a chair"""
        for f, p, yaw in keys:
            self.arm.location = p
            self.arm.keyframe_insert("location", frame=f)
            if yaw is not None:
                self.arm.rotation_euler = Euler((0, 0, math.radians(yaw)))
                self.arm.keyframe_insert("rotation_euler", frame=f)

    def hold(self, obj, bone="hand_r", offset=(0, 0.08, 0), rot=(0, 0, 0)):
        """put a prop in a hand (it follows the bone). Use for pencils, phones, cups."""
        c = obj.constraints.new("CHILD_OF")
        c.target = self.arm
        c.subtarget = bone
        c.set_inverse_pending = False
        obj.location = offset
        obj.rotation_euler = _rot(rot)
        return c

    def carry(self, obj, start, end, bone="hand_r", settle=None, keep_keys=True):
        """pick a prop up at `start` and carry it in the hand until `end` (baked, one key per frame).
        The grip is measured at `start`, so the prop never jumps; before `start` and after `end` it stays put.
        `settle` = (x, y, z) world spot to drop it onto at `end` (e.g. a plate top), else it stays where the hand left it.
        keep_keys=True (default) keeps the prop's other keys (scale, visibility, earlier moves) and only writes
        location + rotation from start-1 to the end; keep_keys=False clears all its animation first (the old way)."""
        sc = _sc()
        if not keep_keys:
            obj.animation_data_clear()
        sc.frame_set(start - 1)
        home = obj.matrix_world.copy()
        sc.frame_set(start)
        pb = self.arm.pose.bones[bone]
        hand = self.arm.matrix_world @ pb.matrix
        gap = (hand.translation - obj.matrix_world.translation).length
        if gap > 0.12:
            print(f"[genga-previs] CHECK {self.name}: the {bone} is {gap * 100:.0f} cm from {obj.name} at frame {start}"
                  " - the hand doesn't reach it. Move the prop closer, lean him in (move()), or re-aim the IK.")
        t0, q0, _s0 = obj.matrix_world.decompose()           # grip from position + rotation only, so a prop
        rel = hand.inverted() @ (Matrix.Translation(t0) @ q0.to_matrix().to_4x4())   # keyed small or hidden still works
        mats = {}
        for f in range(start, end + 1):
            sc.frame_set(f)
            mats[f] = self.arm.matrix_world @ self.arm.pose.bones[bone].matrix @ rel
        for f, m in [(start - 1, home)] + sorted(mats.items()):
            loc, rot, _s = m.decompose()
            obj.location, obj.rotation_euler = loc, rot.to_euler()
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("rotation_euler", frame=f)
        if settle is not None:
            loc, rot, _s = mats[end].decompose()
            obj.location, obj.rotation_euler = Vector(settle), (0, 0, rot.to_euler().z)
            obj.keyframe_insert("location", frame=end + 3)
            obj.keyframe_insert("rotation_euler", frame=end + 3)
        sc.frame_set(0)

    def bone_world(self, bone, frame=None):
        """world position of a bone's head at a frame (evaluated), for checking contact"""
        if frame is not None:
            _sc().frame_set(frame)
        return self.arm.matrix_world @ self.arm.pose.bones[bone].head

    def tail_world(self, bone, frame=None):
        if frame is not None:
            _sc().frame_set(frame)
        return self.arm.matrix_world @ self.arm.pose.bones[bone].tail


# ================================================================== the one take (retiming)
def remap_keys(fcs, g):
    """move every key x -> g(x) (handles too)"""
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.co.x = g(kp.co.x)
            kp.handle_left.x = g(kp.handle_left.x)
            kp.handle_right.x = g(kp.handle_right.x)
        fc.update()


def _bags(act):
    bags = []
    for layer in getattr(act, "layers", []):
        for st in layer.strips:
            bags += [cb.fcurves for cb in st.channelbags]
    if hasattr(act, "fcurves"):
        try:
            bags.append(act.fcurves)
        except AttributeError:
            pass
    return bags


def retime_action(act, g):
    """remap every key of an action (Blender 5 layered or legacy)"""
    for fcs in _bags(act):
        remap_keys(fcs, g)


def retime_object_nla(obj, base, k):
    """put an object's NLA strips into a new slot: frame x -> base + x*k.
    Strips are parked far away first (in reverse order) so they never collide while they move."""
    ad = obj.animation_data
    if not ad:
        return
    g = (lambda x: base + x * k)
    for tr in ad.nla_tracks:
        strips = list(tr.strips)
        starts = [st.frame_start for st in strips]
        for st in reversed(strips):
            st.frame_start_ui += 20000
        for st, s0 in zip(strips, starts):
            st.scale = st.scale * k
            st.frame_start_ui = g(s0)
            remap_keys(st.fcurves, g)        # animated influence follows the strip


def oner_x(f, pitch, slot, x0, ease=24):
    """one steady truck that never stops: a quadratic ease-in over `ease` frames, then pitch/slot metres a frame.
    Wall k (between room k and k+1) passes the lens at frame slot*(k+1)."""
    v = pitch / slot
    if f >= ease:
        return x0 + v * f
    return x0 + v * (ease / 2 + f * f / (2 * ease))     # starts at rest, joins the cruise at f = ease


def build_oner(builders, slot=120, pitch=5.0, local_frames=None):
    """build several rooms side by side and re-time each room's own animation onto equal slots.

    builders: functions that build one room around x=0 on their own local timeline (0..local_frames[i]).
    Returns (room roots, total frames). Room i is moved to x = pitch*i and plays in frames [slot*i, slot*(i+1)).
    """
    roots = []
    for i, fn in enumerate(builders):
        objs0, acts0 = set(_sc().objects), set(bpy.data.actions)
        fn()
        root = empty(f"ROOM {i + 1}", (pitch * i, 0, 0))
        new = [o for o in SC.objects if o not in objs0 and o is not root]
        for o in new:
            if o.parent is None and not any(c.type == "CHILD_OF" for c in o.constraints):
                o.parent = root
        n = (local_frames[i] if local_frames else slot)
        k = slot / n
        base = slot * i
        g = (lambda b, kk: (lambda x: b + x * kk))(base, k)
        for act in set(bpy.data.actions) - acts0:
            retime_action(act, g)
        for o in new:
            retime_object_nla(o, base, k)
        roots.append(root)
        print(f"[genga-previs] room {i + 1} at x={pitch * i:.1f} m, frames {base}-{base + slot - 1}, speed x{1 / k:.2f}")
    return roots, slot * len(builders)


# ================================================================== camera
def camera(name="CAM", lens=35.0, loc=(0, -4, 1.5), tilt=0.0, pan=0.0, sensor=36.0, fit="AUTO", clip=(0.05, 200),
           dof=None, roll=0.0):
    """a camera at `loc`, level, looking along +Y, then tilted down by `tilt` degrees and panned by `pan`.
    roll = Dutch angle in degrees (positive tips the horizon clockwise... check a still).
    Lens mm is full frame (36 mm across the LONG side of the frame with fit AUTO): say so in prompts.
    dof = (focus object or distance, f-stop) for depth of field."""
    d = bpy.data.cameras.new(name)
    d.lens = lens
    d.sensor_fit = fit
    d.sensor_width = sensor
    d.clip_start, d.clip_end = clip
    if dof:
        d.dof.use_dof = True
        tgt, fstop = dof
        if hasattr(tgt, "matrix_world"):
            d.dof.focus_object = tgt
        else:
            d.dof.focus_distance = float(tgt)
        d.dof.aperture_fstop = fstop
    c = bpy.data.objects.new(name, d)
    put(c)
    c.location = loc
    c.rotation_euler = Euler((math.radians(90 - tilt), 0, math.radians(pan)))
    if roll:
        c.rotation_euler.rotate_axis("Z", math.radians(-roll))
    _sc().camera = c
    return c


def look_at(cam, target, roll=0.0):
    aim(cam, target)
    if roll:
        cam.rotation_euler.rotate_axis("Z", math.radians(roll))
    return cam


def truck(cam, frames, x0, x1, ease_in=24, ease_out=0, every=1):
    """a lateral slider move from x0 to x1 over `frames`, eased (smoothstep-like) at the ends you ask for.
    Keys every frame so the speed is exactly what you measured, not what Bezier handles feel like."""
    n = frames - 1
    for f in range(0, frames, every):
        cam.location.x = x0 + (x1 - x0) * _ease(f / n if n else 1, ease_in / max(n, 1), ease_out / max(n, 1))
        cam.keyframe_insert("location", index=0, frame=f)
    return cam


def _ease(t, a, b):
    """constant speed in the middle, quadratic ramps of length a (start) and b (end), as fractions of the move"""
    t = min(max(t, 0.0), 1.0)
    v = 1.0 / (1 - a / 2 - b / 2)          # cruise speed so the area is 1
    if a and t < a:
        return v * t * t / (2 * a)
    if b and t > 1 - b:
        u = 1 - t
        return 1 - v * u * u / (2 * b)
    return v * (t - a / 2)


def camera_report(cam, frames, path):
    """camera data per frame (position, rotation, lens) as JSON: the numbers that go into the prompt"""
    out = []
    for f in frames:
        _sc().frame_set(f)
        m = cam.matrix_world
        e = m.to_euler()
        out.append(dict(frame=f, t=round(f / _sc().render.fps, 3), x=round(m.translation.x, 4),
                        y=round(m.translation.y, 4), z=round(m.translation.z, 4),
                        tilt_deg=round(90 - math.degrees(e.x), 2), pan_deg=round(math.degrees(e.z), 2),
                        lens_mm=round(cam.data.lens, 1)))
    for a, b in zip(out, out[1:]):
        b["speed_m_s"] = round(math.dist((a["x"], a["y"], a["z"]), (b["x"], b["y"], b["z"])) * _sc().render.fps
                               / max(b["frame"] - a["frame"], 1), 3)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(fps=_sc().render.fps, resolution=[_sc().render.resolution_x, _sc().render.resolution_y],
                       sensor_mm=cam.data.sensor_width, sensor_fit=cam.data.sensor_fit, frames=out), f, indent=1)
    return path


# ================================================================== visibility and pop-ins
def _vis_key(obj, f, hidden, children=True):
    for o in [obj] + (list(obj.children_recursive) if children else []):
        o.hide_render = hidden
        o.hide_viewport = hidden
        o.keyframe_insert("hide_render", frame=f)
        o.keyframe_insert("hide_viewport", frame=f)
        ad = o.animation_data
        if ad and ad.action:
            for fcs in _bags(ad.action):
                for fc in fcs:
                    if fc.data_path in ("hide_render", "hide_viewport"):
                        for kp in fc.keyframe_points:
                            kp.interpolation = "CONSTANT"


def hide_until(obj, frame, children=True):
    """hidden before `frame`, visible from it (a prop that only exists from its pickup on, a card for a later shot)"""
    _vis_key(obj, 0, True, children)
    _vis_key(obj, frame, False, children)


def hide_after(obj, frame, children=True):
    """visible until `frame`, hidden from it"""
    _vis_key(obj, 0, False, children)
    _vis_key(obj, frame, True, children)


def show_between(obj, start, end, children=True):
    """visible only in frames start..end-1 (e.g. anything parented to one shot's camera, see shot())"""
    _vis_key(obj, 0, start > 0, children)
    _vis_key(obj, start, False, children)
    _vis_key(obj, end, True, children)


def grow(obj, start, end, final=None, hold_from=0):
    """scale from nothing at `start` to `final` (default: its current scale) at `end`, hidden-small before.
    Keys the WHOLE scale vector, so nothing shows as a flat disc while it's 'gone'."""
    final = tuple(obj.scale) if final is None else (final if hasattr(final, "__len__") else (final,) * 3)
    for f, s in ((hold_from, (0.0, 0.0, 0.0)), (start, (0.0, 0.0, 0.0)), (end, final)):
        obj.scale = s
        obj.keyframe_insert("scale", frame=f)
    obj.scale = final


def shrink(obj, start, end, initial=None):
    """the reverse of grow(): full at `start`, gone (whole scale vector 0) at `end`"""
    initial = tuple(obj.scale) if initial is None else (initial if hasattr(initial, "__len__") else (initial,) * 3)
    for f, s in ((start, initial), (end, (0.0, 0.0, 0.0))):
        obj.scale = s
        obj.keyframe_insert("scale", frame=f)


# ================================================================== many shots in one scene
SHOTS = []


def shot(name, start, lens, keys, roll=0.0, clip=(0.05, 600), dof=None):
    """one camera for one shot of a multi-shot film, bound to a timeline marker at `start` (Blender switches the
    active camera at each marker when it renders the range).
    keys: [(frame, camera (x,y,z), look-at target (x,y,z), lens mm or None)]; Bezier between keys = a rig's ease.
    roll = Dutch angle in degrees, constant through the move. Returns the camera; its rig empty carries the keys.
    Anything parented to this camera (a card, a frame guide) shows in EVERY shot unless you show_between() it."""
    sc = _sc()
    rig = empty(f"{name} rig", keys[0][1], size=0.2)
    tgt = empty(f"{name} target", keys[0][2], size=0.1)
    c = rig.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    cam = camera(name, lens, (0, 0, 0), clip=clip, dof=dof)
    cam.parent = rig
    cam.rotation_euler = Euler((0, 0, math.radians(-roll)))
    for f, loc, tg, ln in keys:
        key(rig, f, loc=tuple(loc))
        key(tgt, f, loc=tuple(tg))
        if ln:
            cam.data.lens = ln
            cam.data.keyframe_insert("lens", frame=f)
    mk = sc.timeline_markers.new(name, frame=int(start))
    mk.camera = cam
    SHOTS.append((name, int(start), cam))
    SHOTS.sort(key=lambda s: s[1])
    sc.camera = SHOTS[0][2]                # frame 0 starts on the first shot; markers switch the rest
    return cam


def shot_ranges(total=None):
    """[(name, start, end)] of the shots made with shot(); the last one runs to `total` (default: scene end + 1)"""
    end = total if total is not None else _sc().frame_end + 1
    out = []
    for i, (n, s, _c) in enumerate(SHOTS):
        out.append((n, s, SHOTS[i + 1][1] if i + 1 < len(SHOTS) else end))
    return out


# ================================================================== outdoor ground
_TERRAIN = {}


def terrain(name="ground", size=(40.0, 40.0), res=200, height=1.2, feature=8.0, seed=1, colour="#B8664A",
            texture=None, tex_scale=0.35, tex_strength=0.75, flat=(), loc=(0.0, 0.0, 0.0), rough=0.95, octaves=4):
    """a displaced ground plane: rolling noise `height` metres tall with features about `feature` metres across.
    Same `seed`, same ground. flat = [(x, y, radius)]: spots eased flat where people stand or props sit.
    texture = a Poly Haven texture folder (e.g. 'red_laterite_soil_stones'), mixed toward `colour` by
    1 - tex_strength so it stays clay-like; else plain clay `colour`.
    Put things on it with ground_z(x, y). Returns the object."""
    from mathutils import noise
    noise.seed_set(int(seed))
    ox, oy, oz = loc
    sx, sy = size
    nx = max(2, int(res))
    ny = max(2, int(res * sy / sx))

    def raw(x, y):
        return noise.fractal(Vector(((x + seed * 13.1) / feature, (y - seed * 7.7) / feature, seed * 0.37)),
                             1.0, 2.0, octaves) * height * 0.5

    def h(x, y):
        z = raw(x, y)
        for fx, fy, r in flat:
            d = math.hypot(x - fx, y - fy)
            if d < r * 1.8:
                t = min(max((d - r) / (r * 0.8), 0.0), 1.0)
                t = t * t * (3 - 2 * t)
                z = raw(fx, fy) * (1 - t) + z * t
        return z

    verts, faces = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x = -sx / 2 + sx * i / nx
            y = -sy / 2 + sy * j / ny
            verts.append((x, y, h(x + ox, y + oy)))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    o = bpy.data.objects.new(name, me)
    o.location = (ox, oy, oz)
    m = tex(texture, tex_scale, tint=colour, rough=rough, strength=tex_strength) if texture else mat(colour, rough)
    o.data.materials.append(m)
    put(o)
    _TERRAIN[name] = (lambda x, y: oz + h(x, y))
    _TERRAIN[None] = _TERRAIN[name]
    return o


def ground_z(x, y, name=None):
    """the height of terrain() `name` (default: the last one made) at world x, y; 0 when there's no terrain"""
    fn = _TERRAIN.get(name)
    return fn(x, y) if fn else 0.0


# ================================================================== output
def out_dir(default):
    d = os.path.abspath(ARGS.get("--out", default))      # absolute: Blender resolves relative render paths oddly
    os.makedirs(d, exist_ok=True)
    return d


def render_frames(frames, folder, prefix="F"):
    os.makedirs(folder, exist_ok=True)
    paths = []
    for f in frames:
        _sc().frame_set(f)
        p = os.path.join(folder, f"{prefix}_{f:04d}.png")
        SC.render.filepath = p
        bpy.ops.render.render(write_still=True)
        paths.append(p)
        print(f"[genga-previs] rendered {p}", flush=True)
    return paths


def render_film(folder, a, b, prefix="F"):
    """frames a..b-1, skipping any that already exist (so a crashed chunk can be resumed)"""
    todo = [f for f in range(a, b) if not os.path.isfile(os.path.join(folder, f"{prefix}_{f:04d}.png"))]
    return render_frames(todo, folder, prefix)


def missing_frames(folder, n, prefix="F"):
    return [f for f in range(n) if not os.path.isfile(os.path.join(folder, f"{prefix}_{f:04d}.png"))]


def encode(folder, out_mp4, fps=FPS, prefix="F", start=0, crf=16):
    """PNG frames -> a clean H.264 clip (no sound, no slate): this is the video reference"""
    ff = cfg().get("ffmpeg") or shutil.which("ffmpeg")
    if not ff:
        print("[genga-previs] ffmpeg not found: frames are in", folder)
        return None
    subprocess.run([ff, "-v", "error", "-y", "-framerate", str(fps), "-start_number", str(start),
                    "-i", os.path.join(folder, f"{prefix}_%04d.png"), "-c:v", "libx264", "-crf", str(crf),
                    "-preset", "slow", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", out_mp4], check=True)
    return out_mp4


def save_blend(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return path


def main_render(out, n, stills=None, prefix="F", clip_name="clay.mp4"):
    """the standard flags: --stills, --frames a,b,c, --film [--range a:b], --save, --report"""
    if ARGS.has("--save"):
        save_blend(os.path.join(out, "scene.blend"))
    if ARGS.has("--report") and SC.camera:
        camera_report(SC.camera, range(0, n), os.path.join(out, "camera.json"))
    if ARGS.has("--stills"):
        render_frames(stills or [0, n // 2, n - 1], os.path.join(out, "stills"), prefix)
    if ARGS.frames():
        render_frames(ARGS.frames(), os.path.join(out, "stills"), prefix)
    if ARGS.has("--film"):
        a, b = ARGS.range(n)
        film = os.path.join(out, "film")
        render_film(film, a, b, prefix)
        if not ARGS.has("--range") or (a, b) == (0, n):
            miss = missing_frames(film, n, prefix)
            if miss:
                print(f"[genga-previs] {len(miss)} frames missing, first {miss[:5]}: render them, then encode")
            else:
                print("[genga-previs] clip:", encode(film, os.path.join(out, clip_name), SC.render.fps, prefix))
