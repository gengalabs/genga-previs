# The Genga Previs method, start to finish

Previs is the whole film acted out by clay stand-ins, on a real lens, timed to the second, before a single credit
goes into a video model. The clay clip then becomes the camera and blocking reference the model follows.

## 0. Say what you're doing
Long work happens in the open. Before each step, one line: what you're about to do and why. After it, one line:
what came out and where it is. Report times in seconds or timecodes.

## 1. Measure the inspiration video first
If there is a reference (a film clip, a music video, a scene the user loves), it is the spec for everything not said in
words: how the camera moves, how fast, when it holds, where the cuts fall.

    python3 tools/measure_reference.py reference.mp4

Read the contact sheet and the numbers together. Write down, per shot: length, move (or hold), speed in px/frame and
% of frame width per second, direction, where walls or cuts pass. These numbers go into the script, the clay camera and
the prompt. Any deliberate departure from the reference gets said out loud to the user.

## 2. Script and beats, locked to time
Write `SCRIPT.md`: every beat on a timeline in seconds (locked to the song or the dialogue if there is one). For each
beat: who is where, what they do (gesture, who speaks, the action), which props are involved, what the camera does.
If a character "journals", the journal and pencil exist. Every action needs its props.

## 3. Asset bible first, never trimmed
Before any video: a character sheet per character, a master plus angle sheets for every location, and technical
sheets for hero props. Keep it whole even when credits are tight: the bible is what keeps faces, places and props the
same across every shot. Generate it on Genga (or wherever the user works) and note every file.

## 4. The whole film as a timed clay previs
Build it in Blender with `blender/genga_kit.py`:
- `genga_stage.stage()` for the clay cyc and a lighting preset; Poly Haven props via `gk.asset()` for real furniture.
- One `genga_dummy.Dummy` per character, cast colours in order (BLUE, LILAC, MINT, CORAL, SUN).
- Act every beat: `clip()` for library actions (sit, talk, walk, pick up), `ik()` for hands on targets, `carry()`
  for props in hands, `look()` for heads, `move()` for walks and leans.
- Measure contact heights from vertices (`gk.top_z`), never guess. Seat chairs with `gk.chair_for()`.
- The camera on a real lens at a real distance, with a real rig's ease (see camera.md).
- Several rooms in one continuous take: build each on its own timeline, then `gk.build_oner()`.

## 5. Stills first
Render stills at every beat and every wall pass (`--frames a,b,c`), lay them out with
`tools/contact_sheet.py`, then open each one full size. Check, in this order:
1. Framing: where the frame cuts the body, headroom, looking room, nothing important cut by the edge.
2. Contact: feet on the floor, bodies on seats, props on surfaces, nothing inside anything.
3. Hands: on their targets, the right hand (remember: at yaw 0 a dummy's right hand is at world -X).
4. Facing: heads and eye-dots point where the beat says.
5. Props: every prop the beat needs is there and visible.
Fix the scene, re-render those stills, look again. Only then render the film.

## 6. The film
`--film` renders every frame, resumes after a crash, and encodes a clean H.264 clip (no slate, no audio).
Then check it:

    ffprobe -v error -show_entries stream=nb_frames,r_frame_rate,width,height -of csv clip.mp4

Frame count and duration must match the script; pull frames at every wall and beat and look at them.
Render at most two chunks in parallel on one GPU; more can crash the driver. After a crash, re-render the gaps.
`genga_stage.review_copy()` makes a slated copy (title, timecode, lens, frame number in letterbox bars) for review;
the clean clip is the one that goes to the model.

## 7. The prompt
Picture only, the measured camera in words, the clay key, the beats with times. See prompting.md.

## 8. One test generation, then the batch
Run one shot first. Look at it frame by frame against the clay. Only when the test holds the camera, the blocking and
the faces do you run the rest. Every run that costs credits waits for the user's yes on the exact price.

## 9. Never crop a generation
No cropping, zooming or punching in on generated video to fix framing. Re-generate with the framing written into
the prompt instead.

## 10. Edits are part of the process
Fix what you can in the edit and keep going; don't stop to ask whether to ship as is.
