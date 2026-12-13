# Running the production on Genga

Genga (app.genga.io) is a canvas: every asset is a node, wires carry references into generation nodes, and the
agent writes prompts from what the canvas knows. Genga Previs can drive it for the user in their own browser, or hand
the files over for the user to drop in themselves.

## Which browser
Use whichever the session has; the rules are the same:
- **Claude in Chrome**: the user's own Chrome, already signed in to app.genga.io.
- **A built-in browser pane** (the desktop app's preview / browser pane): sign-in happens in the pane, by the user.

Open Genga in **its own tab and keep it**: if other work needs the web (looking up references), use another tab, so
nothing navigates the Genga tab away mid-run.

## Getting local files into the page
The clay clip, stills and sheets live on disk; a browser page can't read local paths. In order of preference:
1. **The page's own upload**: the canvas's file picker or drag-and-drop. With Claude in Chrome, its file-upload tool
   can fill the picker; otherwise ask the user to pick the file you name.
2. **A tiny local server** as a fallback (e.g. a built-in browser pane that can't use a file picker): serve only the
   folder with the files on `127.0.0.1` with CORS allowed for the Genga origin, fetch the file from the page, and
   upload it through the app's own upload in the page. Stop the server when done. Never expose it beyond 127.0.0.1.
3. A result that lives on the canvas but has to be wired into a new node may need to be uploaded again the same way
   (fetch it in the page, then upload) before it can be wired.

## Working the canvas
- **Nodes added through the app's API from the page only show after a page reload.** Reload, then check they're there.
- **Click at a sensible zoom.** At very low zoom (below about a quarter) node buttons may ignore clicks. Zoom in until
  the node is readable, click by coordinate, then confirm the result from the page (a status change, the generations
  list), not from the click alone.
- If a rename in the side list doesn't stick after a reload, rename through the canvas itself and reload to check.

## Ground rules
- **The user signs in.** Never type a password, a code or payment details. If the app asks, stop and hand it back.
- **Every run that costs credits waits for a yes**, on the exact price the app shows, every single time. A yes for
  one run is not a yes for the next.
- **Nothing outward without asking:** no sharing, no publishing, no inviting.

## Read the canvas first
1. Open the project and canvas the user names.
2. Read the character sheets, location sheets and prop sheets that are there. Note each one's name and what it shows.
3. Use them for the previs: one dummy per character in cast order (BLUE, LILAC, MINT, CORAL, SUN; see docs/cast.jpg), set dressing
   chosen to match the location sheets (furniture, layout, light direction), props the beats need.
4. Tell the user which colour is which character. The same mapping goes into the prompt's clay key.

## Put the references in properly
The bible's sheet formats are in bible.md.
- **Every reference is its own node on the canvas**, wired into the generation node with an edge. Sheets, headshots,
  location angles, prop sheets, the clay clip: each one a node. Never upload a file straight into a generation node's
  slot; it can't be reused, seen or rewired.
- Give the generation node every reference it accepts. Don't cap them at a small number to save effort, and never tile
  several sheets into one board.
- The clay clip goes in as the video reference of the model's reference-to-video mode.

## Prices and the balance
- **Read the price from the node's Run button** ("Run · N credits"). Never try to learn a price by starting a run with
  a low credit cap or any other trick: that is a spend attempt, and the safety layer blocks it (rightly).
- **The price on a node can be lower than what's charged.** Read the account balance before and after every run (or
  batch) and tell the user both numbers and the difference. If the charge is higher than shown, say so plainly.
- An image node with an edit model and no reference shows no price and can't run: give it a reference, or switch to
  the model's text-to-image version.

## Write and run the shot
1. Write the picture-only prompt (prompting.md) into the shot node.
2. Set the aspect (9:16 or 16:9) and length to match the clay clip.
3. Read the price the node shows and the balance. Tell the user: "This shot costs N credits. Run it?" Wait for yes.
4. Run one test shot. When it lands, compare it frame by frame with the clay (camera, timing, blocking, faces).
5. Only after the test holds: the rest of the shots, each with its own price and yes (or one yes for a batch the user
   explicitly approves with its total).

## If the user says no to the browser
Do the same work and hand over:
- `clay.mp4` (clean clip), the review copy, the contact sheet of stills,
- `PROMPT.md` (one prompt per shot) and the clay key,
- a list of which sheet goes into which node, in order.
Tell them where each file goes: "Drop clay.mp4 on the canvas as a node and wire it into the shot's video reference;
wire each sheet node into the same shot; paste the prompt into the shot node."
