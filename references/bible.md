# The asset bible: sheet formats

Make every sheet before any video. The video model only keeps a face, an outfit, a room or a prop the same from shot
to shot if it is shown the same reference every time. Never trim the bible to save credits: a missing sheet is the
most expensive way to save.

**On Genga, each reference is its own node** on the canvas (one sheet, one node), named for what it shows, and wired
into every generation node that needs it. Never tile several sheets into one board and never upload a sheet straight
into a generation node's slot. Off Genga, keep each as its own file with the same name.

Write each sheet's prompt from the script and the previs: what the shots need to see is what the sheet must show.
Show the user every sheet before using it, and check it panel by panel (faces match across panels, hands have five
fingers, the outfit is the same in every view, nothing is cropped).

## Characters
| Sheet | Format | What it shows |
|---|---|---|
| **Character sheet** | 4:3 | Left third: a portrait (head and shoulders, front, neutral light). Right two thirds: three full bodies side by side, front, side, back, same outfit, neutral pose, plain light-grey ground, no props unless the character always carries one. Bodies may be shown without the head repeated if the model drifts on faces. |
| **Headshot** | 1:1 | One clean face, front, even light, neutral expression, plain background. The reference you wire into every shot the face is in. |
| **Outfit sheet** (one per outfit) | 4:3 | Same layout as the character sheet in the new outfit. One per costume change; name it for the scene it's worn in. |
| **Expression sheet** (optional) | 4:3 | 6 to 9 heads in a grid: the expressions the script needs. |

## Locations
| Sheet | Format | What it shows |
|---|---|---|
| **Master** | 16:9 | The wide establishing view, at the time of day and light the scene plays in. |
| **6-angle sheet** | 4:3 grid | Six views of the same place: front, reverse (looking back the other way), left, right, a three-quarter high angle and a **top-down plan**. The top-down view is the one that keeps the layout (where the door is, which side the window is) the same in every shot. Keep the light direction the same in every panel ("sun from the left in every panel"). |
| **Detail panels** (optional) | 4:3 | Close views of surfaces the camera will be close to: a table top, a wall, the ground. |

Match the previs set to the top-down view (positions of furniture, doors, rocks) and the lighting preset to the
master's light direction, so the clay clip and the sheets agree.

## Props
| Sheet | Format | What it shows |
|---|---|---|
| **Prop sheet** | 4:3 | A technical sheet: front, side, top and three-quarter views on a plain ground, with its real size written on it (for example "28 cm tall"), so the model scales it right in a hand. |
| **States** | 4:3 | A prop that changes gets every state on its own sheet or in labelled panels: **closed and open** (a box, a book, a door), whole and broken, empty and full, off and lit. |

## Which model for which sheet
Pick per asset and tell the user why; let them choose. As a starting point:
- Characters and outfits: an image model that holds identity well from a reference (headshot first, then the sheet
  from the headshot). A brand-new character with no photo: make the headshot first with a text-to-image model, then
  build the sheet from it.
- Locations: an image model strong at wide environments and consistent light; make the master first, then the
  6-angle sheet from the master.
- Props: a model good at clean product-style views on plain grounds.
- Some image models are edit models that need at least one reference image to run; a brand-new asset with no
  reference has to start on a text-to-image model.

## Naming
`CHARACTER - <name> - sheet`, `CHARACTER - <name> - headshot`, `OUTFIT - <name> - <scene>`, `LOCATION - <place> -
master`, `LOCATION - <place> - 6 angles`, `PROP - <thing>`, `PROP - <thing> - open`. The same names go into the
prompt's reference list and the hand-over list.
