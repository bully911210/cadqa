"""Layer-by-layer G-code inspection: islands, floating islands, tiny sections, per-layer material."""
from __future__ import annotations

import numpy as np
from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run


def parse_layers(path):
    """Return list of layers: {z, segs: Nx4 array of extrusion segments (x0,y0,x1,y1), type labels}."""
    layers, cur, x, y, z, ty = [], None, 0.0, 0.0, 0.0, ""
    with open(path, errors="ignore") as f:
        for line in f:
            if line.startswith(";LAYER_CHANGE"):
                if cur is not None:
                    layers.append(cur)
                cur = {"z": None, "segs": [], "types": []}
                continue
            if line.startswith(";Z:") and cur is not None:
                cur["z"] = float(line[3:])
                continue
            if line.startswith(";TYPE:"):
                ty = line[6:].strip()
                continue
            if line[:3] in ("G1 ", "G0 "):
                parts = line.split(";")[0].split()
                nx, ny, e = x, y, None
                for p in parts[1:]:
                    c = p[0]
                    if c == "X":
                        nx = float(p[1:])
                    elif c == "Y":
                        ny = float(p[1:])
                    elif c == "Z":
                        z = float(p[1:])
                    elif c == "E":
                        e = float(p[1:])
                if cur is not None and e is not None and e > 0 and (nx != x or ny != y):
                    cur["segs"].append((x, y, nx, ny))
                    cur["types"].append(ty)
                x, y = nx, ny
    if cur is not None:
        layers.append(cur)
    for L in layers:
        L["segs"] = np.array(L["segs"]) if L["segs"] else np.zeros((0, 4))
    return [L for L in layers if L["z"] is not None]


def islands(segs, link):
    """Connected groups of extrusion segments (endpoints within `link` mm)."""
    if len(segs) == 0:
        return []
    from scipy.spatial import cKDTree
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    pts = np.vstack([segs[:, :2], segs[:, 2:]])
    n = len(segs)
    owner = np.r_[np.arange(n), np.arange(n)]
    pairs = cKDTree(pts).query_pairs(link, output_type="ndarray")
    rows = np.r_[owner[pairs[:, 0]] if len(pairs) else [], np.arange(n)]
    cols = np.r_[owner[pairs[:, 1]] if len(pairs) else [], np.arange(n)]
    g = coo_matrix((np.ones(len(rows)), (rows.astype(int), cols.astype(int))), shape=(n, n))
    k, lab = connected_components(g, directed=False)
    return [segs[lab == i] for i in range(k)]


def _sample(segs, step):
    out = []
    for x0, y0, x1, y1 in segs:
        L = np.hypot(x1 - x0, y1 - y0)
        k = max(int(L / step), 1)
        t = np.linspace(0, 1, k + 1)
        out.append(np.c_[x0 + (x1 - x0) * t, y0 + (y1 - y0) * t])
    return np.vstack(out) if out else np.zeros((0, 2))


def footprint(pts, lw, cell=None):
    """Filled region covered by a layer (paths dilated, interior holes such as sparse infill cells filled)."""
    from scipy import ndimage
    cell = cell or max(lw, 0.4)
    lo = pts.min(axis=0) - 3 * cell
    ij = np.floor((pts - lo) / cell).astype(int)
    shape = ij.max(axis=0) + 4
    g = np.zeros(shape, bool)
    g[ij[:, 0], ij[:, 1]] = True
    g = ndimage.binary_dilation(g, iterations=2)
    g = ndimage.binary_fill_holes(g)
    g = ndimage.binary_dilation(g, iterations=1)

    def inside(q):
        k = np.floor((q - lo) / cell).astype(int)
        ok = (k[:, 0] >= 0) & (k[:, 1] >= 0) & (k[:, 0] < shape[0]) & (k[:, 1] < shape[1])
        res = np.zeros(len(q), bool)
        res[ok] = g[k[ok, 0], k[ok, 1]]
        return res
    return inside


def run_layers(gcode, printer, material=None):
    if not gcode:
        return not_run("layers", "No G-code from the slicer to inspect.", critical=False)
    lw = printer.get("line_width", 0.45)
    t = TestResult("layers", critical=False)
    Ls = parse_layers(gcode)
    if not Ls:
        t.add(Check("Layers parsed", FAIL, ">0", 0, explanation="No ;LAYER_CHANGE markers / extrusion found."))
        return t.finalize("G-code has no layers.")
    from scipy.spatial import cKDTree
    per_layer, floating, tiny = [], [], []
    lh = printer.get("layer_height", 0.2)
    recent = []  # (z, footprint) of layers within 1.6 layer heights below
    for i, L in enumerate(Ls):
        segs = L["segs"]
        length = float(np.hypot(segs[:, 2] - segs[:, 0], segs[:, 3] - segs[:, 1]).sum()) if len(segs) else 0.0
        isl = islands(segs, 1.5 * lw)
        per_layer.append({"z": L["z"], "extrusion_mm": round(length, 1), "islands": len(isl)})
        pts = _sample(segs, lw)
        below = [fp for z, fp in recent if L["z"] - 1.6 * lh - 1e-6 <= z < L["z"] - 1e-6]
        if i > 0 and below:
            for g in isl:
                sp = _sample(g, lw)
                if len(sp) == 0:
                    continue
                cov = np.zeros(len(sp), bool)
                for fp in below:
                    cov |= fp(sp)
                supported = cov.mean()
                glen = float(np.hypot(g[:, 2] - g[:, 0], g[:, 3] - g[:, 1]).sum())
                if supported < 0.05 and glen > 2 * lw:
                    floating.append({"z": L["z"], "centre": sp.mean(axis=0).round(2).tolist(), "length_mm": round(glen, 1)})
                if glen < 4 * lw:
                    tiny.append({"z": L["z"], "centre": sp.mean(axis=0).round(2).tolist(), "length_mm": round(glen, 2)})
        if len(pts):
            recent.append((L["z"], footprint(pts, lw)))
            recent = [(z, fp) for z, fp in recent if z >= L["z"] - 2 * lh]
    t.add(Check("Floating islands (no material below)", PASS if not floating else WARNING, 0, len(floating), None, None,
                [f["centre"] + [f["z"]] for f in floating[:10]] or None,
                "Extrusion islands starting in mid-air: they rely on bridging or supports and often fail." if floating else
                "Every island is printed on material from the layer below."))
    t.add(Check("Tiny isolated extrusions", PASS if len(tiny) < 3 else WARNING, "<3", len(tiny), None, None,
                [x["centre"] + [x["z"]] for x in tiny[:10]] or None,
                "Very short isolated paths (blobs, strings, features below printer capability)."))
    empty = [p["z"] for p in per_layer if p["extrusion_mm"] == 0]
    t.add(Check("Empty layers", PASS if not empty else WARNING, 0, len(empty), explanation="Layers with no extrusion inside the part height."))
    ex = np.array([p["extrusion_mm"] for p in per_layer])
    jumps = np.where(ex[1:] < 0.2 * ex[:-1])[0]
    t.details.update({"layers": per_layer, "floating_islands": floating[:50], "tiny_extrusions": tiny[:50],
                      "abrupt_section_drops_at_z": [per_layer[j + 1]["z"] for j in jumps][:20],
                      "method": "Parsed slicer G-code; islands = connected extrusion paths; floating = <5% of the island lies over the filled footprint of the layer below."})
    t.finalize(f"{len(Ls)} layers inspected: {len(floating)} floating island(s), {len(tiny)} tiny extrusion(s).")
    return t
