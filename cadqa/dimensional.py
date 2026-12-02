"""PART 1 + PART 5: dimensional accuracy and hole/opening accuracy, measured from CAD features."""
from __future__ import annotations

import math
import numpy as np

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, compare, to_mm, not_run
from . import model as M


def _tol(d, unit):
    """Return (minus, plus) tolerance in mm. Accepts tol (symmetric), tol_minus/tol_plus, or [minus, plus]."""
    if "tol_minus" in d or "tol_plus" in d:
        return to_mm(abs(d.get("tol_minus", 0)), unit), to_mm(abs(d.get("tol_plus", 0)), unit)
    t = d.get("tol")
    if isinstance(t, (list, tuple)):
        return to_mm(abs(t[0]), unit), to_mm(abs(t[1]), unit)
    if t is None:
        return None
    t = to_mm(abs(t), unit)
    return t, t


def _sel_point(d, key, unit):
    return np.asarray(to_mm(d[key], unit), float)


def measure(model, d, spec_unit, holes_cache, mesh_tools=None):
    """Measure one dimension entry from the CAD model. Returns (value_mm, location, note)."""
    unit = d.get("unit", spec_unit)
    t = d["type"]
    s = model.solid
    if t == "bbox":
        lo, hi = M.bbox(s)
        i = "xyz".index(d["axis"].lower())
        return float(hi[i] - lo[i]), {"axis": d["axis"], "min": float(lo[i]), "max": float(hi[i])}, ""
    if t == "face_distance":
        a = M.find_plane(s, d["face_a"]["normal"], _sel_point(d["face_a"], "near", unit))
        b = M.find_plane(s, d["face_b"]["normal"], _sel_point(d["face_b"], "near", unit))
        if a is None or b is None:
            return None, None, "Selected planar face not found"
        if abs(abs(np.dot(a["normal"], b["normal"])) - 1) > 1e-3:
            return None, None, "Selected faces are not parallel; use type 'angle'"
        val = abs(float(np.dot(b["centre"] - a["centre"], a["normal"])))
        return val, {"face_a_centre": a["centre"].tolist(), "face_b_centre": b["centre"].tolist()}, ""
    if t == "hole_distance":
        ha, hb = holes_cache.get(d["hole_a"]), holes_cache.get(d["hole_b"])
        if ha is None or hb is None:
            return None, None, "Referenced hole not found (define it under 'holes')"
        ax = ha["axis"]
        v = hb["centre"] - ha["centre"]
        v = v - np.dot(v, ax) * ax
        return float(np.linalg.norm(v)), {"hole_a": ha["centre"].tolist(), "hole_b": hb["centre"].tolist()}, ""
    if t == "angle":
        a = M.find_plane(s, d["face_a"]["normal"], _sel_point(d["face_a"], "near", unit))
        b = M.find_plane(s, d["face_b"]["normal"], _sel_point(d["face_b"], "near", unit))
        if a is None or b is None:
            return None, None, "Selected planar face not found"
        cosang = float(np.clip(np.dot(a["normal"], b["normal"]), -1, 1))
        ang = math.degrees(math.acos(cosang))
        if d.get("convention", "between_faces") == "between_faces":
            ang = 180.0 - ang   # interior angle between the two faces
        return ang, {"face_a_centre": a["centre"].tolist(), "face_b_centre": b["centre"].tolist()}, "degrees"
    if t == "radius":
        near = _sel_point(d, "near", unit)
        best, bd = None, 1e18
        for c in M.cylinders(s):
            dist = abs(M.line_distance(c["axis_point"], c["axis"], near) - c["radius"])
            if dist < bd:
                best, bd = c, dist
        if best is None or bd > 1.0:
            return None, None, "No cylindrical/fillet face near the given point"
        return float(best["radius"]), {"axis_point": best["axis_point"].tolist()}, ""
    if t == "wall_thickness":
        if mesh_tools is None:
            return None, None, "Mesh not available"
        p = _sel_point(d, "point", unit)
        dirn = M._unit(d["direction"])
        val = mesh_tools(p, dirn)
        return val, {"point": p.tolist(), "direction": dirn.tolist()}, ""
    if t == "volume":
        return float(s.Volume()), None, "mm^3"
    raise ValueError(f"Unknown dimension type '{t}'")


def ray_thickness(mesh):
    """Return a function measuring thickness by casting a ray from p (just outside) along dir through the solid."""
    def fn(p, dirn):
        start = p - dirn * 1e-3
        locs, idx_ray, idx_tri = mesh.ray.intersects_location([start], [dirn], multiple_hits=True)
        if len(locs) == 0:
            return None
        ts = np.sort((locs - start) @ dirn)
        ts = ts[ts > -1e-6]
        if len(ts) < 2:
            return None
        return float(ts[1] - ts[0])
    return fn


def measure_holes(model, spec, unit):
    """Locate and measure each specified hole. Returns (checks, cache, details)."""
    checks, cache, details = [], {}, []
    for h in spec.get("holes", []):
        hu = h.get("unit", unit)
        hid = h["id"]
        crit = h.get("critical", True)
        pos = np.asarray(to_mm(h["position"], hu), float)
        axis = M._unit(h.get("axis", [0, 0, 1]))
        dia = to_mm(h["diameter"], hu)
        tol_d = _tol({"tol": h.get("tol_diameter", h.get("tol", 0.1))}, hu)
        tol_p = to_mm(h.get("tol_position", 0.1), hu)
        g = M.find_cylinder(model.solid, pos, axis, want_hole=True, radius_hint=dia / 2) if model.has_cad else None
        rec = {"id": hid, "requested_diameter": dia, "found": g is not None}
        if g is None:
            checks.append(Check(f"{hid} diameter", FAIL if crit else WARNING, dia, None, tol_d, None, pos.tolist(),
                                "No cylindrical hole with this orientation exists in the CAD model.", crit))
            details.append(rec)
            continue
        cache[hid] = g
        actual_d = 2 * g["radius"]
        checks.append(compare(f"{hid} diameter", dia, actual_d, *tol_d, critical=crit, location=g["centre"].tolist(),
                              explanation="Measured from the CAD cylinder radius (exact, no tessellation)."))
        pc = Check(f"{hid} position", PASS if g["position_error"] <= tol_p + 1e-9 else (FAIL if crit else WARNING),
                   pos.tolist(), g["centre"].tolist(), f"≤{tol_p} radial", g["position_error"], g["centre"].tolist(),
                   "Perpendicular distance from the specified centre to the hole axis.", crit)
        if g["position_error"] > max(3 * tol_p, dia):
            pc.explanation += " The nearest matching hole is far from the specified location: the hole is probably missing or misplaced."
        checks.append(pc)
        rec.update({"actual_diameter": actual_d, "centre": g["centre"].tolist(), "axis": g["axis"].tolist(),
                    "position_error": g["position_error"], "cad_depth": g["depth"]})
        # depth
        if "depth" in h:
            if h["depth"] == "through":
                rec["depth_requested"] = "through"
            else:
                dreq = to_mm(h["depth"], hu)
                tdep = to_mm(h.get("tol_depth", 0.2), hu)
                checks.append(compare(f"{hid} depth", dreq, g["depth"], tdep, tdep, critical=crit,
                                      location=g["centre"].tolist(), explanation="Axial length of the cylindrical wall."))
        details.append(rec)
    return checks, cache, details


def hole_obstruction(model, spec, cache, unit):
    """Ray-cast down each hole centre line on the exported mesh: through holes must be clear, blind holes must not be sealed."""
    checks = []
    mesh = model.mesh
    if mesh is None:
        return checks
    lo, hi = mesh.bounds
    span = float(np.linalg.norm(hi - lo)) + 10
    for h in spec.get("holes", []):
        g = cache.get(h["id"])
        if g is None:
            continue
        crit = h.get("critical", True)
        ax = g["axis"]
        c = g["centre"]
        # cast from far outside along +axis and -axis through the axis line
        origin = c - ax * span
        locs, _, _ = mesh.ray.intersects_location([origin], [ax], multiple_hits=True)
        ts = np.sort((locs - origin) @ ax) - span if len(locs) else np.array([])
        # ts are axial coordinates relative to the hole centre; the hole wall occupies [tmin, tmax] relative to axis_point
        t0 = float(np.dot(g["axis_point"] - c, ax))
        wall_lo, wall_hi = t0 + g["tmin"], t0 + g["tmax"]
        inside = ts[(ts > wall_lo + 1e-3) & (ts < wall_hi - 1e-3)]
        if h.get("depth") == "through":
            ok = len(ts) == 0
            checks.append(Check(f"{h['id']} clear through", PASS if ok else (FAIL if crit else WARNING), "unobstructed",
                                f"{len(ts)} surface crossing(s) on centre line", None, None,
                                c.tolist(), "Ray cast along the hole axis on the exported mesh." +
                                ("" if ok else f" Obstruction at axial offsets {np.round(ts, 3).tolist()} mm."), crit))
        else:
            ok = len(inside) == 0
            checks.append(Check(f"{h['id']} not obstructed inside bore", PASS if ok else (FAIL if crit else WARNING),
                                "open bore", f"{len(inside)} crossing(s) inside the bore", None, None, c.tolist(),
                                "Ray cast along the hole axis; crossings inside the bore length indicate a skin or sealed hole.", crit))
    return checks


def run_holes(model, spec):
    unit = spec.get("units", "mm")
    if not spec.get("holes"):
        return not_run("holes", "No holes or openings specified."), {}
    if not model.has_cad:
        return run_holes_mesh(model, spec), {}
    t = TestResult("holes")
    checks, cache, details = measure_holes(model, spec, unit)
    for c in checks:
        t.add(c)
    for c in hole_obstruction(model, spec, cache, unit):
        t.add(c)
    t.details["holes"] = details
    t.finalize(f"{len(spec['holes'])} hole(s) measured from CAD cylinders and ray-checked on the mesh.")
    return t, cache


def run_holes_mesh(model, spec):
    """Mesh-only fallback: slice perpendicular to the axis and fit circles; report tessellation uncertainty."""
    unit = spec.get("units", "mm")
    t = TestResult("holes")
    mesh = model.mesh
    for h in spec.get("holes", []):
        hu = h.get("unit", unit)
        crit = h.get("critical", True)
        pos = np.asarray(to_mm(h["position"], hu), float)
        ax = M._unit(h.get("axis", [0, 0, 1]))
        dia = to_mm(h["diameter"], hu)
        tol_d = _tol({"tol": h.get("tol_diameter", 0.1)}, hu)
        tol_p = to_mm(h.get("tol_position", 0.1), hu)
        # scan sections along the axis; keep the loop nearest the specified centre
        proj = mesh.vertices @ ax
        base = pos - np.dot(pos, ax) * ax
        best, levels = None, []
        for s in np.linspace(proj.min(), proj.max(), 41)[1:-1]:
            sec = mesh.section(plane_origin=base + ax * s, plane_normal=ax)
            if sec is None:
                continue
            for ent in sec.discrete:
                pts = np.asarray(ent)
                if len(pts) < 6:
                    continue
                cen = pts[:-1].mean(axis=0) if np.allclose(pts[0], pts[-1]) else pts.mean(axis=0)
                rr = np.linalg.norm(pts - cen, axis=1)
                perp = (cen - pos) - np.dot(cen - pos, ax) * ax
                e = np.linalg.norm(perp)
                if e < max(dia, 2) and abs(2 * rr.mean() - dia) < 0.5 * dia:
                    levels.append(s)
                    if best is None or e < best[1]:
                        best = (2 * rr.mean(), e, cen, rr.max() - rr.min(), len(pts) - 1)
        if best is None:
            t.add(Check(f"{h['id']} diameter", FAIL if crit else WARNING, dia, None, tol_d, None, pos.tolist(),
                        "No closed loop found near the hole position in a mesh cross-section.", crit))
            continue
        d_fit, e, cen, ripple, n = best
        chord = (dia / 2) * (1 - math.cos(math.pi / max(n, 3)))
        c = compare(f"{h['id']} diameter (mesh)", dia, d_fit, *tol_d, critical=crit, location=cen.tolist(),
                    explanation=f"Fitted to a {n}-segment polygon. Tessellation chord error ≈{chord:.4f} mm; mesh-based, not CAD-exact.")
        if c.status == PASS and chord > 0.25 * min(tol_d):
            c.status = WARNING
            c.explanation += " Tessellation error is a large share of the tolerance; re-export finer or supply the STEP."
        t.add(c)
        t.add(Check(f"{h['id']} position (mesh)", PASS if e <= tol_p else (FAIL if crit else WARNING), pos.tolist(),
                    cen.tolist(), f"≤{tol_p}", e, cen.tolist(), "Centroid of the section loop.", crit))
    t.details["note"] = "Mesh-only input: no CAD cylinders available; depths not measured."
    t.finalize("Holes measured from mesh cross-sections (approximate).")
    return t


def run_dimensional(model, spec, holes_cache):
    unit = spec.get("units", "mm")
    dims = spec.get("dimensions", [])
    t = TestResult("dimensional")
    if not dims:
        return not_run("dimensional", "No dimensional specification supplied; dimensions are never invented.")
    if not model.has_cad:
        t.add(Check("CAD solid available", WARNING, "CAD solid", "mesh only", None, None, None,
                    "Mesh-only input: only bbox dimensions measured from the mesh; feature dimensions need the STEP/CadQuery source.", False))
    mt = ray_thickness(model.mesh) if model.mesh is not None else None
    feature_types = 0
    for d in dims:
        did = d.get("id", d.get("name", "?"))
        du = d.get("unit", unit)
        crit = d.get("critical", True)
        src = d.get("source", "specified")
        nominal = d.get("nominal")
        label = f"{did} {d.get('name', d['type'])}"
        if d["type"] != "bbox":
            feature_types += 1
        if nominal is None:
            t.add(Check(label, NOT_RUN, None, None, None, None, None,
                        "Nominal value missing from the specification. Not invented; supply it to test this feature.", crit))
            continue
        nom = nominal if d["type"] == "angle" else to_mm(nominal, du)
        tol = _tol(d, du) if d["type"] != "angle" else ((abs(d.get("tol", 0.5)),) * 2)
        if tol is None:
            tol = tuple(spec.get("default_tolerance", [0.1, 0.1]))
        if not model.has_cad and d["type"] != "bbox":
            t.add(Check(label, NOT_RUN, nom, None, None, None, None, "Needs the CAD solid.", crit))
            continue
        try:
            if model.has_cad:
                val, loc, note = measure(model, d, unit, holes_cache, mt)
            else:
                lo, hi = model.mesh.bounds
                i = "xyz".index(d["axis"].lower())
                val, loc, note = float(hi[i] - lo[i]), None, "mesh bbox"
        except Exception as e:  # measurement crash is a real failure, reported not hidden
            val, loc, note = None, None, f"Measurement error: {e}"
        c = compare(label, nom, val, *tol, critical=crit, location=loc, explanation=note)
        if src == "inferred":
            c.explanation = (c.explanation + " Dimension was INFERRED from the drawing, not specified.").strip()
            if c.status == PASS:
                c.status = WARNING
                c.critical = False
        elif src == "ambiguous":
            c.explanation = (c.explanation + " AMBIGUOUS in the source; needs clarification before sign-off.").strip()
            c.status = WARNING if c.status != FAIL else FAIL
        t.add(c)
    if feature_types == 0 and not spec.get("holes"):
        t.add(Check("Feature-level coverage", WARNING, "critical features tested", "bounding box only", None, None, None,
                    "Only overall bounding-box dimensions are specified. A correct bounding box does not prove the part is right.", False))
    t.finalize(f"{len(dims)} dimension(s) checked against the CAD model.")
    return t
