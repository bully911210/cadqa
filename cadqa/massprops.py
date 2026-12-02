"""Mass properties: volume, mass, centre of gravity, inertia and (for rotating parts) static unbalance.

Always run and non-critical: it reports numbers. It only becomes a pass/fail check when the spec gives
rotation.max_unbalance_gmm. Mass is for a fully solid part (100% infill); the slicer reports the printed filament mass.
"""
from __future__ import annotations

import math

import numpy as np

from .core import Check, TestResult, PASS, FAIL, WARNING, to_mm
from . import model as M


def cad_properties(solid):
    """Exact volume (mm^3), centre of gravity (mm) and inertia tensor about the CG per unit density (mm^5) via OCP GProp."""
    from OCP.GProp import GProp_GProps
    from OCP.BRepGProp import BRepGProp
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(solid.wrapped, props)
    c = props.CentreOfMass()
    I = props.MatrixOfInertia()        # about the centre of mass, density 1
    J = np.array([[I.Value(i, j) for j in range(1, 4)] for i in range(1, 4)])
    return float(props.Mass()), np.array([c.X(), c.Y(), c.Z()]), J


def mesh_properties(mesh):
    """Volume, CG and inertia (density 1) from a triangle mesh; only meaningful for a closed, consistently wound mesh."""
    m = mesh.copy()
    m.density = 1.0
    return float(m.volume), np.asarray(m.center_mass, float), np.asarray(m.moment_inertia, float), bool(m.is_watertight)


def run_mass_properties(md, material, spec):
    t = TestResult("mass_properties", critical=False)
    spec = spec or {}
    unit = spec.get("units", "mm")
    dens = (material or {}).get("density_g_cm3")
    if md.has_cad:
        vol, cg, J = cad_properties(md.solid)
        method = "Exact CAD solid integration (OpenCASCADE BRepGProp)"
        closed = True
    elif md.mesh is not None:
        vol, cg, J, closed = mesh_properties(md.mesh)
        method = "Triangle mesh integration (no CAD solid)"
    else:
        t.add(Check("Mass properties", WARNING, "computed", None, explanation="No geometry available.", critical=False))
        return t.finalize("No geometry.")
    t.add(Check("Volume", PASS if closed else WARNING, "reported", round(vol, 4), None, None, None,
                method + ("" if closed else ". Mesh is not watertight: volume and CG are unreliable."), critical=False))
    mass = vol * dens / 1000.0 if dens else None
    t.add(Check("Mass (solid, 100% infill)", PASS if mass is not None else WARNING, "reported",
                round(mass, 4) if mass is not None else None, None, None, None,
                f"Volume x density {dens} g/cm³." if dens else "Material density_g_cm3 not given; mass not computed.", critical=False))
    t.add(Check("Centre of gravity", PASS, "reported", cg.round(4).tolist(), None, None, cg.round(4).tolist(),
                "Model frame, mm.", critical=False))
    det = {"method": method, "volume_mm3": vol, "density_g_cm3": dens, "mass_g": mass, "cg_mm": cg.tolist(),
           "inertia_about_cg_g_mm2": (J * dens / 1000.0).tolist() if dens else None,
           "note": "Mass is for a fully solid part (100% infill). The slicer test reports the filament actually printed."}
    rot = spec.get("rotation")
    if rot:
        ax = M._unit(rot.get("axis", [0, 0, 1]))
        org = np.asarray(to_mm(rot.get("origin", [0, 0, 0]), rot.get("unit", unit)), float)
        v = cg - org
        radial = v - np.dot(v, ax) * ax
        e = float(np.linalg.norm(radial))
        foot = org + np.dot(v, ax) * ax
        det.update({"rotation_axis": ax.tolist(), "rotation_origin_mm": org.tolist(), "cg_offset_mm": e})
        t.add(Check("CG offset from rotation axis", PASS, "reported", round(e, 5), None, None, foot.round(4).tolist(),
                    "Perpendicular distance from the centre of gravity to the rotation axis.", critical=False))
        if mass is None:
            t.add(Check("Static unbalance", WARNING, "computed", None, explanation="Needs material density.", critical=False))
        else:
            U = mass * e                                            # g.mm
            det["static_unbalance_gmm"] = U
            lim = rot.get("max_unbalance_gmm")
            if lim is None:
                t.add(Check("Static unbalance", PASS, "reported (no limit given)", round(U, 4), None, None, foot.round(4).tolist(),
                            f"m x e = {mass:.4g} g x {e:.4g} mm.", critical=False))
            else:
                t.add(Check("Static unbalance", PASS if U <= lim + 1e-12 else FAIL, f"≤{lim} g·mm", round(U, 4), f"≤{lim}",
                            round(U - lim, 4), foot.round(4).tolist(), f"m x e = {mass:.4g} g x {e:.4g} mm.", critical=True))
            if rot.get("rpm"):
                om = rot["rpm"] * 2 * math.pi / 60
                Fc = (U * 1e-6) * om ** 2                           # g.mm -> kg.m
                det.update({"rpm": rot["rpm"], "centrifugal_force_N": Fc})
                t.add(Check(f"Unbalance force at {rot['rpm']} rpm", PASS, "reported", round(Fc, 5), None, None, foot.round(4).tolist(),
                            f"F = m e ω² with ω = {om:.4g} rad/s; rotating radial load on the bearings/shaft.", critical=False))
    t.details.update(det)
    s = f"V {vol:.1f} mm³" + (f", m {mass:.2f} g" if mass is not None else "") + f", CG {np.round(cg, 3).tolist()}"
    if "static_unbalance_gmm" in det:
        s += f", unbalance {det['static_unbalance_gmm']:.3g} g·mm"
    return t.finalize(s + ".")
