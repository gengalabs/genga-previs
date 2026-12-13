#!/usr/bin/env python3
"""Measure an inspiration video before you copy its camera.

    python3 tools/measure_reference.py reference.mp4 [--out DIR] [--fps 2] [--cols 6] [--json]

Writes into DIR (default: <video name>_measure/ next to the video):
  contact.png      a 2-frames-a-second contact sheet with timecodes, so you can SEE the shots
  measure.json     per-frame horizontal pan speed (px/frame at the source size), the cuts and the holds
and prints a plain summary: each shot's length, its average pan in px/frame and % of frame width per second,
and whether it holds still.

How the pan is measured: every frame is shrunk to a 256-px-wide grey strip, each column's brightness is
averaged, and the shift that best lines up two neighbouring frames' column profiles is the pan for that frame.
A big jump in the profile is a cut. It is a measurement, not a guess, but it only sees horizontal movement
(pans, trucks, arcs read as pans). Check it against the contact sheet.

Needs ffmpeg and ffprobe on PATH (setup/install.py finds them). Standard library only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

W = 256           # analysis width
H = 144


def need(tool):
    p = shutil.which(tool)
    if not p:
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "setup"))
            import common as C
            p = (C.load_config(C.data_dir()) or {}).get(tool)
        except Exception:
            p = None
    if not p:
        sys.exit(f"{tool} not found. Install ffmpeg (macOS: brew install ffmpeg, Windows: winget install Gyan.FFmpeg).")
    return p


def font_arg():
    """drawtext needs a font file on Windows (no fontconfig); empty string elsewhere if none is found"""
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "/System/Library/Fonts/SFNS.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.isfile(f):
            return "fontfile='" + f.replace(":", r"\:") + "':"
    return ""


def probe(path):
    out = subprocess.run([need("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    s = d["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return int(s["width"]), int(s["height"]), float(num) / float(den), float(d["format"]["duration"])


def frames_grey(path):
    p = subprocess.Popen([need("ffmpeg"), "-v", "error", "-i", path, "-vf", f"scale={W}:{H},format=gray",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    n = W * H
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield b
    p.wait()


def profile(buf):
    cols = [0] * W
    for y in range(H):
        row = buf[y * W:(y + 1) * W]
        for x in range(W):
            cols[x] += row[x]
    m = sum(cols) / W
    return [c / H - m / H for c in cols]          # mean-removed: brightness changes don't read as motion


def best_shift(a, b, maxs=40):
    """shift s (analysis px, sub-pixel) that minimises mean |a[x] - b[x+s]|; positive = content moved right"""
    errs = {}
    for s in range(-maxs, maxs + 1):
        lo, hi = max(0, -s), min(W, W - s)
        if hi - lo < W // 2:
            continue
        errs[s] = sum(abs(a[x] - b[x + s]) for x in range(lo, hi)) / (hi - lo)
    bs = min(errs, key=errs.get)
    best = errs[bs]
    if bs - 1 in errs and bs + 1 in errs:          # parabola through the three best points: sub-pixel shift
        l, c, r = errs[bs - 1], best, errs[bs + 1]
        d = l - 2 * c + r
        if d > 1e-9:
            return bs + 0.5 * (l - r) / d, best
    return float(bs), best


def contact(path, out_png, fps=2.0, cols=6, width=320):
    ff = need("ffmpeg")
    dur = probe(path)[3]
    n = max(1, int(dur * fps + 0.999))
    rows = (n + cols - 1) // cols
    vf = (f"fps={fps},scale={width}:-2,"
          f"drawtext={font_arg()}text='%{{pts\\:hms}}':x=6:y=6:fontsize=16:fontcolor=white:box=1:boxcolor=black@0.6,"
          f"tile={cols}x{rows}:padding=4:margin=4:color=0x1A1B22")
    subprocess.run([ff, "-v", "error", "-y", "-i", path, "-vf", vf, "-frames:v", "1", out_png], check=True)
    return out_png


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out")
    ap.add_argument("--fps", type=float, default=2.0, help="contact sheet frames per second (default 2)")
    ap.add_argument("--cols", type=int, default=6)
    ap.add_argument("--cut", type=float, default=2.5, help="cut threshold, x the median frame difference")
    ap.add_argument("--hold", type=float, default=0.15, help="below this px/frame (source size) = holding still")
    ap.add_argument("--json", action="store_true", help="print the JSON instead of the summary")
    a = ap.parse_args()

    src = os.path.abspath(a.video)
    out = os.path.abspath(a.out or os.path.splitext(src)[0] + "_measure")
    os.makedirs(out, exist_ok=True)
    w, h, fps, dur = probe(src)
    scale = w / W

    shifts, errs, prev = [], [], None
    for buf in frames_grey(src):
        pr = profile(buf)
        if prev is not None:
            s, e = best_shift(prev, pr)
            shifts.append(s)
            errs.append(e)
        prev = pr
    if not shifts:
        sys.exit("Couldn't read frames from the video.")
    med = sorted(errs)[len(errs) // 2] or 1e-6
    cuts = [i + 1 for i, e in enumerate(errs) if e > a.cut * med and e > 4.0]

    bounds = [0] + cuts + [len(shifts) + 1]
    shots = []
    for k in range(len(bounds) - 1):
        f0, f1 = bounds[k], bounds[k + 1]
        inner = [shifts[i] for i in range(f0, f1 - 1) if i < len(shifts) and (i + 1) not in cuts]
        px = (sum(inner) / len(inner) * scale) if inner else 0.0
        shots.append({
            "shot": k + 1, "start_s": round(f0 / fps, 3), "end_s": round(f1 / fps, 3),
            "frames": f1 - f0, "pan_px_per_frame": round(px, 2),
            "pan_pct_width_per_s": round(100 * px * fps / w, 1),
            "direction": "hold" if abs(px) < a.hold else ("content moves right (camera pans LEFT)" if px > 0
                                                          else "content moves left (camera pans RIGHT)"),
        })
    data = {"video": src, "width": w, "height": h, "fps": round(fps, 3), "duration_s": round(dur, 3),
            "cuts_at_s": [round(c / fps, 3) for c in cuts], "shots": shots,
            "per_frame_px": [round(s * scale, 2) for s in shifts]}
    with open(os.path.join(out, "measure.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    sheet = contact(src, os.path.join(out, "contact.png"), a.fps, a.cols)

    if a.json:
        print(json.dumps(data, indent=1))
        return
    print(f"{os.path.basename(src)}: {w}x{h}, {fps:.3f} fps, {dur:.2f} s, {len(shots)} shot(s)")
    for s in shots:
        print(f"  shot {s['shot']:>2}  {s['start_s']:6.2f}-{s['end_s']:6.2f} s  {s['frames']:>4} f  "
              f"{s['pan_px_per_frame']:+6.2f} px/f  {s['pan_pct_width_per_s']:+5.1f} %w/s  {s['direction']}")
    print(f"contact sheet: {sheet}")
    print(f"numbers:       {os.path.join(out, 'measure.json')}")


if __name__ == "__main__":
    main()
