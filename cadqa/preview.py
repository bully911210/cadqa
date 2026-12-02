"""Spec preview: resolve every selector in a spec against the model WITHOUT running any test.

Catches wrong `near` points, wrong normals, wrong hole sizes and selectors that find nothing in seconds, before a long run.
"""
from __future__ import annotations

import json
import os

import numpy as np

from .core import to_mm, r as rnd
from . import model as M

NEAR_TOL_MM = 1.0        # near point further than this from the chosen face / axis is suspicious
DIA_TOL_FRAC = 0.20      # found diameter differing from the specified one by more than this is suspicious


def _row(rid, kind, selector, found=None, match=None, warnings=None):
    return {"id": rid, "kind": kind, "selector": selector, "found": found, "match_distance_mm": match,
            "warnings": warnings or [], "status": "WARNING" if warnings else "OK"}


def _plane(solid, sel, unit, rid, kind):
    if not isinstance(sel, dict) or "normal" not in sel or "near" not in sel:
        return _row(rid, kind, sel, warnings=["Face selector needs 'normal' and 'near'."])
    near = np.asarray(to_mm(sel["near"], unit), float)
    pl = M.find_plane(solid, sel["normal"], near)
    if pl is None:
        return _row(rid, kind, sel, warnings=[f"No planar face with outward normal {sel['normal']} exists: selector found nothing."])
    found = {"type": "plane", "centre": pl["centre"].tolist(), "area_mm2": float(pl["area"]), "normal": pl["normal"].tolist()}
    w = []
    if pl["match_distance"] > NEAR_TOL_MM:
        w.append(f"near point is {pl['match_distance']:.3f} mm from the chosen face (limit {NEAR_TOL_MM} mm): probably the wrong face or a wrong near point.")
    return _row(rid, kind, sel, found, float(pl["match_distance"]), w)


def _cyl(solid, near, axis, want_hole, dia, rid, kind, sel):
    g = M.find_cylinder(solid, near, axis, want_hole=want_hole, radius_hint=dia / 2 if dia else None)
    what = "hole" if want_hole else "boss"
    if g is None:
        return _row(rid, kind, sel, warnings=[f"No cylindrical {what} with axis {list(axis)} exists: selector found nothing."])
    a = g["axis"]
    found = {"type": f"cylinder ({what})", "diameter_mm": 2 * g["radius"], "centre": g["centre"].tolist(), "axis": a.tolist(),
             "axial_span": [(g["axis_point"] + g["tmin"] * a).tolist(), (g["axis_point"] + g["tmax"] * a).tolist()],
             "length_mm": g["depth"], "area_mm2": float(g["area"])}
    w = []
    if g["position_error"] > NEAR_TOL_MM:
        w.append(f"near point is {g['position_error']:.3f} mm from the chosen axis (limit {NEAR_TOL_MM} mm).")
    if dia:
        dev = abs(2 * g["radius"] - dia) / dia
        if dev > DIA_TOL_FRAC:
            w.append(f"found diameter {2 * g['radius']:.3f} mm differs from the specified {dia:.3f} mm by {dev * 100:.0f}% "
                     f"(limit {DIA_TOL_FRAC * 100:.0f}%): probably the wrong feature.")
    return _row(rid, kind, sel, found, float(g["position_error"]), w)


def _cylinder_selector(solid, cs, unit, rid, kind):
    near = np.asarray(to_mm(cs["near"], unit), float)
    dia = to_mm(cs.get("diameter"), unit)
    k = cs.get("kind", "hole")
    if k not in ("hole", "boss"):
        return _row(rid, kind, {"cylinder": cs}, warnings=[f"cylinder kind must be 'hole' or 'boss', got {k!r}."])
    return _cyl(solid, near, M._unit(cs.get("axis", [0, 0, 1])), k == "hole", dia, rid, kind, {"cylinder": cs})


def _entry_selector(solid, e, unit, rid, kind):
    if "cylinder" in e:
        return _cylinder_selector(solid, e["cylinder"], unit, rid, kind)
    if "face" in e:
        return _plane(solid, e["face"], unit, rid, kind)
    return _row(rid, kind, e, warnings=["No 'face' or 'cylinder' selector given."])


def preview(model_path, spec, params=None, structural=None):
    """Resolve all selectors. Returns {"model", "rows", "n_warnings"}. Never runs a test or a solver."""
    md = M.load_model(model_path, params=params)
    rows = []
    unit = spec.get("units", "mm")
    if not md.has_cad:
        rows.append(_row("model", "model", model_path, warnings=["Mesh-only input: face, hole and cylinder selectors need the CAD solid."]))
        return {"model": md.name, "rows": rows, "n_warnings": 1}
    s = md.solid
    hole_ids = {h.get("id") for h in spec.get("holes", [])}
    for d in spec.get("dimensions", []):
        did = d.get("id", d.get("name", "?"))
        du = d.get("unit", unit)
        t = d.get("type")
        try:
            if t in ("face_distance", "angle"):
                for key in ("face_a", "face_b"):
                    rows.append(_plane(s, d.get(key), du, f"{did}.{key}", f"dimension {t}"))
            elif t == "hole_distance":
                for key in ("hole_a", "hole_b"):
                    ok = d.get(key) in hole_ids
                    rows.append(_row(f"{did}.{key}", "dimension hole_distance", d.get(key), {"type": "hole reference"} if ok else None, None,
                                     [] if ok else [f"Hole id {d.get(key)!r} is not defined under 'holes': selector found nothing."]))
            elif t == "radius":
                near = np.asarray(to_mm(d["near"], du), float)
                best, bd = None, 1e18
                for c in M.cylinders(s):
                    dist = abs(M.line_distance(c["axis_point"], c["axis"], near) - c["radius"])
                    if dist < bd:
                        best, bd = c, dist
                if best is None:
                    rows.append(_row(did, "dimension radius", d["near"], warnings=["No cylindrical face in the model: selector found nothing."]))
                else:
                    rows.append(_row(did, "dimension radius", d["near"], {"type": "cylinder", "radius_mm": best["radius"],
                                                                         "axis_point": best["axis_point"].tolist()}, float(bd),
                                     [f"near point is {bd:.3f} mm from the nearest cylindrical surface (limit {NEAR_TOL_MM} mm)."]
                                     if bd > NEAR_TOL_MM else []))
            elif t == "wall_thickness":
                import cadquery as cq
                p = np.asarray(to_mm(d["point"], du), float)
                vtx = cq.Vertex.makeVertex(*p.tolist())
                dist = float(min(f.distance(vtx) for f in s.Faces()))       # to the surface, also when inside
                rows.append(_row(did, "dimension wall_thickness", d["point"], {"type": "surface point"}, dist,
                                 [f"point is {dist:.3f} mm from the model surface (limit {NEAR_TOL_MM} mm)."] if dist > NEAR_TOL_MM else []))
        except Exception as e:
            rows.append(_row(did, f"dimension {t}", None, warnings=[f"Selector could not be resolved: {type(e).__name__}: {e}"]))
    for h in spec.get("holes", []):
        hu = h.get("unit", unit)
        try:
            rows.append(_cyl(s, np.asarray(to_mm(h["position"], hu), float), M._unit(h.get("axis", [0, 0, 1])), True,
                             to_mm(h.get("diameter"), hu), h.get("id", "?"), "hole", {"position": h["position"], "diameter": h.get("diameter")}))
        except Exception as e:
            rows.append(_row(h.get("id", "?"), "hole", None, warnings=[f"Selector could not be resolved: {type(e).__name__}: {e}"]))
    st = structural if structural is not None else spec.get("structural")
    if st:
        su = st.get("units", "mm")
        for i, c in enumerate(st.get("constraints") or []):
            rows.append(_entry_selector(s, c, su, f"constraint[{i}]", f"constraint {c.get('type', 'fixed')}"))
        for i, ld in enumerate(st.get("loads") or []):
            kind = "load pressure" if "pressure_MPa" in ld else "load force"
            rows.append(_entry_selector(s, ld, su, f"load[{i}]", kind))
    return {"model": md.name, "parameters": md.params, "rows": rows, "n_warnings": sum(1 for r in rows if r["warnings"])}


def _short(found):
    if not found:
        return "NOTHING FOUND"
    t = found.get("type", "")
    c = found.get("centre")
    cs = f"({', '.join(f'{v:.2f}' for v in c)})" if c else ""
    if t == "plane":
        return f"plane centre {cs} area {found['area_mm2']:.1f} mm2"
    if t.startswith("cylinder ("):
        return f"{t} D{found['diameter_mm']:.3f} centre {cs} span {found['length_mm']:.2f} mm"
    if t == "cylinder":
        return f"cylinder R{found['radius_mm']:.3f}"
    return t


def format_table(res):
    lines = [f"Spec preview for {res['model']}: {len(res['rows'])} selector(s), {res['n_warnings']} warning(s)",
             f"{'id':<16} {'kind':<26} {'found':<64} {'match mm':>8}  status"]
    for r in res["rows"]:
        m = "-" if r["match_distance_mm"] is None else f"{r['match_distance_mm']:.3f}"
        lines.append(f"{str(r['id'])[:16]:<16} {r['kind'][:26]:<26} {_short(r['found'])[:64]:<64} {m:>8}  {r['status']}")
        for w in r["warnings"]:
            lines.append(f"{'':<16}   WARNING: {w}")
    return "\n".join(lines)


def write(res, outdir):
    os.makedirs(outdir, exist_ok=True)
    p = os.path.join(outdir, "preview.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(rnd(res), f, indent=2, default=str)
    return p
