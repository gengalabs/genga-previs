# Genga Previs

A Claude Code skill that acts your film out in clay before you spend a credit on AI video.

Tell Claude what the scene is (or show it an inspiration clip). Genga Previs measures the reference camera, writes the
beats on a timeline, builds the scene in Blender with real furniture and Genga-coloured mannequins that sit, talk,
reach and walk, renders stills for you to check, then a clean clay clip. That clip becomes the camera and blocking
reference for the video model, with a picture-only prompt written from the same numbers. If you use
[Genga](https://genga.io), it can run the production on your canvas in your browser, asking before every credit.

![example still](docs/example.jpg)

## Install

Claude Code finds skills in `~/.claude/skills/`. Either clone straight in there, or keep the repo anywhere you like
and link it in.

**Clone straight into the skills folder**

    # macOS / Linux
    git clone https://github.com/gengalabs/genga-previs ~/.claude/skills/genga-previs

    # Windows (PowerShell)
    git clone https://github.com/gengalabs/genga-previs "$env:USERPROFILE\.claude\skills\genga-previs"

**Or keep the repo elsewhere and link it** (handy if you work on it; no admin rights needed)

    # macOS / Linux
    git clone https://github.com/gengalabs/genga-previs ~/code/genga-previs
    ln -s ~/code/genga-previs ~/.claude/skills/genga-previs

    # Windows (PowerShell): a directory junction
    git clone https://github.com/gengalabs/genga-previs C:\code\genga-previs
    New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\genga-previs" -Target C:\code\genga-previs

Then open Claude Code and say: **set up Genga Previs**. Claude runs the setup for you (it shows what it will download
and asks first). To do it by hand instead (Python 3.8+, standard library only; on Windows `python3` is usually the
Microsoft Store stub, so use `py -3`):

    python3 ~/.claude/skills/genga-previs/setup/install.py                               # macOS / Linux
    py -3 "$env:USERPROFILE\.claude\skills\genga-previs\setup\install.py"            # Windows

`install.py` shows its plan and asks y/N; `--yes` skips the question, `--dry-run` only shows the plan.
`setup/check.py` tells you what's installed at any time: exit code 0 = ready, 1 = something is missing (read the
report; it's not a crash). Blender usually isn't on your PATH: use the path `check.py` prints wherever this README
says `blender`.

## What setup downloads

It shows the plan with sizes and asks before downloading anything. Everything goes into `~/genga-previs-data`
(change it with `--data`), nothing is installed system-wide and nothing needs admin rights. Re-running it only fetches
what's missing.

| What | Size | From |
|---|---|---|
| Blender 5.3 (portable, only if you don't have 5.3) | ~425 MB (Windows zip), similar on macOS / Linux | blender.org and its official mirrors, checksum-checked |
| Poly Haven, everything (the default): 37 models, 17 textures (1k), 3 HDRIs (2k) | ~170 MB | api.polyhaven.com |
| `--subset example`: just what the dinner example needs | ~24 MB | api.polyhaven.com |
| `--subset outdoor`: rocks, boulders, dead trees, red dirt / rocky / gravel / grass / cliff textures, a noon and a late-afternoon sky-only HDRI | ~78 MB | api.polyhaven.com |
| Quaternius Universal Animation Library 1 + 2 (Standard) | 0 (15.7 MB, ships in `assets/quaternius/`) | bundled, CC0 |

The mannequin rig and its animations come with the skill, so setup is fully automatic. Setup checks them against
`assets/quaternius/SHA256SUMS` and copies them into the data folder. Only if they're missing or damaged (a partial
clone) does it fall back to the free itch.io packs: *Universal Animation Library [Standard]* and *Universal Animation
Library 2 [Standard]* from https://quaternius.itch.io/universal-animation-library and
https://quaternius.itch.io/universal-animation-library-2. Leave the zips in Downloads (or `<data>/inbox`) or pass
`--ual-from <folder>`, and run install.py again.

You also need **ffmpeg** on your PATH for clips and contact sheets (`brew install ffmpeg`, `winget install Gyan.FFmpeg`).

## The cast

![the five cast colours](docs/cast.jpg)

One body colour per character, in this order. The colour word goes into the video prompt as the clay key
("CLAY KEY: BLUE = the woman. LILAC = the man.").

| # | Word | Body | G mark | |
|---|---|---|---|---|
| 0 | BLUE | `#5555FF` | white | Genga blue, the lead |
| 1 | LILAC | `#A892FF` | white | Genga lilac |
| 2 | MINT | `#2FCB94` | white | cool green-teal, far from both blues |
| 3 | CORAL | `#FF6B6B` | white | warm pink-red, opposite mint |
| 4 | SUN | `#FFD447` | Genga blue | warm yellow, the lightest body |

Two brand colours plus three companions of the same soft, saturated weight, spread round the colour wheel so five
figures read apart in clay and on the cream stage. Joints are Genga ink `#1A1B22`; the eye-dot is white. Need more
than five? `Dummy(..., colour="#hex")`.

## What's inside

    SKILL.md                    how Claude runs a previs
    assets/quaternius/          the mannequin rig + animations (Quaternius, CC0), licence, SHA256SUMS
    setup/install.py, check.py  installer and doctor (standard library only)
    blender/genga_kit.py        scene, materials, Poly Haven props, mannequins (any height), IK, carry, look, camera,
                                Dutch roll, many shots per scene, visibility, terrain, one-take, render
    blender/genga_dummy.py      the Genga dummy: cast colours, ink joints, G mark, eye-dot
    blender/genga_blobs.py      non-human stand-ins: puddle, a blob rising from the ground, a lumpy creature
    blender/genga_stage.py      clay cyc, lighting presets, slated review copies
    blender/presets/*.json      studio, music_video, night_street, daylight, golden_hour, outdoor_sun
    blender/example_scene.py    two dummies at a dinner table, 4 s
    blender/example_outdoor.py  a hero, a 3.8 m giant and a blob rising from a puddle at golden hour, 3 s
    tools/measure_reference.py  contact sheet + measured pan speed, holds and cuts of any clip
    tools/contact_sheet.py      stills QA sheet
    references/                 method, asset bible formats, camera, action names, prompting, Genga, mistakes

Try the examples (from the skill folder; `blender` = the path check.py prints):

    blender -b --factory-startup -noaudio --python blender/example_scene.py -- --stills --film --review
    blender -b --factory-startup -noaudio --python blender/example_outdoor.py -- --stills       # needs the outdoor kit

![outdoor example](docs/example_outdoor.jpg)

## Credits

- Camera rulebook adapted from **Sirio Berati**'s cinematic-previs skill (MIT).
- Furniture, props, textures and HDRI: **Poly Haven** (CC0).
- Mannequin and animations: models by **Quaternius**, quaternius.com, Universal Animation Library 1 and 2 (CC0),
  bundled in `assets/quaternius/`.
- **Blender** (GPL), downloaded from blender.org.

See NOTICE.md and LICENSE.
