# Mistakes this method exists to prevent (run these as checks)

1. **Camera built without measuring the reference.**
   Check: `tools/measure_reference.py` ran on the inspiration video and its numbers are in the script and the prompt.
2. **A prop placed by guess sits inside furniture.**
   Check: every contact height comes from vertices (`gk.top_z`, `gk.obj_top_z`), and the stills show nothing
   intersecting at full size.
3. **Mirrored hand targets cross the arms.**
   Check: at yaw 0 a dummy faces -Y and its right hand is at world -X. Use `gk.right_of(yaw)`; look at the hands.
4. **An action without its props** (writing with no pencil, eating with no plate).
   Check: list every beat's props in the script; each one exists in the scene and is visible in the still.
5. **Too few references for the video model.**
   Check: every sheet and the clay clip are wired in as separate nodes; nothing is tiled into a board.
6. **Timing taken straight from speech-to-text on music.**
   Check: captions and beat times come from the real lyrics/script and were checked by ear or by a loudness trace.
7. **Too many parallel GPU renders.**
   Check: at most two render chunks at once; after any crash, `gk.missing_frames()` is empty before encoding.
8. **Long work in silence.**
   Check: the user got a one-line status at every step.
9. **A hand that doesn't reach.**
   Check: `carry()` prints `CHECK … cm from …` when the hand is far from the prop at the grab; fix it before rendering.
10. **Fixing framing by cropping a generation.**
    Check: nothing generated is cropped or zoomed; bad framing means a new generation with the framing in the prompt.
11. **A head folded into the chest** (a look() at someone behind him).
    Check: no `CHECK … deg off his facing` lines from `look()`; for a look over the shoulder, turn the body with
    `move()` (yaw) and let the head do the last 60-90 degrees.
12. **A prop sitting in shots before it's picked up, or a 'gone' thing showing as a flat disc.**
    Check: `gk.hide_until()` / `show_between()` on props and per-shot cards; scale-to-nothing only with
    `gk.grow()` / `gk.shrink()` (whole-scale keys), never by keying one axis to 0.
13. **An outdoor HDRI's trees and buildings behind the clay.**
    Check: exteriors use a sky-only HDRI and `world(..., show_background=False)` (the `golden_hour` / `outdoor_sun`
    presets do), so the camera sees a clean sky.
14. **A giant or a child walking at a man's pace.**
    Check: a dummy made with `height=` moves on a path sized to his stride (about proportional to his height).
15. **The wrong hit.**
    Check: `Hit_Chest` is a flinch on his feet; `Hit_Knockback` knocks him flat (references/actions.md).
