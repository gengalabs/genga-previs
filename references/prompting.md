# Prompting the video model from a clay previs

The clay clip is the camera and the blocking. The sheets are the faces, the places and the props. The prompt ties them
together in words. Write it for the video model's reference-to-video mode (clip + images in, video out).

## Rules
1. **Picture only.** No audio, no music, no dialogue text, no on-screen titles, logos or captions, no channel or
   brand names. Titles and captions are added in the edit. Turn the model's sound off if it has the switch.
2. **One named camera move per shot**, with its measured speed in plain words, ending on a named frame.
3. **Say what the clay is.** The model must know the coloured figures are stand-ins: give the clay key.
4. **Beats with times.** The model follows a timeline better than a story.
5. **Describe the look positively.** Name the lens, the light and the texture instead of saying "cinematic".
6. **Avoid list = nouns**, not instructions ("text, logos, extra people, mannequins").
7. **Never ask the model to crop or zoom to fix framing.** Write the framing; re-generate if it's wrong.

## Template

    CLAY KEY: the reference video is a clay previs. BLUE = <character 1>. LILAC = <character 2>.
    Replace every clay figure with the real character from their sheet; replace the clay set with <location>
    from its sheets. Keep the camera, the timing and the blocking of the reference video exactly.

    WHO IS WHO: <character 1> = image 1 (sheet), image 2 (headshot). <character 2> = image 3 …
    <location> = images 5–8. <prop> = image 9.

    CAMERA: <lens> mm, <height>, <one move>: <direction> at one slow, constant speed, about <x>% of the frame width
    per second, after a one-second ease-in. Never stops, never pauses, never slows down, never speeds up.
    Ends on <named frame>.

    FILM (picture only):
    0.0–1.2 s  <beat>
    1.2–2.4 s  <beat>
    …

    LOOK: <film stock / lens character / light: e.g. warm practicals in light haze, soft window key from camera left,
    35 mm, shallow depth, fine grain>.

    AVOID: text, subtitles, logos, watermarks, clay, mannequins, coloured skin, extra people, cuts, camera shake.

## Measured camera in words
| Measured | Say |
|---|---|
| 0 px/frame for the whole shot | "locked-off camera, no movement at all" |
| steady sideways, < 3 % width/s | "trucks right at one slow, constant speed" |
| 3–8 % width/s | "trucks right at a steady walking pace" |
| > 15 % width/s | "fast whip pan" (only if the reference does it) |
| ease-in then constant | "after a one-second ease-in, one constant speed; never stops" |
| walls passing every 5 s | "near walls pass the lens every five seconds like wipes, at 5 s, 10 s, 15 s" |

## Descriptor library (pick, don't pile)
- **Lens:** 24 mm wide, 35 mm natural, 50 mm normal, 85 mm portrait compression, anamorphic 2x with oval bokeh.
- **Light:** soft window key from camera left; hard noon sun; warm tungsten practicals; single overhead lamp cone in
  haze; blue moonlight fill; rim light from behind.
- **Texture:** fine 35 mm grain; clean digital; halation around highlights; light haze.
- **Colour:** warm amber and teal; muted pastel; high-contrast black and white; natural daylight.
- **Performance:** small, real gestures; eyes on the other person; a beat of stillness before the line.

## Before you press run
- Every reference is in (all sheets, the clay clip). More references beat fewer; never tile sheets into one board.
- The prompt names no title, logo or caption.
- The camera paragraph matches measure_reference.py's numbers.
- The user has seen the exact price and said yes.
