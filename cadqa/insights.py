"""Wear and failure point finder: turns test evidence into ranked, located engineering findings.

Every finding cites the measurement it comes from. Design notes are standard engineering practice for FDM parts,
labelled as recommendations, never as verified fixes.
"""
from __future__ import annotations

import math
import numpy as np

from .validity import merged
from . import model as M

SEV_ORDER = {"High": 0, "Medium": 1, "Low": 2, "Info": 3}


def _res(results, name):
    return next((t for t in results if t["test"] == name), None)


def fea_fields(results, md):
    st = _res(results, "structural")
    if not st or st["status"] == "NOT RUN" or not (st.get("artifacts") or {}).get("fea_fields"):
        return None
    d = dict(np.load(st["artifacts"]["fea_fields"]))
    Tinv = np.linalg.inv(md.orientation)
    d["nodes_model"] = (np.c_[d["nodes"], np.ones(len(d["nodes"]))] @ Tinv.T)[:, :3]
    d["u_model"] = d["u"] @ Tinv[:3, :3].T
    d["details"] = st["details"]
    # Maps use CalculiX's own extrapolated nodal stresses when available: averaging element means
    # under-reads steep gradients (about 23 % low at a pressurised bore).
    s = d.get("s6_extrap")
    if s is not None and np.isfinite(s).all():
        sxx, syy, szz, sxy, sxz, syz = (s[:, i] for i in range(6))
        d["vm"] = np.sqrt(0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2) + 3 * (sxy ** 2 + sxz ** 2 + syz ** 2))
        d["szz"] = szz
        sig = np.zeros((len(s), 3, 3))
        sig[:, 0, 0], sig[:, 1, 1], sig[:, 2, 2] = sxx, syy, szz
        sig[:, 0, 1] = sig[:, 1, 0] = sxy
        sig[:, 0, 2] = sig[:, 2, 0] = sxz
        sig[:, 1, 2] = sig[:, 2, 1] = syz
        pr = np.linalg.eigvalsh(sig)
        d["s1"], d["s3"] = pr[:, 2], pr[:, 0]
        mat = d["details"].get("material_used") or {}
        if mat.get("tensile_strength_xy_MPa") and mat.get("tensile_strength_z_MPa"):
            with np.errstate(divide="ignore", invalid="ignore"):
                d["sf"] = np.minimum(np.where(d["vm"] > 0, mat["tensile_strength_xy_MPa"] / d["vm"], 99),
                                     np.where(szz > 0, mat["tensile_strength_z_MPa"] / szz, 99)).clip(max=99)
        d["stress_source"] = "CalculiX extrapolated nodal stresses"
    else:
        d["stress_source"] = "element-mean average (under-reads steep gradients)"
    return d


def _clusters(points, values, thresh, radius, k=3):
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    sel = np.where(values >= thresh)[0]
    if len(sel) == 0:
        return []
    P = points[sel]
    pairs = cKDTree(P).query_pairs(radius, output_type="ndarray")
    n = len(sel)
    if len(pairs):
        g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
        _, lab = connected_components(g, directed=False)
    else:
        lab = np.arange(n)
    out = []
    for c in np.unique(lab):
        ii = sel[lab == c]
        j = ii[np.argmax(values[ii])]
        out.append((values[j], j, len(ii)))
    out.sort(key=lambda x: -x[0])
    return out[:k]


def concave_edges(mesh, min_angle_deg=60, min_len=0.5):
    """Sharp re-entrant (internal) edges: unfilleted inside corners are classic stress raisers."""
    m = merged(mesh)
    ang = np.degrees(m.face_adjacency_angles)
    conv = m.face_adjacency_convex
    sel = (~conv) & (ang >= min_angle_deg)
    if not sel.any():
        return []
    edges = m.face_adjacency_edges[sel]
    angs = ang[sel]
    import networkx as nx
    g = nx.Graph()
    for (a, b), an in zip(edges, angs):
        g.add_edge(int(a), int(b), angle=an)
    out = []
    for comp in nx.connected_components(g):
        sub = g.subgraph(comp)
        L = sum(np.linalg.norm(m.vertices[a] - m.vertices[b]) for a, b in sub.edges)
        if L < min_len:
            continue
        pts = m.vertices[list(comp)]
        mid = pts.mean(axis=0)
        # snap the label to the nearest real edge vertex so callouts sit on the corner
        mid = pts[np.argmin(np.linalg.norm(pts - mid, axis=1))]
        a_mean = float(np.mean([d["angle"] for _, _, d in sub.edges(data=True)]))
        out.append({"length_mm": float(L), "location": mid, "angle_deg": a_mean, "extent": np.ptp(pts, axis=0)})
    out.sort(key=lambda x: -x["length_mm"])
    return out


def hole_ligaments(md, spec, n_dirs=24):
    from .dimensional import measure_holes
    if not md.has_cad or not spec.get("holes"):
        return []
    _, cache, _ = measure_holes(md, spec, spec.get("units", "mm"))
    mesh = merged(md.mesh)
    out = []
    for hid, g in cache.items():
        ax = g["axis"]
        mid = g["axis_point"] + ax * (g["tmin"] + g["tmax"]) / 2
        a = np.cross(ax, [1, 0, 0])
        if np.linalg.norm(a) < 1e-6:
            a = np.cross(ax, [0, 1, 0])
        a /= np.linalg.norm(a)
        b = np.cross(ax, a)
        best = (1e9, None)
        for k in range(n_dirs):
            th = 2 * math.pi * k / n_dirs
            d = math.cos(th) * a + math.sin(th) * b
            locs, _, _ = mesh.ray.intersects_location([mid], [d], multiple_hits=True)
            if len(locs) < 2:
                continue
            ts = np.sort((locs - mid) @ d)
            ts = ts[ts > 1e-4]
            if len(ts) >= 2:
                lig = ts[1] - ts[0]
                if lig < best[0]:
                    best = (lig, mid + d * (ts[0] + ts[1]) / 2)
        if best[1] is not None:
            out.append({"hole": hid, "ligament_mm": float(best[0]), "location": best[1], "diameter": 2 * g["radius"]})
    return out


def find_points(md, results, spec, printer, material):
    pts = []
    tmin = (_res(results, "wall_thickness") or {}).get("details", {}).get("min_required_mm") or \
        printer.get("line_width", 0.45) * (material.get("min_wall_perimeters") or printer.get("required_wall_perimeters", 2))
    F = fea_fields(results, md)
    mat = F["details"]["material_used"] if F else None
    req_sf = F["details"].get("required_safety_factor", 2.0) if F else 2.0
    # 1. FEA stress hot spots
    if F is not None:
        surf = np.unique(F["tris"])
        P, vm = F["nodes_model"][surf], F["vm"][surf]
        size = F["details"].get("mesh_size_mm", 2)
        fixed = set(F["fixed"].tolist())
        for val, j, n in _clusters(P, vm, 0.55 * vm.max(), 2.5 * size):
            sf = mat["tensile_strength_xy_MPa"] / val if val > 0 else math.inf
            at_fix = int(surf[j]) in fixed
            sev = "High" if sf < req_sf else ("Medium" if sf < 2 * req_sf else "Low")
            pts.append({"category": "Peak stress (fatigue / crack initiation)", "severity": sev, "field": "stress",
                        "location": P[j], "value": f"{val:.2f} MPa von Mises", "limit": f"{mat['tensile_strength_xy_MPa']} MPa XY strength",
                        "metric": f"local SF {sf:.2f}",
                        "finding": "Highest-stress zone under the specified load case." +
                                   (" Sits on a fixed constraint: peak may be a modelling singularity; real value depends on the clamp."
                                    if at_fix else ""),
                        "design_note": "Add material or a fillet here, or spread the load; cyclic loads start cracks at this point first."})
        szz = F["szz"][surf]
        if szz.max() > 0:
            j = int(np.argmax(szz))
            sfz = mat["tensile_strength_z_MPa"] / szz[j]
            sev = "High" if sfz < req_sf else ("Medium" if sfz < 2 * req_sf else "Low")
            pts.append({"category": "Layer-line tension (delamination)", "severity": sev, "field": "szz",
                        "location": P[j], "value": f"{szz[j]:.2f} MPa σzz", "limit": f"{mat['tensile_strength_z_MPa']} MPa layer adhesion",
                        "metric": f"SF {sfz:.2f}",
                        "finding": "Maximum tension pulling print layers apart (build-direction stress).",
                        "design_note": "If this governs, re-orient so the load runs along the layers (XY), or add a fillet at the layer step."})
    # 2. thin walls
    wt = _res(results, "wall_thickness")
    if wt:
        for r in (wt["details"].get("thin_regions") or [])[:4]:
            pts.append({"category": "Thin wall (under-extrusion / breakage)", "severity": "High", "field": "thickness",
                        "location": np.array(r["location"]), "value": f"{r['min_thickness']:.2f} mm",
                        "limit": f"≥ {r.get('required', tmin):.2f} mm ({r.get('rule', 'wall')} rule)",
                        "metric": f"{r['area_mm2']:.1f} mm² region",
                        "finding": "Wall thinner than line width x required perimeters; the slicer may drop or gap-fill it.",
                        "design_note": (f"Thicken to at least {math.ceil(r.get('required', tmin) / 0.05) * 0.05:.2f} mm "
                                        + ("(whole layers)." if r.get("rule") == "flat skin" else "(a whole number of extrusion lines)."))})
    # 3. sharp internal corners
    for e in concave_edges(md.mesh)[:5]:
        near = ""
        sev = "Medium"
        if F is not None:
            surf = np.unique(F["tris"])
            dd = np.linalg.norm(F["nodes_model"][surf] - e["location"], axis=1)
            k = np.argsort(dd)[:15]
            loc_vm = float(F["vm"][surf][k].max())
            loc_sf = mat["tensile_strength_xy_MPa"] / loc_vm if loc_vm > 0 else math.inf
            near = f" Local FEA stress {loc_vm:.2f} MPa (local SF {loc_sf:.1f})."
            # severity from absolute margin, not from stress relative to this part's own peak
            if loc_sf < 2 * req_sf:
                sev = "High"
            elif loc_sf < 5 * req_sf:
                sev = "Medium"
            else:
                sev = "Low"
        pts.append({"category": "Sharp internal corner (stress raiser)", "severity": sev, "field": "geometry",
                    "location": e["location"], "value": f"{e['angle_deg']:.0f}° re-entrant, {e['length_mm']:.1f} mm of connected sharp edge",
                    "limit": "fillet r ≥ 0.5 x wall", "metric": "no fillet",
                    "finding": "Unfilleted inside corner concentrates stress (Kt typically 2 to 3 for a sharp step)." + near,
                    "design_note": "Add a fillet; r = 1 to 2 mm cuts the concentration sharply and prints cleanly in FDM."})
    # 4. hole ligaments (worst four; repeats summarised)
    # edge-distance rules apply to fastener-sized holes, not to cavities or bearing bores
    ligs = [h for h in hole_ligaments(md, spec) if h["diameter"] <= 12.0 and h["ligament_mm"] < max(2 * tmin, 0.5 * h["diameter"])]
    ligs.sort(key=lambda h: h["ligament_mm"] / max(2 * tmin, 0.5 * h["diameter"]))
    extra = len(ligs) - 4
    for k, h in enumerate(ligs[:4]):
        lim = 2 * tmin
        if True:
            sev = "High" if h["ligament_mm"] < tmin else "Medium"
            pts.append({"category": "Thin ligament at hole (tear-out / bolt load)", "severity": sev, "field": "thickness",
                        "location": h["location"], "value": f"{h['ligament_mm']:.2f} mm", "limit": f"≥ {max(lim, 0.5 * h['diameter']):.2f} mm",
                        "metric": h["hole"],
                        "finding": f"Material between hole {h['hole']} and the nearest free edge is narrow."
                                   + (f" {extra} more hole(s) have a similar ligament." if k == 3 and extra > 0 else ""),
                        "design_note": "Move the hole inward or add a boss; keep edge distance ≥ 1.5 x hole diameter for bolted joints."})
    # 5. overhang / bridges
    oh = _res(results, "overhang")
    if oh:
        for r in (oh["details"].get("regions") or [])[:3]:
            pts.append({"category": "Unsupported overhang (surface quality)", "severity": "Medium" if oh["status"] != "FAIL" else "High",
                        "field": "overhang", "location": np.array(r["centroid"]),
                        "value": f"{r['area']:.1f} mm²", "limit": f"≤ {oh['details'].get('threshold_deg')}° from vertical",
                        "metric": oh["details"].get("orientation"),
                        "finding": "Down-facing surface needs support; expect support scarring on this face.",
                        "design_note": "Chamfer to 45° or re-orient " + (f"({oh['details'].get('recommended_orientation')})" if oh["details"].get("recommended_orientation") else "")})
    # 6. mating / wear surfaces
    cl = _res(results, "clearance")
    if cl and cl["status"] != "NOT RUN":
        for c in cl["checks"]:
            if "fit" in c["name"] and c.get("location"):
                pts.append({"category": "Bearing / sliding surface (wear)", "severity": "Medium" if c["status"] != "PASS" else "Low",
                            "field": "geometry", "location": np.array(c["location"]), "value": f"{c['actual']} mm diametral",
                            "limit": str(c["tolerance"]), "metric": c["name"].split()[0],
                            "finding": "Moving contact: printed layer ridges wear in; clearance grows with use.",
                            "design_note": "Ream or drill the bore to size after printing; orient so the bore axis is vertical for round holes."})
    pts.sort(key=lambda p: SEV_ORDER[p["severity"]])
    for i, p in enumerate(pts):
        p["id"] = f"W{i + 1}"
        p["location"] = np.asarray(p["location"], float).round(3).tolist()
    return pts, F
