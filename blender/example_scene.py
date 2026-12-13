"""Genga Previs demo: two Genga dummies at a Poly Haven dining table, 4 s.

BLUE sits at the far side facing us and talks the whole time, eyes on LILAC.
LILAC sits at the left end in profile, listens, then reaches for the bread (IK on his right hand),
takes a bun, brings it back to his plate and looks back at BLUE. The camera trucks left on a slider:
a 1 s ease-in, then one constant speed.

    blender -b --factory-startup -noaudio --python blender/example_scene.py -- --stills
    blender -b --factory-startup -noaudio --python blender/example_scene.py -- --frames 0,40,52,70,95
    blender -b --factory-startup -noaudio --python blender/example_scene.py -- --film       (frames + clay.mp4)
    options: --out DIR  --aspect 16:9  --preset music_video  --save  --report  --review

Everything is measured, not guessed: the table top and the seat come from the models' vertices, the hand
targets sit on the bread, and LILAC's right hand is worked out from his yaw (see gk.right_of).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import genga_dummy as gd  # noqa: E402
import genga_kit as gk  # noqa: E402
import genga_stage as gs  # noqa: E402

A = gk.ARGS
N = 96                                    # 4 s at 24 fps
ASPECT = A.get("--aspect", "9:16")
OUT = gk.out_dir(A.get("--out", os.path.join(gk.SKILL, "_test", "example")))


def T(s):
    return round(s * gk.FPS)


gs.scene(ASPECT, frames=N, name="EXAMPLE dinner")
gs.stage(A.get("--preset", "studio"), width=16, depth=9, height=6, front=-5.0)

# ---------------------------------------------------------------- the table (measured)
TABLE_Y = 0.35
TOP = 0.76                                # we want a 76 cm top; the model's own top is measured below
raw_top = gk.top_z("dining_table", only=[0]) - 0.002
tz = TOP / raw_top
PROPS = A.get("--props", "clay")          # clay = matte Genga greys (the default look); real = Poly Haven textures
CLAY = {"table": "#D8D1C4", "chair": "#B7AFA2"} if PROPS == "clay" else {"table": None, "chair": None}
gk.asset("dining_table", (0, TABLE_Y, 0), 0, scale=(1.0, 1.0, tz), only=[0], label="table", clay=CLAY["table"])
lo, hi = gk.bounds("dining_table", only=[0])
T_LEFT, T_FAR, T_NEAR = lo.x, TABLE_Y + hi.y, TABLE_Y + lo.y
top = TOP + 0.002

# ---------------------------------------------------------------- who sits where
BLUE_AT, BLUE_YAW = (-0.30, T_FAR - 0.07), 0          # far side, facing the camera
LILAC_AT, LILAC_YAW = (T_LEFT + 0.10, 0.40), 90       # left end, facing +X (profile to camera)
gk.chair_for("dining_chair_02", BLUE_AT, BLUE_YAW, label="BLUE's chair", clay=CLAY["chair"])
gk.chair_for("dining_chair_02", LILAC_AT, LILAC_YAW, label="LILAC's chair", clay=CLAY["chair"])

# ---------------------------------------------------------------- the table dressing
plate_blue = (BLUE_AT[0], BLUE_AT[1] - 0.30)
plate_lilac = (LILAC_AT[0] + 0.22, LILAC_AT[1] + 0.30)
gk.asset("carved_wooden_plate", (*plate_blue, top), 20, label="BLUE plate")
gk.asset("carved_wooden_plate", (*plate_lilac, top), 70, label="LILAC plate")
BASKET = (LILAC_AT[0] + 0.27, 0.07)
basket = gk.asset("wicker_basket_01", (*BASKET, top), 15, label="bread basket")
buns_top = top + 0.045
gk.asset("hamburger_buns", (BASKET[0] + 0.05, BASKET[1] + 0.03, buns_top), 15, only=[1, 2], label="buns")
gk.asset("croissant", (BASKET[0] - 0.08, BASKET[1] - 0.04, buns_top + 0.01), 105, label="croissant")
gk.asset("jug_01", (0.30, 0.70, top), 200, label="jug")
bowl = gk.asset("wooden_bowl_01", (0.40, 0.22, top), 0, label="fruit bowl")
for i, (dx, dy) in enumerate(((-0.05, 0.0), (0.05, 0.03), (0.0, -0.06))):
    gk.asset("food_apple_01", (0.40 + dx, 0.22 + dy, top + 0.025), i * 70, label=f"apple {i}")

# the bun LILAC takes: its own object so it can travel
bun_home = (BASKET[0] + 0.02, BASKET[1] - 0.04, buns_top)
bun = gk.asset("hamburger_buns", bun_home, 40, only=[0], label="the bun")

# ---------------------------------------------------------------- the camera: a slider truck left
# framed so LILAC (his back and his chair) stays inside the left edge for the whole move
cam_y, cam_z = (-2.85, 1.80) if ASPECT == "9:16" else (-3.2, 1.60)
LENS = 35
CAM_X0, CAM_X1 = -0.62, -0.84
cam = gk.camera(f"CAM {LENS}mm slider", LENS, (CAM_X0, cam_y, cam_z), tilt=18)
gk.truck(cam, N, CAM_X0, CAM_X1, ease_in=24)        # trucks LEFT, so LILAC drifts toward centre

# ---------------------------------------------------------------- the dummies
blue = gd.Dummy("BLUE", (*BLUE_AT, 0), BLUE_YAW, cast=0)
lilac = gd.Dummy("LILAC", (*LILAC_AT, 0), LILAC_YAW, cast=1)

lilac_head = gk.point("LILAC's head", (LILAC_AT[0] - 0.05, LILAC_AT[1], 1.25))
blue_head = gk.point("BLUE's head", (BLUE_AT[0], BLUE_AT[1] + 0.05, 1.25))

# BLUE talks the whole time, turned to LILAC, hands resting on the table edge
blue.clip("Sitting_Idle_Loop", 0, N + 1, hold=True)
blue.clip("Sitting_Talking_Loop", 0, N + 1, hold=True, influence=[(0, 0.85)])
blue.look(lilac_head, [(0, 0.85)])

# LILAC listens, reaches for the bread, takes a bun to his plate, looks back up at BLUE
REACH, GRAB, LIFT, PLACE, BACK = T(1.25), T(1.85), T(2.25), T(2.85), T(3.35)
lilac.clip("Sitting_Idle_Loop", 0, N + 1, hold=True)
fwd, right = gk.facing(LILAC_YAW), gk.right_of(LILAC_YAW)
rest_r = (LILAC_AT[0] + 0.22 * fwd.x + 0.16 * right.x, LILAC_AT[1] + 0.22 * fwd.y + 0.16 * right.y, top + 0.03)
on_bun = (bun_home[0] - 0.05, bun_home[1], bun_home[2] + 0.06)
up = (on_bun[0] - 0.06, on_bun[1] + 0.12, on_bun[2] + 0.16)
on_plate = (plate_lilac[0] - 0.02, plate_lilac[1] - 0.04, top + 0.10)
lilac.ik("r", [(0, rest_r, 0.0), (REACH, rest_r, 0.0), (GRAB - 6, (on_bun[0] - 0.04, on_bun[1] - 0.02, on_bun[2] + 0.08), 0.85),
               (GRAB, on_bun, 1.0), (LIFT, up, 1.0), (PLACE, on_plate, 1.0), (PLACE + 6, on_plate, 1.0),
               (BACK, rest_r, 0.0)])
# he leans in to reach, then sits back
x0, y0 = LILAC_AT
lilac.move([(0, (x0, y0, 0), LILAC_YAW), (REACH, (x0, y0, 0), LILAC_YAW),
            (GRAB, (x0 + 0.10, y0 - 0.05, 0), LILAC_YAW - 14), (LIFT, (x0 + 0.06, y0 - 0.03, 0), LILAC_YAW - 6),
            (BACK, (x0, y0, 0), LILAC_YAW)])
bread_pt = gk.point("the bread", (bun_home[0], bun_home[1], top))
lilac.look(blue_head, [(0, 0.9), (REACH - 4, 0.9), (REACH + 6, 0.0), (PLACE + 4, 0.0), (BACK, 0.9)], name="look BLUE")
lilac.look(bread_pt, [(0, 0.0), (REACH - 4, 0.0), (REACH + 6, 0.9), (PLACE + 4, 0.9), (BACK, 0.0)], name="look bread")
# the bun rides in his hand from GRAB to PLACE (grip measured at GRAB), then settles on his plate
lilac.carry(bun, GRAB, PLACE, "hand_r", settle=(on_plate[0], on_plate[1], top + 0.03))

# ---------------------------------------------------------------- render
print(gd.clay_key([blue, lilac], {"BLUE": "the woman", "LILAC": "the man"}))
gk.main_render(OUT, N, stills=[0, T(1.0), GRAB, T(2.5), N - 1], clip_name="example_clay.mp4")
if A.has("--review") and os.path.isfile(os.path.join(OUT, "example_clay.mp4")):
    gs.review_copy(os.path.join(OUT, "example_clay.mp4"), os.path.join(OUT, "example_review.mp4"),
                   title="EXAMPLE · dinner · 4 s", lens=LENS, note="slider truck left · 0.22 m · tilt 18°")
