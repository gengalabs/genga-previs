# Camera: real lenses, real rigs, one take

Part of this page is adapted from Sirio Berati's cinematic-previs rulebook
(github.com/sirioberati/ai-filmmaking-camera-control-seedance-2-5, MIT). See NOTICE.md. Numbers marked *(heuristic)*
are working defaults, not laws.

## A previs camera feels real when it obeys four things
A real lens at a real distance, a rig with mass and a speed limit, one move with a reason, and a move that starts and
ends on a composed frame.

## Shot size is where the frame cuts the body
Never cut at a joint (ankles, knees, wrists, chin). Eyes ride the upper third.

| Size | Bottom edge | Lens, full-frame equiv. *(heuristic)* |
|---|---|---|
| Wide / long | full body plus space | 24–35 mm |
| Full | just below the feet | 28–40 mm |
| Cowboy | mid-thigh | 35–45 mm |
| Medium | at or just below the waist | 40–55 mm |
| Medium close-up | mid-chest | 50–75 mm |
| Close-up | top of the shoulders | 65–100 mm |
| Extreme close-up | crops forehead and chin | 100 mm + |

Angles read as status: eye level is neutral, a high camera diminishes, a low camera empowers.

## Lens choice is really a distance choice
Perspective comes from camera-to-subject distance; focal length only decides how far away you stand for a given size.
Faces shot from closer than about a metre swell. For dialogue singles, stand back and go longer.
`gk.camera(lens=…)` takes the focal length on a 36 mm full-frame long side, so lens numbers mean what they say.

## One named move per shot
Push in (tension, access), pull out (isolation, reveal), truck (follow, survey), pan (look), tilt (reveal height),
crane (scale), orbit (show a moment from all sides), locked off (let the action play). Pick one, by meaning.
A dolly changes perspective and parallax; a zoom only scales the frame. If the background should shift, it's a dolly.

**Speed limit:** pan no faster than one full frame width every 7 seconds (RED's rule at 24 fps) unless it's a whip.
`gk.camera_report()` writes the camera's speed per frame to camera.json so you can check.

## Rigs have mass
| Rig | Ease in / out *(heuristic)* | Notes |
|---|---|---|
| Tripod / fluid head | never a snap start | settles in 0.15–0.3 s |
| Dolly / slider | 0.5–1.5 s | slight overshoot, settles ~0.5 s |
| Crane / jib | 1–2 s | floats at the top, head lags the arm |
| Steadicam | soft | slow sway at starts and stops, light footfall bob |
| Handheld | operator reframes a few frames late | small, layered shake |

`gk.truck(cam, frames, x0, x1, ease_in=24)` gives a dolly-style truck: a 1 s ease-in, then one constant speed.

## Cutting
- Keep every camera on one side of the action line (180° rule).
- Cut between angles at least 30° apart.
- On a match cut on action, lose about 4 frames (≈180 ms at 24 fps) of the action across the cut.
- Pacing *(heuristic, 24 fps)*: dialogue singles 2–4 s, action 2–3 s with peaks under 1.5 s, establishing wides 3–6 s.
  A close-up needs at least 12–18 frames to read, a wide 36–48.

## The one take (several rooms, one camera)
When the reference is one continuous move through several spaces:
1. Build room *n* at x = pitch × (n−1) (default 5 m), each with its own animation on its own local timeline.
2. `gk.build_oner(builders, slot=120, pitch=5.0)` re-times every room onto equal slots (120 frames = 5 s at 24 fps):
   keys and NLA strips are remapped, strips are parked out of the way first so they never collide.
3. The camera follows `gk.oner_x(f)`: a quadratic ease over the first second, then one constant speed
   (pitch / slot per frame), so it never stops, never pauses, never speeds up.
4. Thin walls between rooms sit close to the lens, so they whip past and read as natural wipes. Close off both ends.
5. Match the measured speed of the reference (tools/measure_reference.py) and say it out loud if you depart from it.

## Many shots in one scene
For a cut film (several shots of the same set and action), build ONE scene and give each shot its own camera:

    a = gk.shot("01 WIDE", 0, 24, [(0, (0, -8, 1.6), (0, 1, 1.2), None), (71, (0.6, -7, 1.6), (0, 1, 1.2), None)])
    b = gk.shot("02 HERO CU", 72, 85, [(72, (-1, -1.5, 1.55), (-1.2, 0.3, 1.6), None)], roll=8)
    for name, start, end in gk.shot_ranges(total=N):
        print(name, start, end)

- `shot(name, start, lens, keys, roll=0)` makes a camera on a rig that tracks a target, keys both
  (`[(frame, camera xyz, target xyz, lens or None)]`, Bezier between keys = a rig's ease) and binds it to a timeline
  marker at `start`. Blender switches the active camera at each marker when it renders the range.
- The action plays continuously under all the shots, so continuity is free: cut on the action at the same frame.
- **Anything parented to one camera** (a frame-guide card, a lens flare plane) shows up in the other shots' views too:
  give it `gk.show_between(card, start, end)` with its shot's range.
- Props that only exist from a pickup on: `gk.hide_until(prop, frame)`, else they sit in the earlier shots.
- `roll` is a Dutch angle in degrees, constant through the move; `gk.camera(..., roll=)` does the same for a
  plain camera. Check its direction in a still and flip the sign if it tips the wrong way.

## Clean clip vs review copy
The clip that goes to the video model is clean: no slate, no text, no frame lines. Slates and camera readouts go only on
review copies, in letterbox bars above and below the picture, never over it (`genga_stage.review_copy()`).
