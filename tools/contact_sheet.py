#!/usr/bin/env python3
"""Stills QA sheet: lay a folder of rendered stills (or chosen frames of a clip) out on one image, labelled,
so you can check framing, contact points, hands, facing and props in one look. Then open the stills
full size for anything that looks off: a thumbnail hides a hand through a table.

    python3 tools/contact_sheet.py STILLS_DIR [--out sheet.png] [--cols 4] [--width 360] [--pattern "*.png"]
    python3 tools/contact_sheet.py clip.mp4 --frames 0,24,48,72,95 [--out sheet.png]

Needs ffmpeg. Standard library only.
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile


def ffmpeg():
    p = shutil.which("ffmpeg")
    if not p:
        sys.exit("ffmpeg not found. Install it (macOS: brew install ffmpeg, Windows: winget install Gyan.FFmpeg).")
    return p


def font_arg():
    """drawtext needs a font file on Windows (no fontconfig); empty string elsewhere if none is found"""
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "/System/Library/Fonts/SFNS.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.isfile(f):
            return "fontfile='" + f.replace(":", r"\:") + "':"
    return ""


def esc(s):
    return s.replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


def frames_from_clip(clip, frames, tmp):
    paths = []
    for f in frames:
        p = os.path.join(tmp, f"F_{f:04d}.png")
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-i", clip, "-vf", f"select=eq(n\\,{f})", "-frames:v", "1", p],
                       check=True)
        paths.append(p)
    return paths


def sheet(paths, out, cols=4, width=360):
    """grid of labelled tiles (all stills should share one aspect); empty slots are ink"""
    ff = ffmpeg()
    n = len(paths)
    cols = max(1, min(cols, n))
    rows = (n + cols - 1) // cols
    args, chains = [], []
    for i, p in enumerate(paths):
        args += ["-i", p]
        label = esc(os.path.splitext(os.path.basename(p))[0])
        chains.append(f"[{i}:v]scale={width}:-2,setsar=1,pad=iw+8:ih+8:4:4:color=0x1A1B22,"
                      f"drawtext={font_arg()}text='{label}':x=10:y=10:fontsize=18:fontcolor=0xFBF8EE:"
                      f"box=1:boxcolor=0x1A1B22@0.75[v{i}]")
    if rows * cols > n:                             # blank tiles copied from the first tile, painted ink
        extra = rows * cols - n
        chains[0] = chains[0][:-len("[v0]")] + f"[t0];[t0]split={extra + 1}[v0]" + "".join(f"[e{j}]" for j in range(extra))
        chains += [f"[e{j}]drawbox=c=0x1A1B22:t=fill[v{n + j}]" for j in range(extra)]
    layout = "|".join(f"{'+'.join(['w0'] * (k % cols)) or '0'}_{'+'.join(['h0'] * (k // cols)) or '0'}"
                      for k in range(rows * cols))
    fc = ";".join(chains) + ";" + "".join(f"[v{k}]" for k in range(rows * cols))
    fc += f"xstack=inputs={rows * cols}:layout={layout}[out]" if rows * cols > 1 else "null[out]"
    subprocess.run([ff, "-v", "error", "-y", *args, "-filter_complex", fc, "-map", "[out]", "-frames:v", "1", out],
                   check=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="a folder of stills, or a clip with --frames")
    ap.add_argument("--frames", help="comma-separated frame numbers to pull from a clip")
    ap.add_argument("--out")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--width", type=int, default=360)
    ap.add_argument("--pattern", default="*.png")
    a = ap.parse_args()
    src = os.path.abspath(a.src)
    if os.path.isdir(src):
        paths = sorted(glob.glob(os.path.join(src, a.pattern)))
        out = a.out or os.path.join(src, "_sheet.png")
        paths = [p for p in paths if os.path.abspath(p) != os.path.abspath(out)]
        if not paths:
            sys.exit(f"No {a.pattern} in {src}")
        print(sheet(paths, out, a.cols, a.width))
    else:
        if not a.frames:
            sys.exit("For a clip, say which frames: --frames 0,24,48")
        out = a.out or os.path.splitext(src)[0] + "_sheet.png"
        with tempfile.TemporaryDirectory() as tmp:
            paths = frames_from_clip(src, [int(f) for f in a.frames.split(",")], tmp)
            print(sheet(paths, out, a.cols, a.width))


if __name__ == "__main__":
    main()
