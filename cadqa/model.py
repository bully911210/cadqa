"""Model loading (STEP / CadQuery script / STL / 3MF), export, and CAD feature queries."""
from __future__ import annotations

import importlib.util
import os
import runpy
import numpy as np

from .core import log

try:
    import cadquery as cq
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    HAVE_CQ = True
except Exception:  # pragma: no cover
    cq = None
    HAVE_CQ = False

import trimesh


class Model:
    """Holds the CAD solid (if available) and the exported mesh that downstream tests inspect."""

    def __init__(self, name, solid=None, mesh=None, source=None, method="unknown", params=None):
        self.name = name
        self.solid = solid            # cadquery Shape or None (mesh-only input)
        self.mesh = mesh              # trimesh.Trimesh (exported or loaded)
        self.source = source
        self.method = method          # "STEP", "CadQuery script", "mesh"
        self.params = params or {}
        self.mesh_path = None
        self.export_tolerance = None
        self.orientation = np.eye(4)  # print orientation transform applied for printability tests
        self.orientation_label = "as modelled (+Z up)"

    @property
    def has_cad(self):
        return self.solid is not None

    # ---------- export ----------
    def export_mesh(self, path, tolerance=0.01, angular_tolerance=0.1):
        """Export the CAD solid to STL/3MF and reload it exactly as a slicer would see it."""
        if not self.has_cad:
            if self.mesh is None:
                raise RuntimeError("No geometry to export")
            self.mesh.export(path)
        else:
            cq.exporters.export(self.solid, path, tolerance=tolerance, angularTolerance=angular_tolerance)
            self.export_tolerance = tolerance
        self.mesh_path = path
        self.mesh = load_mesh(path, process=False)
        return path

    def oriented_mesh(self):
        m = self.mesh.copy()
        m.apply_transform(self.orientation)
        return m


def load_mesh(path, process=False):
    m = trimesh.load(path, force="mesh", process=process)
    if isinstance(m, trimesh.Scene):
        m = trimesh.util.concatenate(list(m.geometry.values()))
    return m


def load_model(path, params=None, name=None):
    """Load a STEP file, CadQuery script (must define `result` and optionally PARAMS), or STL/3MF/OBJ."""
    ext = os.path.splitext(path)[1].lower()
    name = name or os.path.splitext(os.path.basename(path))[0]
    if ext in (".step", ".stp"):
        if not HAVE_CQ:
            raise RuntimeError("cadquery not installed; cannot read STEP")
        shp = cq.importers.importStep(path).val()
        shp = _as_single(shp)
        return Model(name, solid=shp, source=path, method="STEP import (OpenCASCADE)")
    if ext == ".py":
        if not HAVE_CQ:
            raise RuntimeError("cadquery not installed; cannot run CadQuery script")
        shp, used = run_cq_script(path, params)
        return Model(name, solid=shp, source=path, method="CadQuery parametric script", params=used)
    if ext in (".stl", ".3mf", ".obj", ".ply", ".off"):
        m = load_mesh(path, process=False)
        md = Model(name, mesh=m, source=path, method="mesh file (no CAD solid)")
        md.mesh_path = path
        return md
    raise ValueError(f"Unsupported model format: {ext}")


def run_cq_script(path, params=None):
    """Run a CadQuery script. Scripts expose PARAMS (dict) and build(params) -> shape, or set `result`."""
    ns = runpy.run_path(path, run_name="cadqa_model")
    used = dict(ns.get("PARAMS", {}))
    if params:
        used.update(params)
    if "build" in ns:
        res = ns["build"](used)
    elif "result" in ns:
        if params:
            log.warning("Script has no build(params); parameter overrides ignored")
        res = ns["result"]
    else:
        raise RuntimeError("CadQuery script must define build(params) or `result`")
    return _as_single(res), used


def _as_single(res):
    if hasattr(res, "val") and hasattr(res, "vals"):
        vals = res.vals()
        shapes = [v for v in vals if hasattr(v, "wrapped")]
        if len(shapes) == 1:
            return shapes[0]
        return cq.Compound.makeCompound(shapes)
    return res


# ---------------- CAD feature queries ----------------

def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def bbox(solid):
    b = solid.BoundingBox(tolerance=1e-4)
    return np.array([b.xmin, b.ymin, b.zmin]), np.array([b.xmax, b.ymax, b.zmax])


def cylinders(solid):
    """Return cylindrical faces with axis, radius, hole/boss flag, axial span."""
    out = []
    for f in solid.Faces():
        if f.geomType() != "CYLINDER":
            continue
        cyl = BRepAdaptor_Surface(f.wrapped).Cylinder()
        ax = cyl.Axis()
        loc = np.array([ax.Location().X(), ax.Location().Y(), ax.Location().Z()])
        d = _unit([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        rad = cyl.Radius()
        c = np.array(f.Center().toTuple())
        # sample a point on the face and its outward normal to decide hole (normal toward axis) vs boss
        p = np.array(f.positionAt(0.5, 0.5).toTuple()) if hasattr(f, "positionAt") else c
        n = np.array(f.normalAt(f.positionAt(0.5, 0.5) if hasattr(f, "positionAt") else None).toTuple())
        radial = (p - loc) - np.dot(p - loc, d) * d
        is_hole = float(np.dot(n, radial)) < 0
        verts = np.array([v.toTuple() for v in f.Vertices()]) if f.Vertices() else np.array([c])
        ts = (verts - loc) @ d
        out.append({"face": f, "axis_point": loc, "axis": d, "radius": rad, "is_hole": is_hole,
                    "tmin": float(ts.min()), "tmax": float(ts.max()), "area": f.Area()})
    return out


def group_cylinders(cyls, tol=1e-4):
    """Merge split cylinder faces that share axis line and radius (OCC often splits holes in halves)."""
    groups = []
    for c in cyls:
        for g in groups:
            if (g["is_hole"] == c["is_hole"] and abs(g["radius"] - c["radius"]) < tol
                    and abs(abs(np.dot(g["axis"], c["axis"])) - 1) < 1e-6
                    and line_distance(g["axis_point"], g["axis"], c["axis_point"]) < 1e-3):
                # re-project to g axis
                d = g["axis"]
                ts = [np.dot(c["axis_point"] - g["axis_point"], d) + s * np.dot(c["axis"], d) for s in (c["tmin"], c["tmax"])]
                g["tmin"] = min(g["tmin"], *ts)
                g["tmax"] = max(g["tmax"], *ts)
                g["faces"].append(c["face"])
                g["area"] += c["area"]
                break
        else:
            g = dict(c)
            g["faces"] = [c["face"]]
            groups.append(g)
    return groups


def line_distance(p0, d, q):
    """Perpendicular distance from point q to the line (p0, d)."""
    v = np.asarray(q, float) - np.asarray(p0, float)
    return float(np.linalg.norm(v - np.dot(v, d) * d))


def find_cylinder(solid, near, axis, want_hole=True, radius_hint=None):
    """Pick the cylindrical feature whose axis line passes closest to `near` with matching orientation."""
    axis = _unit(axis)
    groups = [g for g in group_cylinders(cylinders(solid))
              if g["is_hole"] == want_hole and abs(abs(np.dot(g["axis"], axis)) - 1) < 1e-3]
    if not groups:
        return None
    def score(g):
        s = line_distance(g["axis_point"], g["axis"], near)
        t = float(np.dot(np.asarray(near, float) - g["axis_point"], g["axis"]))
        s += max(g["tmin"] - t, 0.0, t - g["tmax"])          # prefer cylinders that span the selected point axially
        if radius_hint:
            s += 0.25 * abs(g["radius"] - radius_hint)
        return s
    g = min(groups, key=score)
    g = dict(g)
    g["position_error"] = line_distance(g["axis_point"], g["axis"], near)
    # axis point closest to `near` projected (centre coordinates)
    v = np.asarray(near, float) - g["axis_point"]
    g["centre"] = g["axis_point"] + np.dot(v, g["axis"]) * g["axis"]
    g["depth"] = g["tmax"] - g["tmin"]
    return g


def find_plane(solid, normal, near):
    """Planar face whose outward normal matches `normal` and whose centre is closest to `near`."""
    normal = _unit(normal)
    best, bd = None, 1e18
    vtx = cq.Vertex.makeVertex(*[float(x) for x in near])
    for f in solid.Faces():
        if f.geomType() != "PLANE":
            continue
        n = np.array(f.normalAt().toTuple())
        if np.dot(n, normal) < 0.999:
            continue
        # true point-to-face distance (an annulus centroid can sit in its own hole, so centroids mislead)
        d = f.distance(vtx)
        if d < bd:
            best, bd = f, d
    if best is None:
        return None
    return {"face": best, "normal": np.array(best.normalAt().toTuple()), "centre": np.array(best.Center().toTuple()),
            "area": best.Area(), "match_distance": bd}


def transform_solid(solid, T):
    """Apply a rigid 4x4 transform to a CadQuery shape via OCC gp_Trsf."""
    from OCP.gp import gp_Trsf
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    T = np.asarray(T, float)
    if np.allclose(T, np.eye(4)):
        return solid
    tr = gp_Trsf()
    tr.SetValues(*[float(T[i, j]) for i in range(3) for j in range(4)])
    return cq.Shape.cast(BRepBuilderAPI_Transform(solid.wrapped, tr, True).Shape())
