"""PART 4 wall thickness, PART 7 overhang/support, PART 8 build volume, plus orientation search."""
from __future__ import annotations

import math
import os
import numpy as np
import trimesh

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run, log
from .validity import merged


def min_wall(printer, material, override=None):
    """Minimum printable wall: extrusion line width x required perimeters (material may raise the count)."""
    if override:
        return float(override), "override from spec"
    lw = printer.get("line_width", printer["nozzle_diameter"] * 1.05)
    per = material.get("min_wall_perimeters") or printer.get("required_wall_perimeters", 2)
    return lw * per, f"{lw} mm line width x {per} perimeters"


# ---------------- wall thickness ----------------

def surface_thickness(mesh, n_samples=6000, seed=1):
    """Ray-cast inward from sampled surface points along the inverted face normal; first exit = local wall thickness."""
    m = merged(mesh)
    pts, fidx = trimesh.sample.sample_surface_even(m, n_samples, seed=seed)
    if len(pts) < n_samples * 0.5:
        pts, fidx = trimesh.sample.sample_surface(m, n_samples, seed=seed)
    nrm = m.face_normals[fidx]
    origins = pts - nrm * 1e-4
    dirs = -nrm
    locs, iray, itri = m.ray.intersects_location(origins, dirs, multiple_hits=False)
    th = np.full(len(pts), np.nan)
    if len(locs):
        d = np.einsum("ij,ij->i", locs - origins[iray], dirs[iray])
        th[iray] = d
    return m, pts, fidx, th


def cluster(points, radius):
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    if len(points) == 0:
        return np.array([], int), 0
    tree = cKDTree(points)
    pairs = tree.query_pairs(radius, output_type="ndarray")
    n = len(points)
    if len(pairs) == 0:
        return np.arange(n), n
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n))
    k, lab = connected_components(g, directed=False)
    return lab, k


def run_wall_thickness(model, printer, material, spec, outdir, n_samples=None):
    if model.mesh is None:
        return not_run("wall_thickness", "No mesh available.")
    cfg = spec.get("wall_thickness", {}) if spec else {}
    tmin, basis = min_wall(printer, material, cfg.get("min_mm"))
    n = n_samples or cfg.get("samples") or 6000
    t = TestResult("wall_thickness")
    m, pts, fidx, th = surface_thickness(model.mesh, n)
    # direction-aware minimum: walls seen through XY need perimeters; skins seen along the build axis need layers
    lh = printer.get("layer_height", 0.2)
    tmin_z = cfg.get("min_skin_mm") or max(2 * lh, printer.get("first_layer_height", lh) + lh)
    nz = np.abs((m.face_normals[fidx] @ model.orientation[:3, :3].T)[:, 2])
    req = np.where(nz > 0.7, tmin_z, tmin)
    valid = ~np.isnan(th)
    unmeasured = int((~valid).sum())
    spacing = math.sqrt(m.area / max(len(pts), 1))
    area_per = m.area / max(len(pts), 1)
    min_region_area = cfg.get("min_region_area_mm2") or max(1.0, 4 * area_per)
    if valid.sum() == 0:
        return t.add(Check("Thickness sampling", WARNING, None, None, explanation="No ray hits; mesh probably open.")) and t.finalize()
    ratio = np.where(valid, th / req, np.inf)
    i_min = int(np.argmin(ratio))
    thin = valid & (th < req - 1e-6)
    lab, k = cluster(pts[thin], 2.5 * spacing)
    regions = []
    for c in range(k):
        sel = np.where(thin)[0][lab == c]
        area = len(sel) * area_per
        j = sel[np.argmin(th[sel])]
        regions.append({"min_thickness": float(th[j]), "location": pts[j].round(3).tolist(),
                        "area_mm2": float(area), "samples": int(len(sel)), "required": float(req[j]),
                        "rule": "flat skin" if req[j] == tmin_z else "wall"})
    regions.sort(key=lambda x: x["min_thickness"])
    real = [r for r in regions if r["area_mm2"] >= min_region_area]
    tiny = [r for r in regions if r["area_mm2"] < min_region_area]
    t.add(Check("Minimum wall thickness", PASS if not real else FAIL,
                f"≥{tmin:.3f} mm through walls ({basis}); ≥{tmin_z:.2f} mm for flat skins ({tmin_z / lh:.0f} layers)",
                float(th[i_min]), f"≥{req[i_min]:.3f}", float(th[i_min] - req[i_min]), pts[i_min].round(3).tolist(),
                f"{len(real)} region(s) thinner than the minimum over ≥{min_region_area:.2f} mm² each."
                if real else "All sampled walls meet the minimum (ignoring isolated edge samples)."))
    if tiny:
        t.add(Check("Isolated thin samples (edges/corners)", WARNING, f"≥{tmin:.3f}", tiny[0]["min_thickness"], None, None,
                    [r["location"] for r in tiny[:10]],
                    f"{len(tiny)} tiny spot(s) below minimum, typically sharp edges or tangent fillets where ray thickness is unreliable. Verify visually or physically.",
                    critical=False))
    frac_un = unmeasured / len(pts)
    t.add(Check("Measurement coverage", PASS if frac_un < 0.02 else WARNING, "≥98% of samples measured",
                f"{100 * (1 - frac_un):.1f}%", explanation="Unmeasured samples (ray escaped) indicate open mesh or numerical issues.",
                critical=False))
    t.details.update({"min_required_mm": tmin, "min_skin_mm": tmin_z, "basis": basis, "samples": int(len(pts)),
                      "p05_mm": float(np.nanpercentile(th, 5)), "median_mm": float(np.nanmedian(th)),
                      "thin_regions": real[:20], "method": "inward ray cast along inverted surface normals (mesh)",
                      "limitation": "Geometric target only; not a guarantee of strength or printability."})
    # heatmap artefacts
    try:
        t.artifacts.update(thickness_heatmap(m, pts, fidx, th, tmin, outdir, model.name))
    except Exception as e:
        log.warning(f"heatmap failed: {e}")
    t.finalize(f"Tightest wall {th[i_min]:.3f} mm vs required {req[i_min]:.3f} mm "
               f"({'flat skin' if req[i_min] == tmin_z else 'wall'}).")
    return t


def thickness_heatmap(m, pts, fidx, th, tmin, outdir, name):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(outdir, exist_ok=True)
    # per-face colours (mean of samples on the face, else nearest sample)
    from scipy.spatial import cKDTree
    ok = ~np.isnan(th)
    tree = cKDTree(pts[ok])
    _, nn = tree.query(m.triangles_center)
    fth = th[ok][nn]
    vmax = max(3 * tmin, np.nanpercentile(th, 95))
    cmap = plt.get_cmap("RdYlGn")
    col = (cmap(np.clip(fth / vmax, 0, 1)) * 255).astype(np.uint8)
    col[fth < tmin] = [200, 0, 200, 255]  # magenta = below minimum
    cm = m.copy()
    cm.visual = trimesh.visual.ColorVisuals(cm, face_colors=col)
    ply = os.path.join(outdir, f"{name}_thickness_heatmap.ply")
    cm.export(ply)
    npz = os.path.join(outdir, f"{name}_thickness_field.npz")
    np.savez_compressed(npz, vertices=m.vertices, faces=m.faces, face_thickness=fth, tmin=tmin)
    fig = plt.figure(figsize=(10, 4.5))
    for i, (el, az) in enumerate([(25, -60), (25, 120)]):
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        s = ax.scatter(pts[ok, 0], pts[ok, 1], pts[ok, 2], c=np.clip(th[ok], 0, vmax), cmap="RdYlGn", s=2, vmin=0, vmax=vmax)
        bad = ok & (th < tmin)
        ax.scatter(pts[bad, 0], pts[bad, 1], pts[bad, 2], c="magenta", s=6)
        ax.view_init(el, az)
        ax.set_box_aspect(np.ptp(pts, axis=0) + 1e-6)
        ax.set_title(f"view {i + 1}")
    fig.colorbar(s, ax=fig.axes, shrink=0.6, label="wall thickness (mm); magenta < minimum")
    png = os.path.join(outdir, f"{name}_thickness_heatmap.png")
    fig.savefig(png, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return {"heatmap_png": png, "heatmap_ply": ply, "thickness_field": npz}


# ---------------- orientation helpers ----------------

def axis_orientations():
    """Six face-down orientations (which model axis points up) as 4x4 transforms."""
    R = trimesh.transformations.rotation_matrix
    return [
        ("+Z up (as modelled)", np.eye(4)),
        ("-Z up (flipped)", R(math.pi, [1, 0, 0])),
        ("+X up", R(-math.pi / 2, [0, 1, 0])),
        ("-X up", R(math.pi / 2, [0, 1, 0])),
        ("+Y up", R(math.pi / 2, [1, 0, 0])),
        ("-Y up", R(-math.pi / 2, [1, 0, 0])),
    ]


def overhang_stats(mesh, threshold_deg, bed_eps=0.05):
    """Faces whose downward surface angle from vertical exceeds the threshold and are not resting on the bed."""
    m = mesh
    n = m.face_normals
    zmin = m.bounds[0][2]
    down = n[:, 2] < 0
    ang = np.degrees(np.arcsin(np.clip(-n[:, 2], 0, 1)))      # 0 = vertical wall, 90 = flat ceiling
    on_bed = np.all(m.vertices[m.faces][:, :, 2] <= zmin + bed_eps, axis=1)
    need = down & (ang > threshold_deg) & ~on_bed
    area = float(m.area_faces[need].sum())
    bed_area = float(m.area_faces[on_bed & down].sum())
    return need, ang, area, bed_area


def regions_from_faces(mesh, mask):
    import networkx as nx
    idx = np.where(mask)[0]
    if len(idx) == 0:
        return []
    s = set(idx.tolist())
    g = nx.Graph()
    g.add_nodes_from(idx.tolist())
    for a, b in mesh.face_adjacency:
        if a in s and b in s:
            g.add_edge(int(a), int(b))
    out = []
    for comp in nx.connected_components(g):
        c = np.fromiter(comp, int)
        tri = mesh.triangles[c]
        pts = tri.reshape(-1, 3)
        ext = np.ptp(pts[:, :2], axis=0)
        out.append({"faces": c, "area": float(mesh.area_faces[c].sum()),
                    "centroid": pts.mean(axis=0).round(3).tolist(),
                    "z": float(pts[:, 2].mean()), "xy_extent": ext.round(3).tolist(),
                    "min_span": float(min(ext)) if len(ext) else 0.0,
                    "flat": bool(np.all(mesh.face_normals[c][:, 2] < -0.995))})
    out.sort(key=lambda x: -x["area"])
    return out


def run_overhang(model, printer, material, spec, slicer_support=None):
    if model.mesh is None:
        return not_run("overhang", "No mesh available.")
    cfg = (spec or {}).get("supports", {})
    policy = cfg.get("policy", "allowed")       # allowed | forbidden | minimise
    thr = cfg.get("overhang_threshold_deg") or material.get("overhang_max_deg") or 45
    max_bridge = cfg.get("max_bridge_mm") or material.get("max_bridge_mm") or 10
    tol_area = cfg.get("max_unsupported_area_mm2")
    tol_area = 0.5 if tol_area is None else tol_area
    m = merged(model.oriented_mesh())
    need, ang, area, bed_area = overhang_stats(m, thr)
    regs = regions_from_faces(m, need)
    bridges = [r for r in regs if r["flat"] and is_bridge(m, r, max_bridge)]
    bridge_ids = {id(r) for r in bridges}
    true_over = [r for r in regs if id(r) not in bridge_ids]
    t = TestResult("overhang")
    over_area = sum(r["area"] for r in true_over)
    bridge_area = sum(r["area"] for r in bridges)
    if policy == "forbidden":
        st = PASS if over_area <= tol_area else FAIL
    else:
        st = PASS if over_area <= tol_area else WARNING
    t.add(Check("Unsupported overhang area", st, f"≤{tol_area} mm² beyond {thr}° from vertical (supports {policy})",
                round(over_area, 2), None, None, [r["centroid"] for r in true_over[:10]] or None,
                f"{len(true_over)} region(s) need support in orientation '{model.orientation_label}'.",
                critical=(policy == "forbidden")))
    if bridges:
        t.add(Check("Bridges", WARNING if bridge_area > 0 else PASS, f"span ≤{max_bridge} mm", [r["min_span"] for r in bridges[:10]],
                    None, None, [r["centroid"] for r in bridges[:10]],
                    f"{len(bridges)} flat downward region(s) short enough to bridge; expect some sag/poor underside finish.", critical=False))
    # internal cavities: enclosed shells inside the main body
    cav = internal_cavities(m)
    if cav:
        t.add(Check("Internal cavities", WARNING, 0, len(cav), None, None, cav[:10],
                    "Enclosed voids print with unsupported roofs and trap support material.", critical=False))
    t.add(Check("Bed contact area", PASS if bed_area > 0 else WARNING, ">0 mm²", round(bed_area, 2),
                explanation="Small contact area risks poor adhesion and toppling.", critical=False))
    # orientation recommendation
    best = []
    for label, T in axis_orientations():
        mm = merged(model.mesh.copy().apply_transform(T))
        nd, _, a, ba = overhang_stats(mm, thr)
        best.append({"orientation": label, "unsupported_area_mm2": round(a, 2), "bed_contact_mm2": round(ba, 2),
                     "height_mm": round(float(np.ptp(mm.bounds[:, 2])), 2)})
    best.sort(key=lambda x: (x["unsupported_area_mm2"], -x["bed_contact_mm2"]))
    t.details.update({"threshold_deg": thr, "policy": policy, "orientation": model.orientation_label,
                      "regions": [{k: v for k, v in r.items() if k != "faces"} for r in true_over[:20]],
                      "orientation_ranking": best, "recommended_orientation": best[0]["orientation"]})
    if best[0]["unsupported_area_mm2"] + 1e-6 < over_area:
        t.details["recommendation"] = (f"Orientation '{best[0]['orientation']}' reduces unsupported area from {over_area:.1f} "
                                       f"to {best[0]['unsupported_area_mm2']} mm² (check strength direction before changing).")
    if slicer_support:
        t.details["slicer_support_estimate"] = slicer_support
    t.finalize(f"{over_area:.1f} mm² of overhang beyond {thr}° in '{model.orientation_label}'.")
    return t


def is_bridge(m, reg, max_bridge):
    """Flat down-facing region anchored to walls going DOWN on two opposite sides, anchors <= max_bridge apart."""
    faces = set(reg["faces"].tolist())
    adj = m.face_adjacency
    edges = m.face_adjacency_edges
    z = reg["z"]
    anchors = []
    for (a, b), e in zip(adj, edges):
        ina, inb = a in faces, b in faces
        if ina == inb:
            continue
        other = b if ina else a
        if m.triangles_center[other][2] < z - 1e-3 and abs(m.face_normals[other][2]) < 0.7:
            anchors.append(m.vertices[e][:, :2])
    if len(anchors) < 2:
        return False
    pts = m.triangles[reg["faces"]].reshape(-1, 3)[:, :2]
    c = pts.mean(axis=0)
    E2 = np.asarray(anchors) - c                       # (n_edges, 2 endpoints, 2)
    for ang in np.radians(np.arange(0, 180, 7.5)):
        ax = np.array([math.cos(ang), math.sin(ang)])
        perp = np.array([-ax[1], ax[0]])
        proj = (pts - c) @ ax
        lo, hi = proj.min(), proj.max()
        span = hi - lo
        if span > max_bridge + 1e-6:
            continue
        tol = 0.15 * span + 1e-3
        q = (pts - c) @ perp
        ext = q.max() - q.min() + 1e-9
        pa = E2 @ ax                                   # (n_edges, 2)
        lo_e = np.all(pa <= lo + tol, axis=1)
        hi_e = np.all(pa >= hi - tol, axis=1)
        cov = []
        for sel in (lo_e, hi_e):
            if not sel.any():
                cov.append(0.0)
                continue
            segs = np.sort(E2[sel] @ perp, axis=1)
            segs = segs[np.argsort(segs[:, 0])]
            tot, cur_s, cur_e = 0.0, segs[0, 0], segs[0, 1]
            for a_, b_ in segs[1:]:
                if a_ <= cur_e + 1e-6:
                    cur_e = max(cur_e, b_)
                else:
                    tot += cur_e - cur_s
                    cur_s, cur_e = a_, b_
            tot += cur_e - cur_s
            cov.append(tot / ext)
        if min(cov) >= 0.6:
            return True
    return False


def internal_cavities(m):
    try:
        bodies = m.split(only_watertight=True)
    except Exception:
        return []
    if len(bodies) < 2:
        return []
    out = []
    for b in bodies:
        if b.volume < 0:  # inward-facing shell = void
            out.append(np.round(b.centroid, 3).tolist())
    return out


# ---------------- build volume ----------------

def fits(ext, printer, margin):
    bv = printer["build_volume"]
    m = printer.get("bed_margin_mm", 0) + margin
    if printer.get("bed_shape", "rectangular") == "circular":
        dia = bv.get("diameter", min(bv["x"], bv["y"]))
        return math.hypot(ext[0], ext[1]) <= dia - 2 * m and ext[2] <= bv["z"]
    return ext[0] <= bv["x"] - 2 * m and ext[1] <= bv["y"] - 2 * m and ext[2] <= bv["z"]


def footprint(mesh, yaw):
    R = trimesh.transformations.rotation_matrix(math.radians(yaw), [0, 0, 1])
    v = trimesh.transform_points(mesh.vertices, R)
    return np.ptp(v, axis=0)


def run_build_volume(model, printer, spec=None):
    if model.mesh is None:
        return not_run("build_volume", "No mesh available.")
    t = TestResult("build_volume")
    brim = printer.get("brim_width", 0)
    skirt = (printer.get("skirt_distance", 0) + printer.get("skirts", 0) * printer.get("line_width", 0.45)) if printer.get("skirts", 0) else 0
    margin = max(brim, skirt)
    m = model.oriented_mesh()
    ext = np.ptp(m.bounds, axis=0)
    bv = printer["build_volume"]
    ok = fits(ext, printer, margin)
    yaw_fit = None
    if not ok and ext[2] <= bv["z"]:
        for yaw in range(5, 90, 5):
            if fits(footprint(m, yaw), printer, margin):
                yaw_fit = yaw
                break
    st = PASS if ok else (WARNING if yaw_fit is not None else FAIL)
    usable = [bv["x"] - 2 * (printer.get("bed_margin_mm", 0) + margin), bv["y"] - 2 * (printer.get("bed_margin_mm", 0) + margin), bv["z"]]
    t.add(Check("Fits usable build volume", st, f"≤ {np.round(usable, 2).tolist()} mm (incl. {margin:.2f} mm skirt/brim + bed margin)",
                np.round(ext, 3).tolist(), None, (np.array(ext) - np.array(usable)).round(3).tolist(), None,
                f"Orientation '{model.orientation_label}'." + (f" Rotating {yaw_fit}° about Z would fit." if yaw_fit else "")))
    alts = []
    for label, T in axis_orientations():
        mm = model.mesh.copy().apply_transform(T)
        e = np.ptp(mm.bounds, axis=0)
        f = fits(e, printer, margin) or any(fits(footprint(mm, y), printer, margin) for y in range(0, 90, 15))
        alts.append({"orientation": label, "extent": np.round(e, 2).tolist(), "fits": bool(f)})
    t.details.update({"printer": printer["name"], "build_volume": bv, "margin_mm": margin, "alternatives": alts})
    if st == FAIL:
        if any(a["fits"] for a in alts):
            t.add(Check("Alternative orientation", WARNING, "fits", [a["orientation"] for a in alts if a["fits"]],
                        explanation="A different orientation fits the printer.", critical=False))
        else:
            t.add(Check("Split required", WARNING, "fits", "no orientation fits", explanation="Split the model into multiple parts.", critical=False))
    t.finalize(f"Extent {np.round(ext, 1).tolist()} mm on {printer['name']}.")
    return t
