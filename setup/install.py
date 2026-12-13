"""Genga Previs setup. Python 3 standard library only. Mac, Windows and Linux.

    python3 setup/install.py            show the plan with sizes, ask y/N, then install
    python3 setup/install.py --yes      no question
    python3 setup/install.py --dry-run  only show the plan

What it puts in your data folder (~/genga-previs-data unless you pass --data):
  blender/      Blender 5.3 from blender.org, only if you don't have 5.3 already (portable: no admin, no installer)
  polyhaven/    the Poly Haven starter kit (CC0): 1k glTF models, 1k textures, one 2k HDRI
  quaternius/   Quaternius Universal Animation Library 1 + 2, Standard (CC0): the mannequin rig and its actions,
                copied from the skill's own assets/quaternius/ (no download)
  genga-stage.blend  the Genga clay stage, built and test-rendered at the end
  config.json   where everything is, read by the Blender scripts

Safe to run again: anything already there is skipped.

Options:
  --data DIR          install somewhere else (saved in ~/.genga-previs.json so the scripts find it)
  --subset example    only the Poly Haven pieces the dinner example needs (about 25 MB)
  --subset outdoor    only the outdoor kit: rocks, dead trees, ground textures, two sky HDRIs (example_outdoor.py)
  --blender PATH      use this Blender instead of looking for one
  --ual-from PATH     only if the bundled rig is missing: a folder or .zip holding UAL1_Standard.glb / UAL2_Standard.glb
  --skip-blender --skip-polyhaven --skip-quaternius --skip-stage
  --no-pointer        don't write ~/.genga-previs.json
"""
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

API = "https://api.polyhaven.com"


# ---------------------------------------------------------------- network
def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": C.USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_json(url):
    return json.loads(fetch(url).decode("utf-8"))


def _ssl_problem(e):
    return "CERTIFICATE" in str(e).upper() or "SSL" in str(e).upper()


def _curl():
    return shutil.which("curl")


def head_size(url):
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": C.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            ctype = r.headers.get("Content-Type", "")
            n = int(r.headers.get("Content-Length") or 0)
            return n if "html" not in ctype else 0
    except (urllib.error.URLError, OSError, ValueError) as e:
        if _ssl_problem(e) and _curl():
            # some Python installs carry an outdated certificate store; the system curl uses the OS one
            r = subprocess.run([_curl(), "-sIL", "-A", C.USER_AGENT, url], capture_output=True, text=True)
            size, html = 0, False
            for line in r.stdout.splitlines():
                k, _, v = line.partition(":")
                if k.lower() == "content-length" and v.strip().isdigit():
                    size = int(v.strip())
                if k.lower() == "content-type":
                    html = "html" in v
            return 0 if html else size
        return 0


def download(url, dest, size=None, md5=None, sha256=None, label=None, tries=3):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": C.USER_AGENT})
            h5, h256, got, last = hashlib.md5(), hashlib.sha256(), 0, 0.0
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                if "html" in (r.headers.get("Content-Type") or ""):
                    raise IOError("got a web page instead of the file")
                total = int(r.headers.get("Content-Length") or size or 0)
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    h5.update(b)
                    h256.update(b)
                    got += len(b)
                    if total > 20 << 20 and time.time() - last > 2:
                        last = time.time()
                        print(f"    {label or os.path.basename(dest)}: {C.human(got)} of {C.human(total)}",
                              flush=True)
            if md5 and h5.hexdigest() != md5:
                raise IOError("checksum mismatch (md5)")
            if sha256 and h256.hexdigest() != sha256:
                raise IOError("checksum mismatch (sha256)")
            os.replace(tmp, dest)
            return got
        except (urllib.error.URLError, OSError, IOError) as e:
            if os.path.exists(tmp):
                os.remove(tmp)
            if _ssl_problem(e) and _curl():
                return _curl_download(url, dest, md5, sha256)
            if attempt == tries:
                raise
            print(f"    retrying {os.path.basename(dest)} ({e})", flush=True)
            time.sleep(2 * attempt)


def _curl_download(url, dest, md5=None, sha256=None):
    """fallback for Pythons with an outdated certificate store: the OS curl checks the certificate,
    we still check the checksum"""
    tmp = dest + ".part"
    r = subprocess.run([_curl(), "-fL", "--retry", "3", "-A", C.USER_AGENT, "-o", tmp, url])
    if r.returncode != 0 or not os.path.isfile(tmp):
        raise IOError(f"curl couldn't fetch {url}")
    if md5 and _hash(tmp, "md5") != md5:
        os.remove(tmp)
        raise IOError("checksum mismatch (md5)")
    if sha256 and _hash(tmp, "sha256") != sha256:
        os.remove(tmp)
        raise IOError("checksum mismatch (sha256)")
    os.replace(tmp, dest)
    return os.path.getsize(dest)


def _hash(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- Poly Haven
def ph_model_files(name):
    """[(url, relative path, size, md5)] for a model's 1k glTF"""
    d = fetch_json(f"{API}/files/{name}")
    g = d["gltf"]["1k"]["gltf"]
    out = [(g["url"], os.path.basename(g["url"]), g.get("size", 0), g.get("md5"))]
    for rel, inc in g.get("include", {}).items():
        out.append((inc["url"], rel, inc.get("size", 0), inc.get("md5")))
    return out


def ph_texture_files(name):
    d = fetch_json(f"{API}/files/{name}")
    out = []
    for kind in ("Diffuse", "nor_gl", "Rough"):
        if kind in d and "1k" in d[kind] and "jpg" in d[kind]["1k"]:
            f = d[kind]["1k"]["jpg"]
            out.append((f["url"], os.path.basename(f["url"]), f.get("size", 0), f.get("md5")))
    return out


def ph_hdri_file(name):
    f = fetch_json(f"{API}/files/{name}")["hdri"]["2k"]["hdr"]
    return f["url"], f.get("size", 0), f.get("md5")


def plan_polyhaven(data, subset):
    models, textures, hdris = C.subset_lists(subset)
    jobs, skipped = [], 0
    for name in models:
        if C.model_ok(data, name):
            skipped += 1
            continue
        jobs.append(("model", name, ph_model_files(name)))
    for name in textures:
        if C.texture_ok(data, name):
            skipped += 1
            continue
        jobs.append(("texture", name, ph_texture_files(name)))
    for h in hdris:
        if not os.path.isfile(C.hdri_path(data, h)):
            url, size, md5 = ph_hdri_file(h)
            jobs.append(("hdri", h, [(url, os.path.basename(url), size, md5)]))
        else:
            skipped += 1
    return jobs, skipped


def run_polyhaven(data, jobs):
    total = 0
    for i, (kind, name, files) in enumerate(jobs, 1):
        print(f"  [{i}/{len(jobs)}] {kind} {name}", flush=True)
        base = C.ph_dir(data) if kind == "hdri" else os.path.join(C.ph_dir(data), name)
        for url, rel, size, md5 in files:
            dest = os.path.join(base, *rel.split("/"))
            if os.path.isfile(dest) and (not size or os.path.getsize(dest) == size):
                continue
            total += download(url, dest, size=size, md5=md5)
    return total


# ---------------------------------------------------------------- Quaternius UAL
def _glbs_in_zip(path):
    """{'UAL1': bytes, 'UAL2': bytes} found anywhere inside the zip, whatever the folder names are
    (the packs' folders contain spaces and even newlines, so we read members directly)"""
    out = {}
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            leaf = info.filename.replace("\\", "/").split("/")[-1].strip()
            for key in ("UAL1", "UAL2"):
                if leaf == f"{key}_Standard.glb" and key not in out:
                    # prefer the Unreal-Godot export, the one the kit is built on
                    cands = [i for i in z.infolist()
                             if i.filename.replace("\\", "/").split("/")[-1].strip() == leaf]
                    best = next((c for c in cands if "unreal" in c.filename.lower()), cands[0])
                    out[key] = z.read(best)
    return out


def _glbs_in_dir(path):
    out = {}
    for root, _dirs, files in os.walk(path):
        for f in files:
            for key in ("UAL1", "UAL2"):
                if f.strip() == f"{key}_Standard.glb":
                    full = os.path.join(root, f)
                    if key not in out or "unreal" in full.lower():
                        out[key] = full
            if f.lower().endswith(".zip") and "universal animation library" in f.lower():
                for k, v in _glbs_in_zip(os.path.join(root, f)).items():
                    out.setdefault(k, v)
    return out


def ual_sources(data, ual_from):
    """where we can take UAL1/UAL2 from without the internet: the copies bundled in the skill first,
    then (fallback, e.g. a clone without them) --ual-from, <data>/inbox and ~/Downloads"""
    found = dict(C.bundled_ual())
    if len(found) == 2:
        return found
    places = []
    if ual_from:
        places.append(ual_from)
    places.append(os.path.join(data, "inbox"))
    places.append(os.path.join(os.path.expanduser("~"), "Downloads"))
    for p in places:
        if not os.path.exists(p):
            continue
        if os.path.isfile(p) and p.lower().endswith(".zip"):
            got = _glbs_in_zip(p)
        elif os.path.isdir(p):
            if p.endswith("Downloads"):
                got = {}
                for f in os.listdir(p):
                    if f.lower().endswith(".zip") and "universal animation library" in f.lower() \
                            and "standard" in f.lower():
                        for k, v in _glbs_in_zip(os.path.join(p, f)).items():
                            got.setdefault(k, v)
            else:
                got = _glbs_in_dir(p)
        else:
            got = {}
        for k, v in got.items():
            found.setdefault(k, v)
    return found


def run_quaternius(data, found):
    q = os.path.join(data, "quaternius")
    os.makedirs(q, exist_ok=True)
    for key, src in found.items():
        dest = os.path.join(q, f"{key}_Standard.glb")
        if isinstance(src, bytes):
            with open(dest, "wb") as f:
                f.write(src)
        else:
            shutil.copyfile(src, dest)
        print(f"  {key}_Standard.glb -> {dest}", flush=True)


def quaternius_manual_steps(data, missing):
    inbox = os.path.join(data, "inbox")
    lines = ["", "  The Quaternius rig normally ships inside the skill (assets/quaternius/), but it isn't there",
             "  or doesn't match SHA256SUMS. Re-clone the skill, or fetch it by hand (itch.io asks you to",
             "  click through its 'name your own price' page; $0 is fine, it's CC0). Two minutes:", ""]
    for key in missing:
        lines.append(f"    {key}: {C.UAL_PAGES[key]}")
        lines.append(f"         Download -> 'No thanks, just take me to the downloads' -> {C.UAL_ZIPS[key]}")
    lines += ["", f"  Then drop the zip(s) in   {inbox}", "  (or just leave them in your Downloads folder) and run this setup again.",
              "  Odd folder names inside the zips are fine: setup reads the .glb files straight out of them.", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- Blender
def blender_plan():
    key = (platform.system(), C.arch())
    if key not in C.BLENDER_BUILDS:
        return None
    fname, sha = C.BLENDER_BUILDS[key]
    size = 0
    for base in C.BLENDER_BASES:
        size = head_size(base + fname)
        if size:
            break
    return fname, sha, size


def install_blender(data, fname, sha):
    dl = os.path.join(data, "downloads", fname)
    if not (os.path.isfile(dl) and _sha256(dl) == sha):
        last = None
        for base in C.BLENDER_BASES:
            try:
                print(f"  downloading {fname} from {base.split('/')[2]}", flush=True)
                download(base + fname, dl, sha256=sha, label=fname, tries=2)
                break
            except (urllib.error.URLError, OSError, IOError) as e:
                last = e
                print(f"    {base.split('/')[2]} didn't work ({e}), trying the next official mirror", flush=True)
        else:
            raise SystemExit(f"Couldn't download Blender ({last}). Get it from https://www.blender.org/download/ "
                             f"and run setup again with --blender <path to blender>.")
    dest = os.path.join(data, "blender")
    os.makedirs(dest, exist_ok=True)
    sysname = platform.system()
    print("  unpacking Blender", flush=True)
    if fname.endswith(".zip"):
        with zipfile.ZipFile(dl) as z:
            z.extractall(dest)
        exe = os.path.join(dest, fname[:-4], "blender.exe")
    elif fname.endswith(".tar.xz"):
        with tarfile.open(dl) as t:
            t.extractall(dest)
        exe = os.path.join(dest, fname[:-7], "blender")
    else:  # macOS dmg: mount, copy the app into the data folder, unmount. No admin needed.
        mnt = tempfile.mkdtemp(prefix="genga-previs-dmg-")
        subprocess.run(["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mnt, dl], check=True)
        try:
            app = os.path.join(dest, "Blender.app")
            if os.path.exists(app):
                shutil.rmtree(app)
            subprocess.run(["ditto", os.path.join(mnt, "Blender.app"), app], check=True)
        finally:
            subprocess.run(["hdiutil", "detach", mnt, "-quiet"], check=False)
        exe = os.path.join(dest, "Blender.app", "Contents", "MacOS", "Blender")
    if sysname == "Windows" or fname.endswith(".zip"):
        # a "portable" folder keeps Blender's settings beside it instead of in AppData
        os.makedirs(os.path.join(os.path.dirname(exe), "portable"), exist_ok=True)
    if not os.path.isfile(exe):
        raise SystemExit(f"Blender unpacked but {exe} is missing.")
    return exe


def _sha256(path):
    return _hash(path, "sha256")


# ---------------------------------------------------------------- the stage
def build_stage(blender, data):
    script = os.path.join(C.SKILL_DIR, "blender", "genga_stage.py")
    out = os.path.join(data, "genga-stage.blend")
    still = os.path.join(data, "genga-stage-check.png")
    env = dict(os.environ, GENGA_PREVIS_DATA=data)
    r = subprocess.run([blender, "-b", "--factory-startup", "-noaudio", "--python", script, "--",
                        "--save", out, "--check-still", still], env=env, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.isfile(out):
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("Building the Genga stage failed (output above).")
    return out, still


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Set up Genga Previs.")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--subset", choices=C.SUBSETS, default="full")
    ap.add_argument("--blender")
    ap.add_argument("--ual-from")
    ap.add_argument("--skip-blender", action="store_true")
    ap.add_argument("--skip-polyhaven", action="store_true")
    ap.add_argument("--skip-quaternius", action="store_true")
    ap.add_argument("--skip-stage", action="store_true")
    ap.add_argument("--no-pointer", action="store_true")
    a = ap.parse_args()

    data = C.data_dir(a.data)
    cfg = C.load_config(data)
    C.say("Genga Previs setup")
    C.say(f"  data folder: {data}")
    C.say("  checking what you already have...")

    # Blender
    blender, bver, bplan = None, None, None
    if a.blender:
        blender, bver = a.blender, C.blender_version(a.blender)
        if not bver:
            raise SystemExit(f"{a.blender} doesn't run as Blender.")
    elif not a.skip_blender:
        blender, other = C.find_blender(data)
        if blender:
            bver = C.blender_version(blender)
        else:
            bplan = blender_plan()
            if other:
                C.say(f"  found Blender {other[1]} at {other[0]}, but the scripts are made for {C.BLENDER_SERIES}")

    # Poly Haven
    ph_jobs, ph_skipped = ([], 0)
    if not a.skip_polyhaven:
        try:
            ph_jobs, ph_skipped = plan_polyhaven(data, a.subset)
        except (urllib.error.URLError, OSError, KeyError, ValueError) as e:
            raise SystemExit(f"Couldn't reach the Poly Haven API ({e}). Check your connection and run setup again.")
    ph_bytes = sum(s for _k, _n, files in ph_jobs for _u, _r, s, _m in files)

    # Quaternius
    u1, u2 = C.ual_paths(data)
    have = {"UAL1": os.path.isfile(u1), "UAL2": os.path.isfile(u2)}
    found = {}
    if not a.skip_quaternius and not all(have.values()):
        found = {k: v for k, v in ual_sources(data, a.ual_from).items() if not have[k]}
    missing = [k for k in ("UAL1", "UAL2") if not have[k] and k not in found] if not a.skip_quaternius else []

    ffmpeg, ffprobe = C.find_ffmpeg()

    # ---- the plan
    C.say("")
    C.say("THE PLAN")
    total = 0
    if a.skip_blender:
        C.say("  Blender            skipped (--skip-blender)")
    elif blender:
        C.say(f"  Blender            have {bver}: {blender}")
    elif bplan:
        fname, _sha, size = bplan
        total += size
        C.say(f"  Blender            download {fname} ({C.human(size) if size else 'about 400 MB'}) from blender.org")
        C.say(f"                     into {os.path.join(data, 'blender')} (portable, no admin, nothing system-wide)")
    else:
        C.say("  Blender            no official 5.3 build for this machine: install it yourself, then use --blender")
    if a.skip_polyhaven:
        C.say("  Poly Haven         skipped")
    else:
        nm = sum(1 for j in ph_jobs if j[0] == "model")
        nt = sum(1 for j in ph_jobs if j[0] == "texture")
        nh = sum(1 for j in ph_jobs if j[0] == "hdri")
        total += ph_bytes
        what = {"example": "example subset", "outdoor": "outdoor kit"}.get(a.subset, "starter kit + outdoor kit")
        C.say(f"  Poly Haven (CC0)   {what}: {nm} models, {nt} textures, {nh} HDRI = {C.human(ph_bytes)}"
              f"{f'  ({ph_skipped} already here)' if ph_skipped else ''}")
    if a.skip_quaternius:
        C.say("  Quaternius         skipped")
    elif all(have.values()):
        C.say("  Quaternius (CC0)   have UAL1 + UAL2")
    else:
        for k, src in found.items():
            where = "a zip" if isinstance(src, bytes) else (
                "the skill (bundled, no download)" if os.path.dirname(src) == C.BUNDLED_UAL_DIR else src)
            C.say(f"  Quaternius (CC0)   {k}: copy from {where}")
        for k in missing:
            C.say(f"  Quaternius (CC0)   {k}: needs a 2-minute manual download (steps below)")
    C.say("  Genga stage        " + ("skipped" if a.skip_stage else "build genga-stage.blend + one test render"))
    C.say(f"  ffmpeg             {'have ' + ffmpeg if ffmpeg else 'not found: needed for clips and reference measuring (see README)'}")
    C.say(f"  TOTAL DOWNLOAD     {C.human(total)}")
    if missing:
        C.say(quaternius_manual_steps(data, missing))
    if a.dry_run:
        return 0
    nothing = (not bplan or a.skip_blender) and not ph_jobs and not found and (a.skip_stage or
                                                                                 os.path.isfile(os.path.join(data, "genga-stage.blend")))
    if not nothing and not a.yes:
        try:
            if input("Go ahead? [y/N] ").strip().lower() not in ("y", "yes"):
                C.say("Nothing changed.")
                return 1
        except EOFError:
            C.say("No answer (run with --yes to skip the question). Nothing changed.")
            return 1

    os.makedirs(data, exist_ok=True)
    if bplan and not blender and not a.skip_blender:
        C.say("Blender")
        blender = install_blender(data, bplan[0], bplan[1])
        bver = C.blender_version(blender)
    if ph_jobs:
        C.say("Poly Haven")
        got = run_polyhaven(data, ph_jobs)
        C.say(f"  downloaded {C.human(got)}")
    if found:
        C.say("Quaternius")
        run_quaternius(data, found)

    cfg.update({
        "version": 1,
        "data": data,
        "blender": blender or cfg.get("blender"),
        "blender_version": bver or cfg.get("blender_version"),
        "polyhaven": C.ph_dir(data),
        "hdri": C.hdri_path(data) if os.path.isfile(C.hdri_path(data)) else None,
        "ual1": u1 if os.path.isfile(u1) else None,
        "ual2": u2 if os.path.isfile(u2) else None,
        "ffmpeg": ffmpeg,
        "ffprobe": ffprobe,
        "subset": "full" if "full" in (a.subset, cfg.get("subset")) else "example",
        "subsets": sorted(set(cfg.get("subsets") or [cfg.get("subset") or a.subset]) | {a.subset}),
        "hdris": {h: C.hdri_path(data, h) for h in [C.HDRI] + list(C.OUTDOOR_HDRIS)
                  if os.path.isfile(C.hdri_path(data, h))},
        "skill": C.SKILL_DIR,
    })
    C.save_config(data, cfg)
    if a.data and not a.no_pointer and os.path.abspath(data) != os.path.abspath(C.DEFAULT_DATA):
        with open(C.POINTER, "w", encoding="utf-8") as f:
            json.dump({"data": data}, f)

    if not a.skip_stage and cfg.get("blender"):
        C.say("Genga stage")
        out, still = build_stage(cfg["blender"], data)
        cfg["stage"] = out
        C.save_config(data, cfg)
        C.say(f"  {out}")
        C.say(f"  test render: {still}")

    C.say("")
    C.say("Done." if not missing else "Done, except the Quaternius step above. Run setup again after it.")
    py = "py -3" if os.name == "nt" else "python3"
    C.say(f"Check any time with:  {py} {os.path.join(C.SKILL_DIR, 'setup', 'check.py')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
