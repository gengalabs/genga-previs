"""Genga Previs outdoor example: a hero, a giant and something rising out of the ground, at golden hour. 3 s.

BLUE (1.8 m) stands on a rocky red-dirt slope and looks up at CORAL, a 3.8 m giant. Between them a MINT puddle
spreads and a blob mass rises out of it. Low camera, 28 mm, looking slightly up so the giant towers.
Needs the outdoor kit:  python3 setup/install.py --subset outdoor   (Windows: py -3)

    blender -b --factory-startup -noaudio --python blender/example_outdoor.py -- --stills
    options: --out DIR  --aspect 9:16  --preset outdoor_sun  --frames 20,48,71  --film  --save

Shows: terrain() + ground_z(), a sky-only HDRI that lights without showing (world show_background=False, via the
golden_hour preset), Dummy(height=), look() at a high target, genga_blobs puddle() + rise_from_ground() + grow().
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genga_blobs as gb  # noqa: E402
import genga_dummy as gd  # noqa: E402
import genga_kit as gk  # noqa: E402
import genga_stage as gs  # noqa: E402

A = gk.ARGS
N = 72                                    # 3 s at 24 fps
ASPECT = A.get("--aspect", "16:9")
OUT = gk.out_dir(A.get("--out", os.path.join(gk.SKILL, "_test", "example_outdoor")))


def T(s):
    return round(s * gk.FPS)


def yaw_to(frm, to):
    """the yaw that makes someone at `frm` face `to` (yaw 0 faces -Y, 90 faces +X)"""
    return math.degrees(math.atan2(to[0] - frm[0], -(to[1] - frm[1])))


gs.scene(ASPECT, frames=N, name="EXAMPLE outdoor")
gs.apply_preset(A.get("--preset", "golden_hour"))

# ---------------------------------------------------------------- who stands where (the ground is eased flat there)
HERO, GIANT, POOL = (-1.4, 0.0), (2.0, 1.0), (0.35, 0.75)
ground = gk.terrain("red dirt", size=(70, 70), res=220, height=1.4, feature=9.0, seed=7, colour="#C0704F",
                    texture="red_laterite_soil_stones", tex_scale=0.45, tex_strength=0.55,
                    flat=[(*HERO, 0.8), (*GIANT, 1.4), (*POOL, 1.2)])
hz, gz, pz = (gk.ground_z(*p) for p in (HERO, GIANT, POOL))

# rocks and dead trees, clay-toned so the cast reads first
ROCK, WOOD = "#9E5543", "#8A7666"
for name, x, y, rz, s in (("boulder_01", -4.2, 5.5, 30, 2.2), ("namaqualand_boulder_02", 5.4, 6.5, 200, 1.6),
                          ("namaqualand_boulder_04", -2.8, 9.5, 80, 2.4), ("rock_07", 3.9, 1.4, 10, 4.5),
                          ("namaqualand_stones_01", -0.4, 0.2, 0, 1.6), ("rock_07", -3.4, 1.2, 140, 3.0)):
    gk.asset(name, (x, y, gk.ground_z(x, y) - 0.05), rz, scale=s, label=f"{name} {x:.0f}", clay=ROCK)
gk.asset("dead_tree_trunk", (-5.0, 7.0, gk.ground_z(-5.0, 7.0) - 0.1), 35, scale=1.4, clay=WOOD)
gk.asset("dead_tree_trunk_02", (7.5, 14.0, gk.ground_z(7.5, 14.0) - 0.1), 160, scale=1.2, clay=WOOD)

# ---------------------------------------------------------------- the cast
hero = gd.Dummy("BLUE", (*HERO, hz), yaw_to(HERO, GIANT), cast=0, height=1.8)
giant = gd.Dummy("CORAL", (*GIANT, gz), yaw_to(GIANT, HERO), cast=3, height=3.8)
hero.clip("Idle_Loop", 0, N + 1, hold=True)
giant.clip("Idle_FoldArms_Loop", 0, N + 1, hold=True)          # arms folded: he isn't worried
giant_head = gk.point("CORAL's head", (GIANT[0], GIANT[1], gz + 3.55))
hero_head = gk.point("BLUE's head", (HERO[0], HERO[1], hz + 1.7))
hero.look(giant_head, [(0, 1.0)])
giant.look(hero_head, [(0, 0.7)])

# the puddle spreads, then the blob rises out of it in three stages
pool = gb.puddle("mint puddle", (*POOL, pz + 0.004), 0.75, "#2FCB94", seed=4)
gb.grow(pool, 0, T(0.6))
blob = gb.rise_from_ground("mint riser", (*POOL, pz), T(0.4), N - 6, height=1.5, colour="#2FCB94", seed=4,
                           width=0.5, lean=0.15)

# ---------------------------------------------------------------- the camera: low and slightly up, a slow push

LENS = 22
cam = gk.camera(f"CAM {LENS}mm", LENS, (-0.1, -4.7, hz + 0.7), tilt=-12, pan=-6)
gk.key(cam, 0, loc=(-0.1, -4.7, hz + 0.7))
gk.key(cam, N - 1, loc=(-0.1, -4.3, hz + 0.7))

print(gd.clay_key([hero, giant], {"BLUE": "the hero", "CORAL": "the giant"}) + " MINT = the thing rising from the puddle.")
gk.main_render(OUT, N, stills=[T(2.0)], clip_name="example_outdoor.mp4")
