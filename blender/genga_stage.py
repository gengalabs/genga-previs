"""The Genga clay stage: a matte cream (or grey) cyclorama, Genga key / fill / rim light, a lighting mood
from blender/presets/, 9:16 (720x1280) or 16:9 (1280x720) at 24 fps, EEVEE.

Use it from a scene script:
    import genga_stage as gs
    gs.scene("9:16", frames=96)                  # empty scene, render settings
    gs.stage(preset="studio", width=8, depth=7)  # the cyc + lights + world
    ...
    gs.review_copy("clay.mp4", "clay_review.mp4", title="SHOT 01", lens=35)   # slate in letterbox bars

Run it alone to build the reusable stage file (setup/install.py does this):
    blender -b --factory-startup -noaudio --python genga_stage.py -- --save genga-stage.blend --check-still check.png
        [--preset studio] [--aspect 9:16]

The clean clip you hand to a video model never carries a slate. Slates and readouts go on review copies only,
in letterbox bars, never over the picture.
"""
import json
import math
import os
import shutil
import subprocess
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genga_kit as gk  # noqa: E402

PRESETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets")

# Genga brand (exact values; see the README). Cream and ink are the stage's own two colours.
CREAM = "#FBF8EE"
INK = "#1A1B22"
STAGE_CREAM = "#E8E3D8"      # the cyc: cream, a touch darker so white figures still separate
STAGE_GREY = "#B9B8B4"


def scene(aspect="9:16", frames=96, fps=24, name="GENGA PREVIS"):
    return gk.setup_scene(aspect=aspect, fps=fps, frames=frames, name=name)


def presets():
    return sorted(f[:-5] for f in os.listdir(PRESETS) if f.endswith(".json"))


def load_preset(name):
    p = os.path.join(PRESETS, f"{name}.json")
    if not os.path.isfile(p):
        raise SystemExit(f"No lighting preset '{name}'. Have: {', '.join(presets())}")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cyc(width=8.0, depth=7.0, height=4.0, radius=1.2, colour=STAGE_CREAM, front=-4.0, rough=0.88, name="stage cyc"):
    """floor that curves up into a back wall with no seam. Front edge at y=front, back wall at y=front+depth."""
    back = front + depth
    prof = [(front, 0.0)]
    flat_end = back - radius
    prof.append((flat_end, 0.0))
    for i in range(1, 13):
        a = math.radians(90 * i / 12)
        prof.append((flat_end + radius * math.sin(a), radius - radius * math.cos(a)))
    prof.append((back, height))
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    left = [bm.verts.new((-width / 2, y, z)) for y, z in prof]
    right = [bm.verts.new((width / 2, y, z)) for y, z in prof]
    for i in range(len(prof) - 1):
        bm.faces.new((left[i], left[i + 1], right[i + 1], right[i]))
    bm.normal_update()
    for f in bm.faces:            # normals up / toward the camera
        if f.normal.z < -0.01 or f.normal.y > 0.01:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.data.materials.append(gk.mat(colour, rough, name="stage clay"))
    gk.put(o)
    return o


def apply_preset(name="studio", centre=(0, 0, 0), scale=1.0):
    """lights, world and haze from presets/<name>.json, placed around `centre` (positions scale with `scale`)"""
    p = load_preset(name)
    cx, cy, cz = centre
    w = p.get("world", {})
    extra = {k: w[k] for k in ("show_background", "tint") if k in w}
    if w.get("sky"):
        extra["sky"] = tuple(w["sky"])
    gk.world(w.get("color", "#2A2A2E"), w.get("strength", 0.3), hdri=w.get("hdri", False),
             hdri_strength=w.get("hdri_strength", 0.35), rotz=w.get("hdri_rotz", 0), **extra)
    made = []
    for L in p.get("lights", []):
        pos = [cx + L["pos"][0] * scale, cy + L["pos"][1] * scale, cz + L["pos"][2] * scale]
        tgt = L.get("target")
        tgt = (cx + tgt[0] * scale, cy + tgt[1] * scale, cz + tgt[2] * scale) if tgt else None
        o = gk.light(L.get("name", "light"), L.get("kind", "AREA"), pos, L["energy"] * scale * scale,
                     L.get("color", "#FFFFFF"), rot=tuple(L.get("rot", (0, 0, 0))), size=L.get("size", 0.5),
                     spot=L.get("spot"), blend=L.get("blend", 0.15), target=tgt, shadow=L.get("shadow", True))
        if L.get("bulb"):          # a visible practical: an emissive bulb at the light
            gk.sphere(f"{o.name} bulb", pos, L.get("bulb_r", 0.05), gk.emit(L.get("color", "#FFFFFF"), L["bulb"], "bulb"))
        made.append(o)
    if p.get("haze"):
        hz = p["haze"]
        size = hz.get("size", [10, 10, 5])
        gk.box("haze", (cx, cy + hz.get("y", 0), cz + size[2] / 2), size,
               gk.volume(hz["density"], hz.get("color", "#FFFFFF"), anisotropy=hz.get("anisotropy", 0.4)))
    return p, made


def stage(preset="studio", width=8.0, depth=7.0, height=4.5, front=-4.0, colour=None, centre=(0, 0, 0), grey=False):
    """the full Genga clay stage: cyc + preset lights + world"""
    p = load_preset(preset)
    col = colour or p.get("stage_color") or (STAGE_GREY if grey else STAGE_CREAM)
    c = cyc(width, depth, height, colour=col, front=front + centre[1])
    c.location.x = centre[0]
    apply_preset(preset, centre)
    return c


# ---------------------------------------------------------------- review copies (slate in the bars)
def _font():
    for f in ("C:/Windows/Fonts/Inter-Regular.ttf", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
              "/Library/Fonts/Inter-Regular.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "/System/Library/Fonts/SFNS.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              os.path.expanduser("~/Library/Fonts/Inter-Regular.ttf")):
        if os.path.isfile(f):
            return f
    return None


def _esc(s):
    return s.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def review_copy(src, dst, title="SHOT", lens=None, note="", bar=72, fps=24):
    """letterbox bars above and below the picture (never over it): title + timecode on top,
    lens + note + frame number below. Genga ink bars, cream type."""
    ff = shutil.which("ffmpeg") or gk.cfg().get("ffmpeg")
    if not ff:
        print("[genga-previs] ffmpeg not found; no review copy")
        return None
    font = _font()
    fontarg = f"fontfile='{_esc(font)}':" if font else ""
    ink = INK.lstrip("#")
    txt = f"{fontarg}fontcolor=0x{CREAM.lstrip('#')}:fontsize={int(bar * 0.36)}"
    dim = f"{fontarg}fontcolor=0xA5A1B0:fontsize={int(bar * 0.30)}"
    low = " · ".join(x for x in (f"{lens:g}mm" if lens else "", note) if x)
    vf = (f"pad=iw:ih+{2 * bar}:0:{bar}:color=0x{ink},"
          f"drawtext={txt}:text='GENGA PREVIS  {_esc(title)}':x={bar // 3}:y=({bar}-th)/2,"
          f"drawtext={dim}:text='%{{pts\\:hms}}':x=w-tw-{bar // 3}:y=({bar}-th)/2,"
          f"drawtext={dim}:text='{_esc(low)}':x={bar // 3}:y=h-{bar}+({bar}-th)/2,"
          f"drawtext={dim}:text='F %{{frame_num}}':x=w-tw-{bar // 3}:y=h-{bar}+({bar}-th)/2")
    subprocess.run([ff, "-v", "error", "-y", "-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-an", dst], check=True)
    return dst


# ---------------------------------------------------------------- standalone: build + check the stage
if __name__ == "__main__":
    A = gk.ARGS
    aspect = A.get("--aspect", "9:16")
    scene(aspect, frames=1, name="GENGA STAGE")
    stage(A.get("--preset", "studio"))
    # a calibration chart: cream sphere, ink cube, blue cylinder, so a test still shows light and colour
    gk.sphere("chart sphere", (-0.55, 0.3, 0.35), 0.35, gk.mat(CREAM, 0.4))
    gk.box("chart cube", (0.55, 0.5, 0.3), (0.6, 0.6, 0.6), gk.mat(INK, 0.5), rot=(0, 0, 30), bevel=0.03)
    gk.cyl("chart cylinder", (0.0, 1.2, 0.45), 0.22, 0.22, 0.9, gk.mat("#5555FF", 0.45))
    gk.camera("CAM 35mm", 35, (0, -4.6, 1.3), tilt=6)
    if A.has("--save"):
        gk.save_blend(os.path.abspath(A.get("--save")))
    if A.has("--check-still"):
        out = os.path.abspath(A.get("--check-still"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        gk.SC.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print("[genga-previs] stage check still:", out)
