"""Shared paths and lists for install.py and check.py. Python 3 standard library only.

Where things live:
  data dir    ~/genga-previs-data  (or $GENGA_PREVIS_DATA, or the path saved in ~/.genga-previs.json)
  config      <data>/config.json   (written by install.py, read by every Blender script)
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POINTER = os.path.join(os.path.expanduser("~"), ".genga-previs.json")
DEFAULT_DATA = os.path.join(os.path.expanduser("~"), "genga-previs-data")
USER_AGENT = "genga-previs"

BLENDER_SERIES = "5.3"
BLENDER_VERSION = "5.3.1"
# Official builds, checked against blender.org's own blender-5.3.1.sha256 file.
BLENDER_BUILDS = {
    ("Windows", "x64"): ("blender-5.3.1-windows-x64.zip",
                         "7545c1e6e505297e8ba63d2cd6939daeba6c90c91946a8f6b7ef741e334b8005"),
    ("Windows", "arm64"): ("blender-5.3.1-windows-arm64.zip",
                           "0519b2b280885396e6a509defa1262b43216243bc89a10c0b6c0c6959a61fbc2"),
    ("Darwin", "arm64"): ("blender-5.3.1-macos-arm64.dmg",
                          "06033f8b57a87dc29cd93ad0046cb9b8aabfdcc7f03414bf31d652670da7288f"),
    ("Linux", "x64"): ("blender-5.3.1-linux-x64.tar.xz",
                       "32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe"),
}
# download.blender.org first; it sometimes answers scripts with a browser check, so the
# official mirrors listed on blender.org/download are tried next. The checksum is pinned above.
BLENDER_BASES = [
    "https://download.blender.org/release/Blender5.3/",
    "https://mirrors.ocf.berkeley.edu/blender/release/Blender5.3/",
    "https://ftp.halifax.rwth-aachen.de/blender/release/Blender5.3/",
    "https://mirror.clarkson.edu/blender/release/Blender5.3/",
]

# ---------------------------------------------------------------- the Poly Haven starter kit (all CC0)
MODELS = [
    # rooms and furniture
    "dining_table", "dining_chair_02", "SchoolDesk_01", "SchoolChair_01", "standing_chalkboard_01",
    "wall_clock", "wooden_bookshelf_worn", "painted_wooden_cabinet",
    # light fittings
    "hanging_industrial_lamp", "mounted_fluorescent_lights",
    # dressing
    "hanging_picture_frame_01", "hanging_picture_frame_02", "wine_bottles_01", "jug_01", "wooden_bowl_01",
    "carved_wooden_plate", "wooden_cutting_board", "wicker_basket_01",
    # food
    "hamburger_buns", "croissant", "food_apple_01",
    # desk things
    "office_notepads", "stationery_supplies",
    # street
    "street_lamp_01", "security_light", "metal_trash_can", "modular_fire_escape", "modular_electricity_poles",
]
TEXTURES = [
    "old_wooden_floor_02", "clay_plaster", "rough_linen", "wood_table_worn", "bamboo_wall", "brick_wall_09",
    "concrete_block_wall", "brushed_concrete", "asphalt_02", "blue_metal_plate", "box_profile_metal_sheet",
]
HDRI = "artist_workshop"
# just what blender/example_scene.py needs
EXAMPLE_MODELS = ["dining_table", "dining_chair_02", "carved_wooden_plate", "wicker_basket_01",
                  "hamburger_buns", "croissant", "jug_01", "wooden_bowl_01", "food_apple_01"]
EXAMPLE_TEXTURES = ["old_wooden_floor_02", "clay_plaster"]

# the outdoor kit (--subset outdoor; also part of the full kit): rocks, dead trees, ground textures and two sky-only
# HDRIs ("puresky": no trees or buildings in the background). blender/example_outdoor.py uses it.
OUTDOOR_MODELS = [
    "boulder_01", "namaqualand_boulder_02", "namaqualand_boulder_04", "rock_moss_set_01", "rock_07",
    "namaqualand_stones_01", "sand_rocks_small_01", "dead_tree_trunk", "dead_tree_trunk_02",
]
OUTDOOR_TEXTURES = [
    "red_laterite_soil_stones", "cracked_red_ground", "rocky_terrain_02", "rocky_gravel", "sparse_grass",
    "cliff_side",
]
OUTDOOR_HDRIS = ["kloofendal_43d_clear_puresky", "qwantani_late_afternoon_puresky"]   # noon sun, low warm sun
SUBSETS = ("full", "example", "outdoor")


def subset_lists(subset):
    """(models, textures, hdris) for an install subset"""
    if subset == "example":
        return EXAMPLE_MODELS, EXAMPLE_TEXTURES, [HDRI]
    if subset == "outdoor":
        return OUTDOOR_MODELS, OUTDOOR_TEXTURES, list(OUTDOOR_HDRIS)
    return MODELS + OUTDOOR_MODELS, TEXTURES + OUTDOOR_TEXTURES, [HDRI] + list(OUTDOOR_HDRIS)

# ---------------------------------------------------------------- Quaternius Universal Animation Library (CC0)
UAL_PAGES = {
    "UAL1": "https://quaternius.itch.io/universal-animation-library",
    "UAL2": "https://quaternius.itch.io/universal-animation-library-2",
}
UAL_ZIPS = {
    "UAL1": "Universal Animation Library[Standard].zip",
    "UAL2": "Universal Animation Library 2[Standard].zip",
}


def data_dir(override=None):
    if override:
        return os.path.abspath(os.path.expanduser(override))
    env = os.environ.get("GENGA_PREVIS_DATA")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    if os.path.isfile(POINTER):
        try:
            with open(POINTER, encoding="utf-8") as f:
                d = json.load(f).get("data")
            if d:
                return d
        except (OSError, ValueError):
            pass
    return DEFAULT_DATA


def load_config(data):
    p = os.path.join(data, "config.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_config(data, cfg):
    os.makedirs(data, exist_ok=True)
    with open(os.path.join(data, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def arch():
    m = platform.machine().lower()
    return "arm64" if m in ("arm64", "aarch64") else "x64"


def blender_version(exe):
    """'5.3.1' or None"""
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"Blender (\d+\.\d+(?:\.\d+)?)", out)
    return m.group(1) if m else None


def blender_candidates(data):
    sysname = platform.system()
    c = []
    if os.environ.get("BLENDER"):
        c.append(os.environ["BLENDER"])
    cfg = load_config(data)
    if cfg.get("blender"):
        c.append(cfg["blender"])
    if sysname == "Windows":
        c += [os.path.join(data, "blender", d, "blender.exe")
              for d in sorted(os.listdir(os.path.join(data, "blender")), reverse=True)] \
            if os.path.isdir(os.path.join(data, "blender")) else []
        for root in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("LOCALAPPDATA", "")):
            c.append(os.path.join(root, "Blender Foundation", f"Blender {BLENDER_SERIES}", "blender.exe"))
    elif sysname == "Darwin":
        c += [os.path.join(data, "blender", "Blender.app", "Contents", "MacOS", "Blender"),
              "/Applications/Blender.app/Contents/MacOS/Blender",
              os.path.expanduser("~/Applications/Blender.app/Contents/MacOS/Blender")]
    else:
        if os.path.isdir(os.path.join(data, "blender")):
            c += [os.path.join(data, "blender", d, "blender")
                  for d in sorted(os.listdir(os.path.join(data, "blender")), reverse=True)]
    w = shutil.which("blender")
    if w:
        c.append(w)
    seen, out = set(), []
    for p in c:
        if p and p not in seen and os.path.isfile(p):
            seen.add(p)
            out.append(p)
    return out


def find_blender(data):
    """(path, version) of the first Blender 5.3.x found, else (None, best_other_version_or_None)"""
    other = None
    for p in blender_candidates(data):
        v = blender_version(p)
        if v and v.startswith(BLENDER_SERIES):
            return p, v
        if v:
            other = (p, v)
    return None, other


def find_ffmpeg():
    return shutil.which("ffmpeg"), shutil.which("ffprobe")


def ph_dir(data):
    return os.path.join(data, "polyhaven")


def model_ok(data, name):
    d = os.path.join(ph_dir(data), name)
    return os.path.isfile(os.path.join(d, f"{name}_1k.gltf"))


def texture_ok(data, name):
    d = os.path.join(ph_dir(data), name)
    return os.path.isdir(d) and any(f.endswith("_diff_1k.jpg") for f in os.listdir(d))


def hdri_path(data, name=None):
    return os.path.join(ph_dir(data), f"{name or HDRI}_2k.hdr")


def ual_paths(data):
    q = os.path.join(data, "quaternius")
    return os.path.join(q, "UAL1_Standard.glb"), os.path.join(q, "UAL2_Standard.glb")


# The two Quaternius files ship inside the skill (CC0, assets/quaternius/), so setup needs no
# download for them. Setup copies them into the data folder; SHA256SUMS guards against a bad clone.
BUNDLED_UAL_DIR = os.path.join(SKILL_DIR, "assets", "quaternius")


def bundled_ual():
    """{'UAL1': path, 'UAL2': path} for the copies shipped in the skill that match SHA256SUMS"""
    import hashlib
    sums = {}
    try:
        with open(os.path.join(BUNDLED_UAL_DIR, "SHA256SUMS"), encoding="utf-8") as f:
            for ln in f:
                parts = ln.split()
                if len(parts) == 2:
                    sums[parts[1].lstrip("*")] = parts[0].lower()
    except OSError:
        return {}
    out = {}
    for key in ("UAL1", "UAL2"):
        name = f"{key}_Standard.glb"
        path = os.path.join(BUNDLED_UAL_DIR, name)
        if not os.path.isfile(path) or name not in sums:
            continue
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() == sums[name]:
            out[key] = path
    return out


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024.0


def say(msg=""):
    print(msg, flush=True)


if __name__ == "__main__":
    sys.exit("This is a helper module. Run install.py or check.py.")
