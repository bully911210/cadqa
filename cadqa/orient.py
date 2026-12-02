"""Print-orientation study (real slicer per orientation) and heuristic warping risk."""
from __future__ import annotations

import os
import numpy as np

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run, log
from . import printability as P, slicer as S
from .validity import merged


def warp_risk_field(mesh, material, printer):
    """HEURISTIC (not a thermal simulation): corners low on the bed and far from the footprint centre lift first.
    Returns per-vertex risk 0..1 and a summary."""
    m = merged(mesh)
    v = m.vertices
    zmin = v[:, 2].min()
    base = v[v[:, 2] <= zmin + 0.05]
    if len(base) < 3:
        return np.zeros(len(v)), {"note": "no bed contact found"}
    c = base[:, :2].mean(axis=0)
    half_diag = np.max(np.linalg.norm(base[:, :2] - c, axis=1)) + 1e-9
    span = 2 * half_diag
    shrink = material.get("shrinkage", 0.003)
    span_factor = np.clip(span / 150.0, 0, 1) * np.clip(shrink / 0.004, 0.3, 1.5)
    radial = np.clip(np.linalg.norm(v[:, :2] - c, axis=1) / half_diag, 0, 1)
    height = np.exp(-(v[:, 2] - zmin) / 4.0)
    risk = np.clip(radial ** 2 * height * span_factor, 0, 1)
    return risk, {"bed_footprint_span_mm": round(float(span), 1), "max_risk": round(float(risk.max()), 3),
                  "method": "HEURISTIC: radial distance from footprint centre x proximity to bed x footprint span x material shrinkage. "
                            "Not a thermal/process simulation.", "vertices": m.vertices, "faces": m.faces}


def run_orientation_study(model, printer, material, spec, outdir, load_vector=None, slicer_path=None):
    exe = S.find_slicer(slicer_path)
    if exe is None or model.mesh is None:
        return not_run("orientation", "Slicer unavailable; orientation study not run.", critical=False)
    os.makedirs(outdir, exist_ok=True)
    policy = (spec or {}).get("supports", {}).get("policy", "allowed")
    thr = (spec or {}).get("supports", {}).get("overhang_threshold_deg") or material.get("overhang_max_deg", 45)
    price = material.get("price_per_kg", None)
    rows = []
    for label, T in P.axis_orientations():
        mm = model.mesh.copy().apply_transform(T)
        mm.apply_translation([0, 0, -mm.bounds[0][2]])
        ext = np.ptp(mm.bounds, axis=0)
        row = {"orientation": label, "height_mm": round(float(ext[2]), 2)}
        bvm = max(printer.get("brim_width", 0), printer.get("skirt_distance", 0) + printer.get("skirts", 0) * printer.get("line_width", 0.45))
        if not P.fits(ext, printer, bvm):
            row.update({"fits": False})
            rows.append(row)
            continue
        mmm = merged(mm)
        _, _, oh_area, bed = P.overhang_stats(mmm, thr)
        path = os.path.join(outdir, f"orient_{len(rows)}.stl")
        mm.export(path)
        res = {}
        for sup in (False, True):
            ini = os.path.join(outdir, f"o{len(rows)}_{int(sup)}.ini")
            S.build_ini(printer, material, ini, supports=sup, overrides=(spec or {}).get("slicer_overrides"))
            gc = os.path.join(outdir, f"o{len(rows)}_{int(sup)}.gcode")
            bv = printer["build_volume"]
            p, _ = S.slice_once(exe, path, ini, gc, (bv["x"] / 2, bv["y"] / 2))
            res[sup] = S.parse_gcode(gc, printer) if p.returncode == 0 and os.path.exists(gc) else {}
            if os.path.exists(gc):
                os.remove(gc)
        use = res[True] if policy == "allowed" else res[False]
        sup_mm = (res[True].get("filament_mm", 0) - res[False].get("filament_mm", 0)) if res[True] and res[False] else None
        model_g = res[False].get("filament_g")
        row.update({"fits": True, "overhang_area_mm2": round(oh_area, 1), "bed_contact_mm2": round(bed, 1),
                    "print_time_s": use.get("time_s"), "print_time": use.get("time_str"),
                    "filament_g": use.get("filament_g"), "support_filament_mm": round(sup_mm, 1) if sup_mm is not None else None,
                    "support_ratio": round(sup_mm / res[False]["filament_mm"], 3) if sup_mm is not None and res[False].get("filament_mm") else None,
                    "layers": use.get("layers")})
        if price and use.get("filament_g"):
            row["material_cost"] = round(use["filament_g"] / 1000 * price, 2)
        if load_vector is not None:
            Fv = T[:3, :3] @ np.asarray(load_vector, float)
            row["load_across_layers_pct"] = round(100 * abs(Fv[2]) / (np.linalg.norm(Fv) + 1e-12), 1)
        risk, info = warp_risk_field(mm, material, printer)
        row["warp_risk_index"] = info.get("max_risk")
        rows.append(row)
    ok = [r for r in rows if r.get("fits") and r.get("print_time_s")]
    t = TestResult("orientation", critical=False)
    if not ok:
        t.add(Check("Orientations sliced", FAIL, "≥1", 0, explanation="No orientation fits and slices."))
        return t.finalize("No viable orientation.")
    tmax = max(r["print_time_s"] for r in ok)
    for r in ok:
        score = 0.35 * (r["print_time_s"] / tmax) + 0.25 * min((r.get("support_ratio") or 0) * 3, 1) \
            + 0.15 * (r.get("warp_risk_index") or 0) + 0.25 * ((r.get("load_across_layers_pct") or 0) / 100)
        if policy == "forbidden" and (r.get("support_ratio") or 0) > 0.002:
            score += 10
        r["score"] = round(score, 3)
    ok.sort(key=lambda r: r["score"])
    cur = model.orientation_label
    best = ok[0]
    st = PASS if best["orientation"] == cur or abs(next((r["score"] for r in ok if r["orientation"] == cur), 99) - best["score"]) < 0.02 else WARNING
    t.add(Check("Selected orientation vs best found", st, best["orientation"], cur, explanation=
                "Score weights: 35% print time, 25% support ratio, 25% load across layers (if load known), 15% warp heuristic. Lower is better.",
                critical=False))
    t.details.update({"rows": rows, "best": best["orientation"], "policy": policy,
                      "cost_note": "Material cost uses material.price_per_kg (an assumption you set)." if price else
                      "No price_per_kg configured; cost not estimated."})
    t.finalize(f"{len(ok)} orientation(s) sliced; best: {best['orientation']}.")
    return t
