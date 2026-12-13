"""Genga Previs doctor: what's installed, what's missing, what to run. Changes nothing.

    python3 setup/check.py          human report
    python3 setup/check.py --json   the same as JSON (for Claude)
Exit code 0 when the kit is ready to previs (interiors or the outdoor kit), 1 when something is missing.
Exit 1 is not a crash: it means "read the report and run setup".
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = C.data_dir(a.data)
    cfg = C.load_config(data)

    blender, other = C.find_blender(data)
    if blender or not other:          # find_blender returns (path, version) when found: no "other" then
        other = None
    models = {m: C.model_ok(data, m) for m in C.MODELS}
    textures = {t: C.texture_ok(data, t) for t in C.TEXTURES}
    u1, u2 = C.ual_paths(data)
    ffmpeg, ffprobe = C.find_ffmpeg()
    stage = os.path.join(data, "genga-stage.blend")
    rep = {
        "data": data,
        "config": bool(cfg),
        "blender": blender,
        "blender_version": C.blender_version(blender) if blender else None,
        "blender_other": {"path": other[0], "version": other[1]} if other else None,
        "models_have": sum(models.values()), "models_total": len(models),
        "models_missing": [m for m, ok in models.items() if not ok],
        "textures_have": sum(textures.values()), "textures_total": len(textures),
        "textures_missing": [t for t, ok in textures.items() if not ok],
        "example_ready": all(models[m] for m in C.EXAMPLE_MODELS) and all(textures[t] for t in C.EXAMPLE_TEXTURES),
        "hdri": os.path.isfile(C.hdri_path(data)),
        "outdoor_models_missing": [m for m in C.OUTDOOR_MODELS if not C.model_ok(data, m)],
        "outdoor_textures_missing": [t for t in C.OUTDOOR_TEXTURES if not C.texture_ok(data, t)],
        "outdoor_hdris_missing": [h for h in C.OUTDOOR_HDRIS if not os.path.isfile(C.hdri_path(data, h))],
        "ual1": os.path.isfile(u1), "ual2": os.path.isfile(u2),
        "ual_bundled": sorted(C.bundled_ual()),
        "stage": os.path.isfile(stage),
        "ffmpeg": ffmpeg, "ffprobe": ffprobe,
    }
    rig = rep["blender"] and rep["ual1"] and rep["ual2"]
    rep["outdoor_ready"] = bool(not rep["outdoor_models_missing"] and not rep["outdoor_textures_missing"]
                                and not rep["outdoor_hdris_missing"])
    rep["interior_ready"] = bool(rep["example_ready"] and rep["hdri"])
    core = rig and (rep["interior_ready"] or rep["outdoor_ready"])
    rep["ready"] = bool(core)
    rep["full_kit"] = bool(core and rep["interior_ready"] and rep["outdoor_ready"] and not rep["models_missing"]
                           and not rep["textures_missing"])
    rep["exit_code_meaning"] = "0 = ready to previs; 1 = something is missing (not a crash): read this JSON"

    if a.json:
        print(json.dumps(rep, indent=2))
        return 0 if core else 1

    def line(ok, label, detail=""):
        print(f"  {'OK ' if ok else '-- '} {label:<22}{detail}")

    print("Genga Previs check")
    print(f"  data folder: {data}{'' if cfg else '  (no config.json yet: run setup/install.py)'}")
    line(bool(blender), "Blender 5.3", f"{rep['blender_version']}  {blender}" if blender else
         (f"found {other[1]} at {other[0]}, need {C.BLENDER_SERIES}" if other else "not found"))
    line(rep["ual1"] and rep["ual2"], "Quaternius UAL1+UAL2",
         "rig + animation library" if rep["ual1"] and rep["ual2"] else
         f"missing {'UAL1 ' if not rep['ual1'] else ''}{'UAL2' if not rep['ual2'] else ''}" +
         ("  (bundled in the skill: setup copies it)" if len(rep["ual_bundled"]) == 2 else
          "  (the skill's assets/quaternius/ is missing or damaged too: re-clone)"))
    line(rep["models_have"] == rep["models_total"], "Poly Haven models",
         f"{rep['models_have']}/{rep['models_total']}" + ("" if rep["models_have"] == rep["models_total"] else
                                                          f"  (example scene {'ready' if rep['example_ready'] else 'NOT ready'})"))
    line(rep["textures_have"] == rep["textures_total"], "Poly Haven textures", f"{rep['textures_have']}/{rep['textures_total']}")
    line(rep["hdri"], "HDRI (interiors)", C.hdri_path(data) if rep["hdri"] else "missing")
    line(rep["outdoor_ready"], "Outdoor kit", "rocks, trees, ground, sky HDRIs" if rep["outdoor_ready"] else
         "not installed (setup/install.py --subset outdoor)")
    line(rep["stage"], "Genga stage", stage if rep["stage"] else "not built")
    line(bool(ffmpeg and ffprobe), "ffmpeg + ffprobe", ffmpeg or "not found (needed for clips and measuring references)")
    print()
    if rep["full_kit"] and rep["stage"] and ffmpeg:
        print("Everything is here.")
    elif core:
        print("Ready to previs." + ("" if rep["full_kit"] else
                                    " Run setup/install.py (no --subset) for the full Poly Haven starter kit."))
    else:
        print("Not ready yet. Run:  python3 setup/install.py")
    return 0 if core else 1


if __name__ == "__main__":
    sys.exit(main())
