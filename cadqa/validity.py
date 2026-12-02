"""PART 2 + PART 3: CAD solid validity, mesh watertightness and manifold checks."""
from __future__ import annotations

import numpy as np
import trimesh

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run, log


def _locs(points, k=10):
    pts = np.asarray(points)
    if len(pts) == 0:
        return []
    return np.round(pts[:k], 3).tolist()


# ---------------- CAD level ----------------

def run_cad_validity(model):
    if not model.has_cad:
        return not_run("cad_validity", "Mesh-only input: no CAD solid to validate. Supply STEP or CadQuery source for kernel checks.")
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRep import BRep_Tool
    t = TestResult("cad_validity")
    s = model.solid
    valid = BRepCheck_Analyzer(s.wrapped).IsValid()
    t.add(Check("OpenCASCADE BRepCheck", PASS if valid else FAIL, "valid", "valid" if valid else "invalid",
                explanation="Topology and geometry consistency check from the CAD kernel."))
    solids = s.Solids()
    t.add(Check("Solid count", PASS if len(solids) == 1 else (FAIL if len(solids) == 0 else WARNING), 1, len(solids),
                explanation="0 means surfaces only (not printable); >1 means separate bodies that need investigation.",
                critical=len(solids) == 0))
    open_shells = 0
    for sh in s.Shells():
        if not BRep_Tool.IsClosed_s(sh.wrapped):
            open_shells += 1
    t.add(Check("Closed shells", PASS if open_shells == 0 else FAIL, 0, open_shells,
                explanation="Every shell of a printable solid must be closed."))
    vol = s.Volume()
    t.add(Check("Positive volume", PASS if vol > 1e-9 else FAIL, ">0 mm^3", vol,
                explanation="Negative or zero volume indicates inverted or missing faces."))
    # self-intersection via boolean argument analyzer
    try:
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Check
        chk = BRepAlgoAPI_Check(s.wrapped, True, True)  # test small edges, test self-interference
        bad = not chk.IsValid()
        t.add(Check("Kernel self-intersection / small-edge analysis", PASS if not bad else FAIL, "none",
                    "faults found" if bad else "none",
                    explanation="BRepAlgoAPI_Check self-interference and small-edge analysis."))
    except Exception as e:
        t.add(Check("Kernel self-intersection analysis", WARNING, "none", None, explanation=f"Could not run: {e}", critical=False))
    t.details.update({"volume_mm3": vol, "faces": len(s.Faces()), "edges": len(s.Edges())})
    t.finalize("CAD solid checked with the OpenCASCADE kernel.")
    return t


# ---------------- mesh helpers ----------------

def edge_face_counts(mesh):
    e = np.sort(mesh.edges, axis=1)
    uniq, inv, counts = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    return uniq, counts


def duplicate_faces(mesh):
    f = np.sort(mesh.faces, axis=1)
    _, inv, counts = np.unique(f, axis=0, return_inverse=True, return_counts=True)
    return np.where(counts[inv] > 1)[0]


def degenerate_faces(mesh, area_eps=1e-10):
    a = mesh.area_faces
    same = (mesh.faces[:, 0] == mesh.faces[:, 1]) | (mesh.faces[:, 1] == mesh.faces[:, 2]) | (mesh.faces[:, 0] == mesh.faces[:, 2])
    return np.where((a < area_eps) | same)[0]


def merged(mesh):
    """Copy with coincident vertices merged (STL stores triangle soup)."""
    m = trimesh.Trimesh(mesh.vertices.copy(), mesh.faces.copy(), process=False)
    m.merge_vertices()
    return m


def self_intersections(mesh, max_faces=250000):
    """Count pairs of non-adjacent triangles that intersect (edge-through-triangle test)."""
    if len(mesh.faces) > max_faces:
        return None, []
    tri = mesh.triangles
    tree = mesh.triangles_tree
    bounds = mesh.triangles.min(axis=1), mesh.triangles.max(axis=1)
    pairs = []
    lo, hi = bounds
    pad = 1e-9
    for i in range(len(tri)):
        cand = list(tree.intersection(np.concatenate([lo[i] - pad, hi[i] + pad])))
        for j in cand:
            if j > i:
                pairs.append((i, j))
    if not pairs:
        return 0, []
    pairs = np.array(pairs)
    F = mesh.faces
    share = np.zeros(len(pairs), bool)
    for a in range(3):
        for b in range(3):
            share |= F[pairs[:, 0], a] == F[pairs[:, 1], b]
    pairs = pairs[~share]
    if len(pairs) == 0:
        return 0, []
    hit = _tri_tri_edges(tri[pairs[:, 0]], tri[pairs[:, 1]]) | _tri_tri_edges(tri[pairs[:, 1]], tri[pairs[:, 0]])
    bad = pairs[hit]
    locs = tri[bad[:, 0]].mean(axis=1) if len(bad) else []
    return int(len(bad)), locs


def _tri_tri_edges(A, B, eps=1e-9):
    """Vectorised: does any edge of triangle A pierce triangle B (Moller-Trumbore, open interval)?"""
    hit = np.zeros(len(A), bool)
    v0, v1, v2 = B[:, 0], B[:, 1], B[:, 2]
    e1, e2 = v1 - v0, v2 - v0
    for a, b in ((0, 1), (1, 2), (2, 0)):
        o = A[:, a]
        d = A[:, b] - A[:, a]
        p = np.cross(d, e2)
        det = np.einsum("ij,ij->i", e1, p)
        ok = np.abs(det) > eps
        inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        tv = o - v0
        u = np.einsum("ij,ij->i", tv, p) * inv
        q = np.cross(tv, e1)
        v = np.einsum("ij,ij->i", d, q) * inv
        tt = np.einsum("ij,ij->i", e2, q) * inv
        h = ok & (u > eps) & (v > eps) & (u + v < 1 - eps) & (tt > eps) & (tt < 1 - eps)
        hit |= h
    return hit


# ---------------- watertight ----------------

def run_watertight(model):
    if model.mesh is None:
        return not_run("watertight", "No mesh exported.")
    t = TestResult("watertight")
    raw = model.mesh
    m = merged(raw)
    uniq, counts = edge_face_counts(m)
    boundary = uniq[counts == 1]
    t.add(Check("Open boundary edges", PASS if len(boundary) == 0 else FAIL, 0, int(len(boundary)), None, None,
                _locs(m.vertices[boundary].mean(axis=1)) if len(boundary) else None,
                "Edges used by only one triangle = holes / missing faces in the surface."))
    if len(boundary):
        # count distinct holes (connected boundary loops)
        import networkx as nx
        g = nx.Graph()
        g.add_edges_from(boundary.tolist())
        t.details["open_holes"] = nx.number_connected_components(g)
    deg = degenerate_faces(raw)
    t.add(Check("Degenerate / zero-area faces", PASS if len(deg) == 0 else WARNING, 0, int(len(deg)), None, None,
                _locs(raw.triangles_center[deg]) if len(deg) else None,
                "Slicers usually drop these, but they indicate a bad export.", critical=False))
    wind = m.is_winding_consistent if len(boundary) == 0 else trimesh.Trimesh(m.vertices, m.faces, process=False).is_winding_consistent
    t.add(Check("Consistent normals / winding", PASS if wind else FAIL, True, bool(wind),
                explanation="Inconsistent winding makes inside/outside ambiguous to a slicer."))
    vol_ok = m.is_volume if len(boundary) == 0 else False
    if len(boundary) == 0:
        v = float(m.volume)
        t.add(Check("Encloses positive volume", PASS if v > 0 else FAIL, ">0", v,
                    explanation="Negative volume means normals point inward."))
        if model.has_cad:
            cv = model.solid.Volume()
            dev = (v - cv) / cv if cv else 0
            t.add(Check("Mesh volume matches CAD volume", PASS if abs(dev) < 0.01 else WARNING, cv, v, "±1%", dev,
                        explanation="Large deviation means the export lost or added geometry, or tessellation is too coarse.",
                        critical=False))
    bodies = m.split(only_watertight=False)
    t.add(Check("Connected shells", PASS if len(bodies) == 1 else WARNING, 1, len(bodies), None, None,
                [np.round(b.centroid, 3).tolist() for b in bodies[:10]] if len(bodies) > 1 else None,
                "Multiple disconnected shells require investigation (separate parts, internal voids, or debris).",
                critical=False))
    n_si, locs = self_intersections(m)
    if n_si is None:
        t.add(Check("Self-intersections", NOT_RUN, 0, None, explanation="Mesh too large for the exhaustive check.", critical=False))
    else:
        t.add(Check("Self-intersections", PASS if n_si == 0 else FAIL, 0, n_si, None, None, _locs(locs),
                    "Triangle pairs that pierce each other."))
    t.details.update({"faces": int(len(raw.faces)), "vertices_merged": int(len(m.vertices)), "mesh_file": model.mesh_path})
    t.finalize("Exported mesh checked for closure, normals and intersections." if len(boundary) == 0
               else f"Mesh is OPEN: {len(boundary)} boundary edges.")
    return t


# ---------------- manifold ----------------

def run_manifold(model):
    if model.mesh is None:
        return not_run("manifold", "No mesh exported.")
    t = TestResult("manifold")
    raw = model.mesh
    m = merged(raw)
    uniq, counts = edge_face_counts(m)
    nm = uniq[counts > 2]
    t.add(Check("Non-manifold edges (>2 faces)", PASS if len(nm) == 0 else FAIL, 0, int(len(nm)), None, None,
                _locs(m.vertices[nm].mean(axis=1)) if len(nm) else None, "Edges shared by more than two triangles."))
    t.add(Check("Boundary edges (1 face)", PASS if (counts == 1).sum() == 0 else FAIL, 0, int((counts == 1).sum()),
                explanation="Edges shared by a single triangle."))
    dup = duplicate_faces(m)
    t.add(Check("Duplicate faces", PASS if len(dup) == 0 else FAIL, 0, int(len(dup)), None, None,
                _locs(m.triangles_center[dup]) if len(dup) else None, "Same triangle stored more than once."))
    deg = degenerate_faces(m)
    t.add(Check("Degenerate / zero-area triangles", PASS if len(deg) == 0 else WARNING, 0, int(len(deg)), None, None,
                _locs(m.triangles_center[deg]) if len(deg) else None, "", critical=False))
    # face orientation consistency per edge: each interior edge must appear once in each direction
    e_dir = m.edges
    uniq_dir, cnt_dir = np.unique(e_dir, axis=0, return_counts=True)
    flipped = int((cnt_dir > 1).sum())
    t.add(Check("Face orientation (directed edge reuse)", PASS if flipped == 0 else FAIL, 0, flipped,
                explanation="A directed edge used twice means two adjacent faces disagree on orientation."))
    # manifold3d kernel check
    try:
        import manifold3d as mf
        mm = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
        st = str(mm.status())
        ok = st.endswith("NoError")
        t.add(Check("Manifold kernel acceptance", PASS if ok else FAIL, "NoError", st.split(".")[-1],
                    explanation="manifold3d refuses meshes that are not 2-manifold and closed."))
        t.details["manifold_volume"] = float(mm.volume()) if ok else None
    except Exception as e:
        t.add(Check("Manifold kernel acceptance", WARNING, "NoError", None, explanation=f"manifold3d unavailable: {e}", critical=False))
    # overlapping / intersecting shells
    bodies = m.split(only_watertight=False)
    if len(bodies) > 1:
        overlaps = []
        try:
            import manifold3d as mf
            ms = []
            for b in bodies:
                x = mf.Manifold(mf.Mesh(vert_properties=np.asarray(b.vertices, np.float32), tri_verts=np.asarray(b.faces, np.uint32)))
                ms.append(x)
            for i in range(len(ms)):
                for j in range(i + 1, len(ms)):
                    v = (ms[i] ^ ms[j]).volume()
                    if v > 1e-6:
                        overlaps.append((i, j, float(v)))
        except Exception as e:
            log.warning(f"overlap check failed: {e}")
        t.add(Check("Overlapping / intersecting shells", WARNING if overlaps else PASS, 0, len(overlaps), None, None,
                    [np.round(bodies[i].centroid, 3).tolist() for i, _, _ in overlaps[:10]] or None,
                    "Shells occupying the same space: slicers may union or mis-handle them." +
                    (f" Pairs (i,j,overlap mm^3): {overlaps[:10]}" if overlaps else ""), critical=False))
        t.add(Check("Connected components", WARNING, 1, len(bodies), explanation="Multiple components require investigation.", critical=False))
    t.finalize("Mesh topology checked for manifoldness.")
    return t
