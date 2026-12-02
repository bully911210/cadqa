"""PART 9: real slicer validation through the PrusaSlicer CLI (OrcaSlicer-compatible hook)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import numpy as np

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run, log

CANDIDATES = [
    "prusa-slicer", "prusa-slicer-console", "PrusaSlicer", "prusaslicer",
    r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe",
    "/Applications/PrusaSlicer.app/Contents/MacOS/PrusaSlicer",
]


def find_slicer(explicit=None):
    for c in ([explicit] if explicit else []) + CANDIDATES:
        if not c:
            continue
        p = shutil.which(c) or (c if os.path.isfile(c) else None)
        if p:
            return p
    return None


def build_ini(printer, material, path, supports=False, overrides=None):
    bv = printer["build_volume"]
    lw = printer.get("line_width", 0.45)
    cfg = {
        "bed_shape": f"0x0,{bv['x']}x0,{bv['x']}x{bv['y']},0x{bv['y']}",
        "max_print_height": bv["z"],
        "nozzle_diameter": printer["nozzle_diameter"],
        "layer_height": printer.get("layer_height", 0.2),
        "first_layer_height": printer.get("first_layer_height", 0.2),
        "perimeters": printer.get("perimeters", 2),
        "top_solid_layers": printer.get("top_solid_layers", 4),
        "bottom_solid_layers": printer.get("bottom_solid_layers", 3),
        "fill_density": printer.get("infill_density", "15%"),
        "extrusion_width": lw, "perimeter_extrusion_width": lw, "external_perimeter_extrusion_width": lw,
        "infill_extrusion_width": lw, "solid_infill_extrusion_width": lw, "top_infill_extrusion_width": lw,
        "first_layer_extrusion_width": lw,
        "support_material": 1 if supports else 0,
        "support_material_auto": 1,
        "support_material_threshold": int(90 - material.get("overhang_max_deg", 45)) if supports else 0,
        "brim_width": printer.get("brim_width", 0),
        "skirts": printer.get("skirts", 1),
        "skirt_distance": printer.get("skirt_distance", 3),
        "filament_diameter": material.get("filament_diameter", 1.75),
        "filament_density": material.get("density_g_cm3", 1.24),
        "filament_type": material.get("type", "PLA"),
        "temperature": material.get("nozzle_temp", 210),
        "first_layer_temperature": material.get("nozzle_temp", 210),
        "bed_temperature": material.get("bed_temp", 60),
        "first_layer_bed_temperature": material.get("bed_temp", 60),
        "gcode_flavor": printer.get("slicer", {}).get("gcode_flavor", "marlin2"),
        "gcode_comments": 0,
    }
    cfg.update(overrides or {})
    if str(cfg.get("fill_density", "")).strip() in ("100%", "100", "1") and "fill_pattern" not in (overrides or {}):
        cfg["fill_pattern"] = "rectilinear"   # PrusaSlicer refuses 100% with most sparse patterns
    with open(path, "w") as f:
        for k, v in cfg.items():
            f.write(f"{k} = {v}\n")
    return cfg


def parse_time(s):
    secs = 0
    for num, unit in re.findall(r"(\d+)\s*([dhms])", s):
        secs += int(num) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[unit]
    return secs


def parse_gcode(path, printer):
    stats = {"layers": 0, "extrusion_moves": 0, "travel_moves": 0}
    xs, ys, zmax = [], [], 0.0
    x = y = 0.0
    with open(path, "r", errors="ignore") as f:
        for line in f:
            if line.startswith(";"):
                if line.startswith(";LAYER_CHANGE"):
                    stats["layers"] += 1
                elif "estimated printing time (normal mode)" in line:
                    stats["time_str"] = line.split("=", 1)[1].strip()
                    stats["time_s"] = parse_time(stats["time_str"])
                elif line.startswith("; filament used [mm]"):
                    stats["filament_mm"] = float(line.split("=")[1])
                elif line.startswith("; filament used [cm3]"):
                    stats["filament_cm3"] = float(line.split("=")[1])
                elif line.startswith("; filament used [g]"):
                    stats["filament_g"] = float(line.split("=")[1])
                elif line.startswith("; total layers count"):
                    stats["layers_declared"] = int(line.split("=")[1])
                continue
            if line.startswith("G1") or line.startswith("G0"):
                parts = line.split(";")[0].split()
                e = None
                for p in parts[1:]:
                    if p[0] == "X":
                        x = float(p[1:])
                    elif p[0] == "Y":
                        y = float(p[1:])
                    elif p[0] == "Z":
                        zmax = max(zmax, float(p[1:]))
                    elif p[0] == "E":
                        e = float(p[1:])
                if e is not None and e > 0 and ("X" in line or "Y" in line):
                    stats["extrusion_moves"] += 1
                    xs.append(x)
                    ys.append(y)
                elif "X" in line or "Y" in line:
                    stats["travel_moves"] += 1
    if xs:
        stats["extrusion_xy_range"] = [min(xs), max(xs), min(ys), max(ys)]
    stats["max_z"] = zmax
    return stats


def slice_once(exe, model_path, ini, out_gcode, center):
    cmd = [exe, "--export-gcode", "--load", ini, "--center", f"{center[0]},{center[1]}", "-o", out_gcode, model_path]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    return p, cmd


def info(exe, model_path):
    try:
        p = subprocess.run([exe, "--info", model_path], capture_output=True, text=True, timeout=300)
        d = {}
        for line in p.stdout.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip()
        return d
    except Exception as e:
        return {"error": str(e)}


WARN_PATTERNS = [r"support", r"empty", r"outside", r"manifold", r"repaired", r"error", r"warning", r"stability", r"adhesion",
                 r"floating", r"collision"]


def run_slicer(model, printer, material, spec, outdir, slicer_path=None, extra_ini=None):
    exe = find_slicer(slicer_path)
    if exe is None:
        return not_run("slicer", "No slicer CLI found (install PrusaSlicer; on Windows use prusa-slicer-console.exe). "
                                 "Slicing was NOT simulated."), None
    if not model.mesh_path:
        return not_run("slicer", "No exported mesh to slice."), None
    os.makedirs(outdir, exist_ok=True)
    # export the oriented mesh so the slicer sees the chosen print orientation
    sl_path = os.path.join(outdir, f"{model.name}_print_oriented.stl")
    om = model.oriented_mesh()
    om.apply_translation([0, 0, -om.bounds[0][2]])
    om.export(sl_path)
    bv = printer["build_volume"]
    center = (bv["x"] / 2, bv["y"] / 2)
    policy = (spec or {}).get("supports", {}).get("policy", "allowed")
    t = TestResult("slicer")
    results = {}
    for mode in ("no_supports", "with_supports"):
        ini = os.path.join(outdir, f"slicer_{mode}.ini")
        build_ini(printer, material, ini, supports=(mode == "with_supports"), overrides=(spec or {}).get("slicer_overrides"))
        if extra_ini:
            # user-exported profile wins: append its lines last
            with open(ini, "a") as f, open(extra_ini) as g:
                f.write(g.read())
        gc = os.path.join(outdir, f"{model.name}_{mode}.gcode")
        if os.path.exists(gc):
            os.remove(gc)
        p, cmd = slice_once(exe, sl_path, ini, gc, center)
        out = (p.stdout or "") + "\n" + (p.stderr or "")
        msgs = sorted({ln.strip() for ln in out.splitlines() if any(re.search(w, ln, re.I) for w in WARN_PATTERNS)
                       and not re.match(r"^\d+ =>", ln.strip())})
        res = {"returncode": p.returncode, "cmd": " ".join(cmd), "messages": msgs[:30], "log_tail": out.strip().splitlines()[-15:]}
        if p.returncode == 0 and os.path.exists(gc) and os.path.getsize(gc) > 0:
            res.update(parse_gcode(gc, printer))
            res["gcode"] = gc
        results[mode] = res
    primary = results["with_supports" if policy == "allowed" and _needs_support(results) else "no_supports"]
    ns, ws = results["no_supports"], results["with_supports"]
    ok = primary.get("returncode") == 0 and primary.get("extrusion_moves", 0) > 0
    t.add(Check("Slicing completed", PASS if ok else FAIL, "exit 0 + G-code", f"exit {primary.get('returncode')}",
                explanation="; ".join(primary.get("messages", [])[:5]) or "PrusaSlicer CLI executed for real."))
    if ok:
        layers = ns.get("layers", primary.get("layers", 0))
        exp = int(round(np.ptp(om.bounds[:, 2]) / printer.get("layer_height", 0.2)))
        t.add(Check("G-code contains print moves", PASS if primary["extrusion_moves"] > 50 else FAIL, ">50 extrusion moves",
                    primary["extrusion_moves"], explanation="Empty or near-empty G-code means nothing printable was generated."))
        t.add(Check("Layer count plausible", PASS if abs(layers - exp) <= max(3, 0.05 * exp) else WARNING, f"≈{exp}", layers,
                    explanation="Expected ≈ part height / layer height (model-only slice; support runs may add interleaved support layers).", critical=False))
        xr = primary.get("extrusion_xy_range")
        if xr:
            inside = xr[0] >= -0.01 and xr[2] >= -0.01 and xr[1] <= bv["x"] + 0.01 and xr[3] <= bv["y"] + 0.01
            t.add(Check("Toolpaths inside bed", PASS if inside else FAIL, f"0..{bv['x']} x 0..{bv['y']}", [round(v, 2) for v in xr]))
            t.add(Check("Toolpath height within Z", PASS if primary.get("max_z", 0) <= bv["z"] + 0.01 else FAIL, f"≤{bv['z']}",
                        primary.get("max_z")))
    # supports
    if ns.get("filament_mm") is not None and ws.get("filament_mm") is not None:
        extra = ws["filament_mm"] - ns["filament_mm"]
        extra_cm3 = (ws.get("filament_cm3", 0) - ns.get("filament_cm3", 0))
        needs = extra > 1.0
        st = PASS if not needs else (FAIL if policy == "forbidden" else WARNING)
        t.add(Check("Support material required (slicer)", st, f"supports {policy}",
                    f"{extra:.1f} mm filament ({extra_cm3:.2f} cm³) of support" if needs else "none generated",
                    explanation="Difference between slicing with auto-supports on and off.", critical=(policy == "forbidden")))
        t.details["support_extra_filament_mm"] = round(extra, 2)
        t.details["support_extra_cm3"] = round(extra_cm3, 3)
    warn = [m for m in primary.get("messages", []) if not m.lower().startswith("slicing result exported")]
    if ok and warn:
        t.add(Check("Slicer warnings", WARNING, "none", len(warn), explanation=" | ".join(warn[:6]), critical=False))
    inf = info(exe, sl_path)
    t.details.update({"slicer": exe, "orientation": model.orientation_label, "info": inf,
                      "estimated_time": primary.get("time_str"), "estimated_time_s": primary.get("time_s"),
                      "filament_mm": primary.get("filament_mm"), "filament_cm3": primary.get("filament_cm3"),
                      "filament_g": primary.get("filament_g"), "layers": primary.get("layers"),
                      "objects": inf.get("number_of_parts") or 1, "runs": {k: {kk: vv for kk, vv in v.items() if kk != "log_tail"} for k, v in results.items()},
                      "limitation": "A successful slice does not guarantee a successful physical print."})
    t.artifacts["gcode"] = primary.get("gcode")
    t.finalize(f"PrusaSlicer: {primary.get('time_str', 'n/a')}, {primary.get('filament_g', primary.get('filament_cm3', 'n/a'))} "
               f"{'g' if primary.get('filament_g') else 'cm³'}, {primary.get('layers', 0)} layers.")
    support_est = {"extra_filament_mm": t.details.get("support_extra_filament_mm"), "extra_cm3": t.details.get("support_extra_cm3")}
    return t, support_est


def _needs_support(results):
    a, b = results["no_supports"].get("filament_mm"), results["with_supports"].get("filament_mm")
    return a is not None and b is not None and (b - a) > 1.0
