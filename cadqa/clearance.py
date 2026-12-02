"""PART 6: clearance, fit and collision / motion testing for multi-part assemblies."""
from __future__ import annotations

import math
import os
import numpy as np
import trimesh

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run, to_mm, log
from . import model as M


def _transform(spec_t):
    T = np.eye(4)
    if not spec_t:
        return T
    if "rotate" in spec_t:
        ax, deg = spec_t["rotate"]["axis"], spec_t["rotate"]["deg"]
        origin = spec_t["rotate"].get("origin", [0, 0, 0])
        T = trimesh.transformations.rotation_matrix(math.radians(deg), ax, origin) @ T
    if "translate" in spec_t:
        T = trimesh.transformations.translation_matrix(spec_t["translate"]) @ T
    return T


def _manifold(mesh):
    import manifold3d as mf
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32), tri_verts=np.asarray(mesh.faces, np.uint32)))


def _overlap(ma, mb):
    return float((ma ^ mb).volume())


def run_clearance(asm, printer, material, base_dir, outdir, tol=0.01):
    """asm: assembly spec dict (see schemas/assembly.schema.json)."""
    if not asm:
        return not_run("clearance", "No assembly / fit specification supplied (single part).", critical=False)
    t = TestResult("clearance")
    os.makedirs(outdir, exist_ok=True)
    parts = {}
    for p in asm["parts"]:
        path = p["model"] if os.path.isabs(p["model"]) else os.path.join(base_dir, p["model"])
        md = M.load_model(path, params=p.get("params"), name=p["name"])
        T = _transform(p.get("transform"))
        if md.has_cad:
            md.solid = M.transform_solid(md.solid, T)
            md.export_mesh(os.path.join(outdir, f"asm_{p['name']}.stl"), tolerance=0.005)
        else:
            md.mesh.apply_transform(T)
        parts[p["name"]] = md
    cal = printer.get("calibration", {}) or {}
    hole_shrink = cal.get("xy_hole_shrink_mm")
    outer_grow = cal.get("xy_outer_growth_mm")
    shrink = material.get("shrinkage", 0.0)
    calibrated = hole_shrink is not None and outer_grow is not None
    unit = asm.get("units", "mm")
    fits = []
    for f in asm.get("fits", []):
        fid = f["id"]
        hp, sp = parts[f["hole"]["part"]], parts[f["shaft"]["part"]]
        ax = f.get("axis", [0, 0, 1])
        hnear = to_mm(f["hole"]["near"], unit)
        snear = to_mm(f["shaft"]["near"], unit)
        hh = f["hole"].get("diameter_hint")
        sh = f["shaft"].get("diameter_hint")
        hg = M.find_cylinder(hp.solid, hnear, ax, want_hole=True, radius_hint=hh / 2 * 4 if hh else None) if hp.has_cad else None
        sg = M.find_cylinder(sp.solid, snear, ax, want_hole=False, radius_hint=sh / 2 * 4 if sh else None) if sp.has_cad else None
        if hh and hg is not None:
            hg = M.find_cylinder(hp.solid, hnear, ax, want_hole=True, radius_hint=hh / 2)
        if sh and sg is not None:
            sg = M.find_cylinder(sp.solid, snear, ax, want_hole=False, radius_hint=sh / 2)
        if hg is None or sg is None:
            t.add(Check(f"{fid} mating features", FAIL, "hole + shaft cylinders", None,
                        explanation="Could not find the internal (hole) and external (shaft) cylinders; CAD solids needed."))
            continue
        Dh, Ds = 2 * hg["radius"], 2 * sg["radius"]
        nominal = Dh - Ds
        if calibrated:
            eff = (Dh * (1 - shrink) - hole_shrink) - (Ds * (1 - shrink) + outer_grow)
        else:
            eff = None
        cmin, cmax = to_mm(f.get("min_clearance"), unit), to_mm(f.get("max_clearance"), unit)
        ftype = f.get("fit_type", "clearance")
        val = eff if eff is not None else nominal
        ok = (cmin is None or val >= cmin - 1e-9) and (cmax is None or val <= cmax + 1e-9)
        if ftype == "clearance" and val <= 0:
            ok = False
        if ftype == "interference" and val >= 0:
            ok = False
        if ftype == "transition" and not ((cmin or -1e9) <= val <= (cmax or 1e9)):
            ok = False
        axis_off = M.line_distance(hg["axis_point"], hg["axis"], sg["axis_point"])
        st = PASS if ok else FAIL
        if ok and not calibrated:
            st = WARNING
        t.add(Check(f"{fid} {ftype} fit (diametral)", st, f"{cmin}..{cmax} mm", round(val, 4), f"{cmin}..{cmax}", None,
                    hg["centre"].tolist(),
                    f"Hole Ø{Dh:.3f} − shaft Ø{Ds:.3f} = nominal {nominal:.3f} mm."
                    + (f" Printer-compensated effective {eff:.3f} mm (hole shrink {hole_shrink}, outer growth {outer_grow}, shrinkage {shrink})."
                       if calibrated else " No printer calibration data: fit cannot be reliably determined for the printed parts.")))
        t.add(Check(f"{fid} coaxial alignment", PASS if axis_off <= f.get("max_axis_offset", 0.05) else FAIL, f"≤{f.get('max_axis_offset', 0.05)}",
                    round(axis_off, 4), explanation="Distance between hole and shaft axes in the assembled position."))
        fits.append({"id": fid, "hole_d": Dh, "shaft_d": Ds, "nominal_clearance": nominal, "effective_clearance": eff})
    # static collisions
    allowed = {tuple(sorted(p)) for p in asm.get("allowed_contacts", [])}
    names = list(parts)
    mfs = {}
    for n in names:
        try:
            mfs[n] = _manifold(_merge(parts[n].mesh))
        except Exception as e:
            log.warning(f"manifold build failed for {n}: {e}")
    vol_tol = asm.get("collision_volume_tol_mm3", tol)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            if (a, b) in allowed or (b, a) in allowed or a not in mfs or b not in mfs:
                continue
            v = _overlap(mfs[a], mfs[b])
            t.add(Check(f"No collision {a} / {b}", PASS if v <= vol_tol else FAIL, f"≤{vol_tol} mm³ overlap", round(v, 4),
                        explanation="Boolean intersection volume of the assembled parts (manifold3d)."))
    # motion sweeps
    for mv in asm.get("motion", []):
        name = mv["part"]
        base = parts[name].mesh
        others = [n for n in names if n != name and n in mfs and tuple(sorted((n, name))) not in allowed]
        lo, hi = mv["range"]
        steps = mv.get("steps", 24)
        worst = (0.0, None)
        for k in range(steps + 1):
            s = lo + (hi - lo) * k / steps
            if mv["type"] == "rotate":
                T = trimesh.transformations.rotation_matrix(math.radians(s), mv["axis"], mv.get("origin", [0, 0, 0]))
            else:
                T = trimesh.transformations.translation_matrix(np.asarray(M._unit(mv["axis"])) * s)
            mm = _manifold(_merge(base.copy().apply_transform(T)))
            for o in others:
                v = _overlap(mm, mfs[o])
                if v > worst[0]:
                    worst = (v, s)
        st = PASS if worst[0] <= vol_tol else FAIL
        t.add(Check(f"Motion {name} {mv['type']} {lo}..{hi}", st, f"≤{vol_tol} mm³ overlap through range", round(worst[0], 4),
                    None, None, None, f"Swept in {steps} steps." + (f" Worst collision at {worst[1]}." if worst[1] is not None else "")))
    t.details.update({"fits": fits, "calibrated": calibrated, "parts": names})
    t.finalize(f"{len(fits)} fit(s), {len(names)} part(s) checked.")
    return t


def _merge(mesh):
    m = trimesh.Trimesh(mesh.vertices.copy(), mesh.faces.copy(), process=False)
    m.merge_vertices()
    return m
