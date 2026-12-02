"""PART 10: structural analysis with Gmsh (tet10 mesh) + CalculiX (static linear, orthotropic print-aware material).

Runs ONLY when material properties, loads and constraints are explicitly supplied. Otherwise NOT RUN.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import numpy as np

from .core import Check, TestResult, PASS, FAIL, WARNING, NOT_RUN, not_run, to_mm, log
from . import model as M

REQUIRED = ["loads", "constraints"]


def find_ccx():
    for c in ("ccx", "ccx_2.21", "ccx_2.22", "calculix", r"C:\Program Files\CalculiX\ccx.exe"):
        p = shutil.which(c) or (c if os.path.isfile(c) else None)
        if p:
            return p
    return None


def resolve_material(sspec, material_cfg):
    """Explicit properties win. Library values only if the user explicitly accepts them."""
    mat = sspec.get("material")
    if isinstance(mat, dict) and all(k in mat for k in ("E_xy_MPa", "poisson", "tensile_strength_xy_MPa")):
        src = mat.get("source", "supplied in structural spec")
        m = dict(mat)
    elif sspec.get("accept_library_properties") and material_cfg.get("mechanical_typical"):
        m = dict(material_cfg["mechanical_typical"])
        src = "material library typical values (explicitly accepted by the user): " + m.get("source", "")
    else:
        return None, "Material properties not supplied (give E_xy_MPa, poisson, tensile_strength_xy_MPa, or set accept_library_properties: true)."
    m.setdefault("E_z_MPa", m["E_xy_MPa"])
    m.setdefault("tensile_strength_z_MPa", m["tensile_strength_xy_MPa"])
    m.setdefault("G_MPa", m["E_xy_MPa"] / (2 * (1 + m["poisson"])))
    m["source"] = src
    return m, None


def run_structural(model, sspec, material_cfg, outdir, mesh_size=None, order=2):
    if not sspec:
        return not_run("structural", "No structural requirements supplied: loads, constraints and material are unknown, "
                                     "so no strength claim is made.", critical=False)
    missing = [k for k in REQUIRED if not sspec.get(k)]
    if "loads" in missing and sspec.get("centrifugal"):
        missing.remove("loads")
    if not sspec.get("material") and not sspec.get("accept_library_properties"):
        missing.append("material")
    critical = bool(sspec.get("required", False))
    if missing:
        return not_run("structural", f"Missing essential inputs: {missing}. Structural analysis NOT RUN; nothing assumed.", critical)
    if not model.has_cad:
        return not_run("structural", "FEA needs the CAD solid (STEP/CadQuery).", critical)
    mat, err = resolve_material(sspec, material_cfg)
    if err:
        return not_run("structural", err, critical)
    ccx = find_ccx()
    try:
        import gmsh  # noqa
    except Exception:
        gmsh = None
    if not ccx or gmsh is None:
        return not_run("structural", f"Solver chain unavailable (ccx={bool(ccx)}, gmsh={gmsh is not None}).", critical)
    os.makedirs(outdir, exist_ok=True)
    step = os.path.join(outdir, "fea_geom.step")
    # geometry in print orientation so Z = build direction (layer axis)
    import cadquery as cq
    T = model.orientation
    solid = M.transform_solid(model.solid, T)
    cq.exporters.export(solid, step)
    lo, hi = M.bbox(solid)
    size = mesh_size or sspec.get("mesh_size_mm") or max(min(hi - lo) / 4, 0.5)
    unit = sspec.get("units", "mm")
    try:
        sol = _solve_static(ccx, outdir, solid, step, sspec, mat, material_cfg, T, unit, size, order, "fea_job")
    except _SetupError as e:
        return _fail_setup(str(e), critical)
    nodes, tets, tris, fixed, cload = sol["nodes"], sol["tets"], sol["tris"], sol["fixed"], sol["cload"]
    disp, stress, centrif, loads_desc, cons_desc = sol["disp"], sol["stress"], sol["centrif"], sol["loads_desc"], sol["cons_desc"]
    conv = None
    if sspec.get("convergence"):
        conv = _convergence(ccx, outdir, solid, step, sspec, mat, material_cfg, T, unit, size, order, sol)
    umag = np.linalg.norm(disp[:, 1:4], axis=1)
    iu = int(np.argmax(umag))
    s = stress[:, 2:8]   # sxx syy szz sxy sxz syz
    vm = np.sqrt(0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2)
                 + 3 * (s[:, 3] ** 2 + s[:, 4] ** 2 + s[:, 5] ** 2))
    ivm = int(np.argmax(vm))
    szz_t = float(max(s[:, 2].max(), 0.0))
    sf_xy = mat["tensile_strength_xy_MPa"] / vm[ivm] if vm[ivm] > 0 else math.inf
    sf_z = mat["tensile_strength_z_MPa"] / szz_t if szz_t > 0 else math.inf
    sf = min(sf_xy, sf_z)
    req_sf = sspec.get("required_safety_factor", 2.0)
    max_disp = sspec.get("max_displacement_mm")
    nid_u = int(disp[iu, 0])
    elem = int(stress[ivm, 0])
    el_nodes = tets[elem]
    loc_vm = nodes[el_nodes[:4]].mean(axis=0)
    # nodal fields for the results sheet (element-mean stresses averaged to nodes)
    ne = len(tets)
    eid = stress[:, 0].astype(int)
    cnt = np.bincount(eid, minlength=ne).clip(min=1)
    e_vm = np.bincount(eid, weights=vm, minlength=ne) / cnt
    e_zz = np.bincount(eid, weights=s[:, 2], minlength=ne) / cnt
    nn = len(nodes)
    e_s = np.stack([np.bincount(eid, weights=s[:, c], minlength=ne) / cnt for c in range(6)], axis=1)
    acc_vm, acc_zz, acc_n = np.zeros(nn), np.zeros(nn), np.zeros(nn)
    acc_s = np.zeros((nn, 6))
    for k in range(tets.shape[1]):
        np.add.at(acc_vm, tets[:, k], e_vm)
        np.add.at(acc_zz, tets[:, k], e_zz)
        np.add.at(acc_s, tets[:, k], e_s)
        np.add.at(acc_n, tets[:, k], 1)
    acc_n = acc_n.clip(min=1)
    S6 = acc_s / acc_n[:, None]
    sig = np.zeros((nn, 3, 3))
    sig[:, 0, 0], sig[:, 1, 1], sig[:, 2, 2] = S6[:, 0], S6[:, 1], S6[:, 2]
    sig[:, 0, 1] = sig[:, 1, 0] = S6[:, 3]
    sig[:, 0, 2] = sig[:, 2, 0] = S6[:, 4]
    sig[:, 1, 2] = sig[:, 2, 1] = S6[:, 5]
    principal = np.linalg.eigvalsh(sig)            # ascending: s3, s2, s1
    Exy, Ez, nu, G = mat["E_xy_MPa"], mat["E_z_MPa"], mat["poisson"], mat["G_MPa"]
    Gz = mat.get("G_z_MPa", G * Ez / Exy)
    Sc = np.array([[1 / Exy, -nu / Exy, -nu / Exy, 0, 0, 0], [-nu / Exy, 1 / Exy, -nu / Exy, 0, 0, 0],
                   [-nu / Exy, -nu / Exy, 1 / Ez, 0, 0, 0], [0, 0, 0, 1 / G, 0, 0], [0, 0, 0, 0, 1 / Gz, 0], [0, 0, 0, 0, 0, 1 / Gz]])
    eps = S6 @ Sc.T                                  # engineering strains
    e_eq = np.sqrt(2 / 3 * ((eps[:, 0] ** 2 + eps[:, 1] ** 2 + eps[:, 2] ** 2) + 0.5 * (eps[:, 3] ** 2 + eps[:, 4] ** 2 + eps[:, 5] ** 2)))
    nvm = acc_vm / acc_n
    nzz = acc_zz / acc_n
    with np.errstate(divide="ignore"):
        sf_field = np.minimum(np.where(nvm > 0, mat["tensile_strength_xy_MPa"] / nvm, 99),
                              np.where(nzz > 0, mat["tensile_strength_z_MPa"] / nzz, 99)).clip(max=99)
    u_nodal = np.zeros((nn, 3))
    u_nodal[disp[:, 0].astype(int)] = disp[:, 1:4]
    fields = os.path.join(outdir, "fea_fields.npz")
    extra = {}
    if sol.get("s6_extrap") is not None:
        extra["s6_extrap"] = sol["s6_extrap"]
    modal_res = buck_res = None
    if sspec.get("modal"):
        modal_res = _run_modal(ccx, outdir, nodes, tets, fixed, mat, order, material_cfg, sspec, centrif=None)
        if centrif is not None and modal_res and "error" not in modal_res:
            spun = _run_modal(ccx, outdir, nodes, tets, fixed, mat, order, material_cfg, sspec, centrif=centrif, tag="spun")
            if spun and "error" not in spun:
                modal_res["campbell"] = _southwell(modal_res, spun, nodes, centrif, sspec["centrifugal"]["rpm"])
                spun.pop("shape", None)
                spun.pop("shapes", None)
        if modal_res:
            modal_res.pop("shapes", None)
        if modal_res and modal_res.get("shape") is not None:
            extra["mode1"] = modal_res.pop("shape")
    if sspec.get("buckling"):
        buck_res = _run_buckle(ccx, outdir, nodes, tets, fixed, cload, mat, order)
    np.savez_compressed(fields, nodes=nodes, tris=tris[:, :3], vm=nvm, szz=nzz, u=u_nodal, s6=S6,
                        s1=principal[:, 2], s3=principal[:, 0], strain_eq=e_eq, sf=sf_field,
                        fixed=np.array(sorted(fixed)), loaded=np.array(sorted(cload.keys())), **extra)
    t = TestResult("structural", critical=critical)
    t.artifacts["fea_fields"] = fields
    t.add(Check("Safety factor vs printed strength", PASS if sf >= req_sf else FAIL, f"≥{req_sf}", round(sf, 3), None, None,
                loc_vm.round(3).tolist(),
                f"min(XY: {mat['tensile_strength_xy_MPa']}/{vm[ivm]:.2f} MPa von Mises = {sf_xy:.2f}, "
                f"Z layer-adhesion: {mat['tensile_strength_z_MPa']}/{szz_t:.2f} MPa σzz = {sf_z:.2f}).", critical))
    if max_disp is not None:
        t.add(Check("Maximum displacement", PASS if umag[iu] <= max_disp else FAIL, f"≤{max_disp} mm", float(umag[iu]),
                    None, None, nodes[nid_u].round(3).tolist(), "", critical))
    else:
        t.add(Check("Maximum displacement", PASS, "reported (no limit given)", float(umag[iu]), None, None,
                    nodes[nid_u].round(3).tolist(), "No displacement limit specified.", False))
    if conv is not None:
        if "error" in conv:
            t.add(Check("Mesh convergence", WARNING, "second solve with mesh size / 1.5", None,
                        explanation="Refined solve failed: " + conv["error"], critical=False))
        else:
            ok_u = conv["disp_change_pct"] <= conv["max_disp_change_pct"]
            ok_s = conv["stress_change_pct"] <= conv["max_stress_change_pct"]
            expl = (f"Max displacement {conv['coarse']['max_displacement_mm']:.5g} mm (h = {conv['coarse']['mesh_size_mm']:.4g} mm, "
                    f"{conv['coarse']['nodes']} nodes) vs {conv['fine']['max_displacement_mm']:.5g} mm (h = {conv['fine']['mesh_size_mm']:.4g} mm, "
                    f"{conv['fine']['nodes']} nodes): change {conv['disp_change_pct']:.2f}%. Max von Mises {conv['coarse']['max_von_mises_MPa']:.4g} "
                    f"vs {conv['fine']['max_von_mises_MPa']:.4g} MPa: change {conv['stress_change_pct']:.2f}%.")
            if not ok_u:
                expl += f" Displacement changed by more than {conv['max_disp_change_pct']}%: the mesh is too coarse; reduce mesh_size_mm."
            if not ok_s:
                expl += (f" Peak stress changed by more than {conv['max_stress_change_pct']}%: peak stress at a sharp corner or at a constraint "
                         "may not converge (a stress singularity); judge strength away from such points or add a fillet.")
            t.add(Check("Mesh convergence", PASS if ok_u and ok_s else WARNING,
                        f"displacement change ≤{conv['max_disp_change_pct']}%, stress change ≤{conv['max_stress_change_pct']}%",
                        f"Δu {conv['disp_change_pct']:.2f}%, Δσ {conv['stress_change_pct']:.2f}%", None, round(conv["disp_change_pct"], 3),
                        conv["fine"].get("max_von_mises_location"), expl, critical=False))
    if modal_res is not None:
        if "error" in modal_res:
            t.add(Check("Modal analysis", WARNING, "solved", None, explanation=modal_res["error"], critical=False))
        else:
            fmin = sspec["modal"].get("min_frequency_hz") if isinstance(sspec["modal"], dict) else None
            f1 = modal_res["frequencies_hz"][0]
            t.add(Check("First natural frequency", (PASS if f1 >= fmin else FAIL) if fmin else PASS,
                        f"≥{fmin} Hz" if fmin else "reported", round(f1, 2), None, None, None,
                        f"Modes (Hz): {[round(x, 1) for x in modal_res['frequencies_hz']]}. Constrained as in the static case; "
                        f"density {modal_res['density_g_cm3']} g/cm³.", critical if fmin else False))
    if modal_res and modal_res.get("campbell"):
        cb = modal_res["campbell"]
        gc = cb.get("governing_critical_rpm")
        mreq = sspec["modal"].get("critical_speed_margin_min", 1.5) if isinstance(sspec["modal"], dict) else 1.5
        if gc:
            mg = gc / cb["design_rpm"]
            t.add(Check("Spinning-disc critical speed (flap)", PASS if mg >= mreq else FAIL, f"≥{mreq} x {cb['design_rpm']} rpm",
                        f"{gc} rpm", None, round(mg, 3), None,
                        "Southwell critical speed of the lowest backward travelling wave (n ≥ 2 nodal diameters) excited by a fixed jet. "
                        + "; ".join(f"n={r['nodal_diameters']}: {r.get('critical_rpm', '-')} rpm" for r in cb["rows"]), critical))
    if buck_res is not None:
        if "error" in buck_res:
            t.add(Check("Linear buckling", WARNING, "solved", None, explanation=buck_res["error"], critical=False))
        else:
            req_b = sspec.get("buckling_factor_min", 3.0)
            bf = buck_res["factors"][0]
            t.add(Check("Linear buckling load factor", PASS if bf >= req_b else FAIL, f"≥{req_b}", round(bf, 3), None, None, None,
                        "Applied load x factor = predicted elastic buckling load (linear eigenvalue, no imperfections).",
                        critical))
    t.details.update({
        "modal": modal_res, "buckling": buck_res, "convergence": conv,
        "max_principal_MPa": float(principal[:, 2].max()), "min_principal_MPa": float(principal[:, 0].min()),
        "max_equivalent_strain": float(e_eq.max()),
        "solver": "Gmsh tet{} + CalculiX static".format(10 if order == 2 else 4),
        "material_used": mat, "loads": loads_desc, "constraints": cons_desc,
        "contact": sspec.get("contact", "none (bonded single body)"),
        "required_safety_factor": req_sf, "safety_factor": float(sf),
        "max_von_mises_MPa": float(vm[ivm]), "max_sigma_zz_tension_MPa": szz_t,
        "max_displacement_mm": float(umag[iu]), "mesh_size_mm": size, "nodes": int(len(nodes)), "elements": int(len(tets)),
        "orientation": model.orientation_label,
        "assumptions": ["Linear elastic, small deflection, static load.",
                        "Printed part modelled as solid orthotropic continuum (E_z for build axis); infill, voids and perimeter/infill "
                        "interfaces NOT modelled. Results are optimistic for sparse infill.",
                        "Failure criteria: von Mises vs XY tensile strength; tensile σzz vs layer-adhesion strength.",
                        "Stress at sharp re-entrant corners or point constraints may be singular and mesh-dependent."],
        "limitations": "A simulation PASS is not a certification of safety. Physical testing and engineering review are recommended "
                       "wherever failure matters.",
    })
    t.finalize(f"σvm max {vm[ivm]:.2f} MPa, δmax {umag[iu]:.3f} mm, SF {sf:.2f} (required {req_sf}).")
    return t


class _SetupError(Exception):
    pass


def _von_mises(stress):
    s = stress[:, 2:8]
    return np.sqrt(0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2)
                   + 3 * (s[:, 3] ** 2 + s[:, 4] ** 2 + s[:, 5] ** 2))


def _solve_static(ccx, outdir, solid, step, sspec, mat, material_cfg, T, unit, size, order, jobname):
    """Mesh, apply constraints and loads, write the deck and run the static CalculiX solve. Raises _SetupError."""
    job = os.path.join(outdir, jobname)
    nodes, tets, tris = _mesh(step, size, order)
    # constraints
    fixed = set()
    cons_desc = []
    for c in sspec["constraints"]:
        sel, info = _select_nodes(solid, c, nodes, tris, unit, T)
        if sel is None or len(sel) == 0:
            raise _SetupError(f"Constraint {_sel_label(c)} not found")
        fixed |= set(sel.tolist())
        cons_desc.append({"type": c.get("type", "fixed"), **_sel_entry(c), "nodes": int(len(sel)), **info})
    # loads (consistent nodal forces for 6-node triangles: corners 0, midsides 1/3)
    cload = {}
    loads_desc = []
    for ld in sspec.get("loads") or []:
        tri_sel, info = _select_tris(solid, ld, nodes, tris, unit, T)
        if tri_sel is None or len(tri_sel) == 0:
            raise _SetupError(f"Load {_sel_label(ld)} not found")
        areas = np.array([_tri_area(nodes, tr) for tr in tri_sel])
        A = areas.sum()
        if "cylinder" in ld and "pressure_MPa" in ld:
            # pressure on a curved face: each triangle is pushed along its own normal, into the material
            shares = _cyl_pressure_forces(nodes, tri_sel, info["_g"], ld["pressure_MPa"])
            F = shares.sum(axis=0)
            ld = dict(ld, force_N=(np.linalg.inv(T[:3, :3]) @ F).round(3).tolist())
        elif "pressure_MPa" in ld:
            fr = _face_frame(solid, ld["face"], unit, T)
            F = -fr[1] * ld["pressure_MPa"] * A          # pushes into the face (against its outward normal)
            ld = dict(ld, force_N=(np.linalg.inv(T[:3, :3]) @ F).round(3).tolist())
            shares = np.outer(areas / A, F)
        else:
            F = T[:3, :3] @ np.asarray(ld["force_N"], float)
            shares = np.outer(areas / A, F)
        for tr, share in zip(tri_sel, shares):
            ids = tr[3:6] if len(tr) == 6 else tr[:3]
            w = 1 / 3
            for nid in ids:
                cload[nid] = cload.get(nid, 0) + share * w
        info = {k: v for k, v in info.items() if not k.startswith("_")}
        loads_desc.append({**_sel_entry(ld), "force_N": ld["force_N"], "area_mm2": round(float(A), 3),
                           **({"pressure_MPa": ld["pressure_MPa"]} if "pressure_MPa" in ld else {}), **info})
    centrif = None
    dens = mat.get("density_g_cm3") or material_cfg.get("density_g_cm3")
    if sspec.get("centrifugal"):
        cf = sspec["centrifugal"]
        if not dens:
            raise _SetupError("Centrifugal load needs material density.")
        om = cf["rpm"] * 2 * math.pi / 60
        ax = T[:3, :3] @ M._unit(cf.get("axis", [0, 0, 1]))
        org = (T @ np.append(np.asarray(cf.get("origin", [0, 0, 0]), float), 1))[:3]
        centrif = (om ** 2, org, ax)
        loads_desc.append({"centrifugal_rpm": cf["rpm"], "axis": cf.get("axis", [0, 0, 1]), "origin": cf.get("origin", [0, 0, 0])})
    _write_inp(job + ".inp", nodes, tets, fixed, cload, mat, order, density=dens * 1e-9 if centrif else None, centrif=centrif)
    p = subprocess.run([ccx, "-i", os.path.basename(job)], cwd=outdir, capture_output=True, text=True, timeout=1800)
    if p.returncode != 0 or not os.path.exists(job + ".dat"):
        raise _SetupError("CalculiX failed: " + (p.stdout + p.stderr)[-800:])
    disp, stress = _read_dat(job + ".dat")
    if disp is None or stress is None:
        raise _SetupError("Could not parse CalculiX results.")
    return {"nodes": nodes, "tets": tets, "tris": tris, "fixed": fixed, "cload": cload, "disp": disp, "stress": stress,
            "s6_extrap": _read_frd_stress(job + ".frd", len(nodes)),
            "centrif": centrif, "loads_desc": loads_desc, "cons_desc": cons_desc, "mesh_size_mm": size}


def _peaks(sol, T):
    umag = np.linalg.norm(sol["disp"][:, 1:4], axis=1)
    vm = _von_mises(sol["stress"])
    ivm = int(np.argmax(vm))
    loc = sol["nodes"][sol["tets"][int(sol["stress"][ivm, 0])][:4]].mean(axis=0)
    loc = (np.linalg.inv(T) @ np.append(loc, 1))[:3]
    return {"max_displacement_mm": float(umag.max()), "max_von_mises_MPa": float(vm[ivm]),
            "max_von_mises_location": loc.round(3).tolist(), "mesh_size_mm": float(sol["mesh_size_mm"]),
            "nodes": int(len(sol["nodes"])), "elements": int(len(sol["tets"]))}


def _convergence(ccx, outdir, solid, step, sspec, mat, material_cfg, T, unit, size, order, sol):
    """Re-solve the static case with the mesh size divided by `refine` (default 1.5) and compare the peaks."""
    cv = sspec["convergence"] if isinstance(sspec["convergence"], dict) else {}
    refine = float(cv.get("refine", 1.5))
    try:
        fine = _solve_static(ccx, outdir, solid, step, sspec, mat, material_cfg, T, unit, size / refine, order, "fea_job_fine")
    except _SetupError as e:
        return {"error": str(e)}
    a, b = _peaks(sol, T), _peaks(fine, T)

    def pct(x, y):
        return abs(y - x) / abs(y) * 100 if abs(y) > 0 else (0.0 if x == y else math.inf)
    return {"coarse": a, "fine": b, "refine_factor": refine,
            "disp_change_pct": pct(a["max_displacement_mm"], b["max_displacement_mm"]),
            "stress_change_pct": pct(a["max_von_mises_MPa"], b["max_von_mises_MPa"]),
            "max_disp_change_pct": float(cv.get("max_disp_change_pct", 5.0)),
            "max_stress_change_pct": float(cv.get("max_stress_change_pct", 15.0)),
            "note": "Changes are relative to the refined mesh. Reported results (stress maps, safety factor) come from the base mesh."}


def _sel_label(entry):
    return f"cylinder {entry['cylinder']}" if "cylinder" in entry else f"face {entry.get('face')}"


def _sel_entry(entry):
    return {"cylinder": entry["cylinder"]} if "cylinder" in entry else {"face": entry.get("face")}


def _cyl_find(solid, cs, unit, T):
    """Locate a cylindrical CAD face from a selector {near, axis, diameter, kind} given in the model frame."""
    near = np.asarray(to_mm(cs["near"], unit), float)
    axis = M._unit(cs.get("axis", [0, 0, 1]))
    d = to_mm(cs.get("diameter"), unit)
    kind = cs.get("kind", "hole")
    if kind not in ("hole", "boss"):
        raise _SetupError(f"cylinder kind must be 'hole' or 'boss', got {kind!r}")
    near_o = (T @ np.append(near, 1))[:3]
    ax_o = T[:3, :3] @ axis
    return M.find_cylinder(solid, near_o, ax_o, want_hole=(kind == "hole"), radius_hint=d / 2 if d else None)


def _cyl_tri_mask(nodes, tris, g):
    a, p0, R = g["axis"], g["axis_point"], g["radius"]
    tol = max(0.005, 1e-3 * R)
    cp = nodes[tris[:, :3]]                        # (n, 3 corners, xyz)
    v = cp - p0
    t = v @ a
    rad = np.linalg.norm(v - t[..., None] * a, axis=-1)
    on = (np.abs(rad - R) < tol).all(axis=1) & (t >= g["tmin"] - tol).all(axis=1) & (t <= g["tmax"] + tol).all(axis=1)
    n = np.cross(cp[:, 1] - cp[:, 0], cp[:, 2] - cp[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-15
    return on & (np.abs(n @ a) < 0.3)              # a curved-wall facet, not an end-face triangle touching the rim


def _cyl_info(g, T):
    Ti = np.linalg.inv(T)
    a = g["axis"]
    e0 = g["axis_point"] + g["tmin"] * a
    e1 = g["axis_point"] + g["tmax"] * a
    back = lambda p: (Ti @ np.append(p, 1))[:3].round(4).tolist()
    return {"found_diameter_mm": round(2 * g["radius"], 4), "found_axis_ends": [back(e0), back(e1)],
            "found_kind": "hole" if g["is_hole"] else "boss", "_g": g}


def _cyl_pressure_forces(nodes, tri_sel, g, p):
    a, p0 = g["axis"], g["axis_point"]
    cp = nodes[tri_sel[:, :3]]
    n = np.cross(cp[:, 1] - cp[:, 0], cp[:, 2] - cp[:, 0])
    area = 0.5 * np.linalg.norm(n, axis=1)
    n /= (2 * area)[:, None] + 1e-15
    cen = cp.mean(axis=1) - p0
    radial = cen - np.outer(cen @ a, a)
    into = radial if g["is_hole"] else -radial     # bore pressure pushes outward, pressure on a boss pushes inward
    flip = np.sign(np.einsum("ij,ij->i", n, into))
    flip[flip == 0] = 1
    return (n * flip[:, None]) * (p * area)[:, None]


def _select_nodes(solid, entry, nodes, tris, unit, T):
    if "cylinder" in entry:
        g = _cyl_find(solid, entry["cylinder"], unit, T)
        if g is None:
            return None, {}
        sel = tris[_cyl_tri_mask(nodes, tris, g)]
        info = {k: v for k, v in _cyl_info(g, T).items() if not k.startswith("_")}
        return np.unique(sel.ravel()), info
    return _select_face_nodes(solid, entry["face"], nodes, tris, unit, T), {}


def _select_tris(solid, entry, nodes, tris, unit, T):
    if "cylinder" in entry:
        g = _cyl_find(solid, entry["cylinder"], unit, T)
        if g is None:
            return None, {}
        return tris[_cyl_tri_mask(nodes, tris, g)], _cyl_info(g, T)
    return _select_face_tris(solid, entry["face"], nodes, tris, unit, T), {}


def _fail_setup(msg, critical):
    t = TestResult("structural", critical=critical)
    t.add(Check("FEA setup / solve", FAIL if critical else WARNING, "solved", None, explanation=msg, critical=critical))
    return t.finalize("Structural analysis could not be completed.")


def _mesh(step, size, order):
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    try:
        gmsh.model.occ.importShapes(step)
        gmsh.model.occ.synchronize()
        gmsh.option.setNumber("Mesh.CharacteristicLengthMax", size)
        gmsh.option.setNumber("Mesh.CharacteristicLengthMin", size / 4)
        gmsh.option.setNumber("Mesh.Optimize", 1)
        gmsh.option.setNumber("Mesh.SecondOrderLinear", 1)   # straight-sided tet10: no inverted elements on thin curved walls
        gmsh.model.mesh.generate(3)
        if order == 2:
            gmsh.model.mesh.setOrder(2)
        tags, coords, _ = gmsh.model.mesh.getNodes()
        idx = {int(tg): i for i, tg in enumerate(tags)}
        nodes = coords.reshape(-1, 3)
        et = 11 if order == 2 else 4
        ttri = 9 if order == 2 else 2
        _, enodes = gmsh.model.mesh.getElementsByType(et)
        npe = 10 if order == 2 else 4
        tets = np.vectorize(idx.get)(enodes.astype(int)).reshape(-1, npe)
        _, tnodes = gmsh.model.mesh.getElementsByType(ttri)
        tpe = 6 if order == 2 else 3
        tris = np.vectorize(idx.get)(tnodes.astype(int)).reshape(-1, tpe)
    finally:
        gmsh.finalize()
    return nodes, tets, tris


def _face_frame(solid, face_sel, unit, T):
    """Return (plane point, normal, bbox lo, hi) for a planar face selector in the oriented frame."""
    n = M._unit(face_sel["normal"])
    near = np.asarray(to_mm(face_sel["near"], unit), float)
    n_o = T[:3, :3] @ n
    near_o = (T @ np.append(near, 1))[:3]
    pl = M.find_plane(solid, n_o, near_o)
    if pl is None:
        return None
    bb = pl["face"].BoundingBox()
    return pl["centre"], pl["normal"], np.array([bb.xmin, bb.ymin, bb.zmin]), np.array([bb.xmax, bb.ymax, bb.zmax])


def _on_face(pts, fr, tol=1e-3):
    c, n, lo, hi = fr
    d = np.abs((pts - c) @ n)
    inb = np.all((pts >= lo - tol) & (pts <= hi + tol), axis=-1)
    return (d < tol) & inb


def _region(face_sel, pts, T):
    """Optional radial window on a face selector: r_min / r_max about axis through centre (model frame)."""
    if "r_max" not in face_sel and "r_min" not in face_sel:
        return np.ones(len(pts), bool)
    c = (T @ np.append(np.asarray(face_sel.get("centre", [0, 0, 0]), float), 1))[:3]
    a = T[:3, :3] @ M._unit(face_sel.get("axis", [0, 0, 1]))
    v = pts - c
    r = np.linalg.norm(v - np.outer(v @ a, a), axis=1)
    return (r >= face_sel.get("r_min", 0) - 1e-6) & (r <= face_sel.get("r_max", 1e9) + 1e-6)


def _select_face_nodes(solid, face_sel, nodes, tris, unit, T):
    fr = _face_frame(solid, face_sel, unit, T)
    if fr is None:
        return None
    cand = np.unique(tris.ravel())
    ok = _on_face(nodes[cand], fr) & _region(face_sel, nodes[cand], T)
    return cand[ok]


def _select_face_tris(solid, face_sel, nodes, tris, unit, T):
    fr = _face_frame(solid, face_sel, unit, T)
    if fr is None:
        return None
    cp = nodes[tris[:, :3]].reshape(-1, 3)
    corner_ok = (_on_face(cp, fr) & _region(face_sel, cp, T)).reshape(-1, 3).all(axis=1)
    return tris[corner_ok]


def _tri_area(nodes, tr):
    a, b, c = nodes[tr[0]], nodes[tr[1]], nodes[tr[2]]
    return 0.5 * np.linalg.norm(np.cross(b - a, c - a))


def _write_inp(path, nodes, tets, fixed, cload, mat, order, kind="static", density=None, n_modes=6, centrif=None):
    # gmsh tet10 node order -> CalculiX C3D10: gmsh 8,9 swapped (edges 3-4 and 2-4 ordering)
    with open(path, "w") as f:
        f.write("*HEADING\ncadqa static\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(nodes):
            f.write(f"{i + 1}, {x:.9g}, {y:.9g}, {z:.9g}\n")
        if order == 2:
            f.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
            for k, e in enumerate(tets):
                e = e[[0, 1, 2, 3, 4, 5, 6, 7, 9, 8]]
                f.write(f"{k + 1}, " + ", ".join(str(int(v) + 1) for v in e) + "\n")
        else:
            f.write("*ELEMENT, TYPE=C3D4, ELSET=EALL\n")
            for k, e in enumerate(tets):
                f.write(f"{k + 1}, " + ", ".join(str(int(v) + 1) for v in e) + "\n")
        f.write("*NSET, NSET=FIX\n")
        fl = sorted(fixed)
        for i in range(0, len(fl), 12):
            f.write(", ".join(str(v + 1) for v in fl[i:i + 12]) + "\n")
        Exy, Ez, nu, G = mat["E_xy_MPa"], mat["E_z_MPa"], mat["poisson"], mat["G_MPa"]
        Gz = mat.get("G_z_MPa", G * Ez / Exy)
        f.write("*MATERIAL, NAME=PRINTED\n*ELASTIC, TYPE=ENGINEERING CONSTANTS\n")
        f.write(f"{Exy}, {Exy}, {Ez}, {nu}, {nu}, {nu}, {G}, {Gz},\n{Gz}, 0\n")
        if density:
            f.write(f"*DENSITY\n{density:.6e}\n")
        f.write("*SOLID SECTION, ELSET=EALL, MATERIAL=PRINTED\n")
        f.write("*BOUNDARY\nFIX, 1, 3, 0\n")
        def _cen():
            if centrif:
                w2, o, a = centrif
                f.write(f"*DLOAD\nEALL, CENTRIF, {w2:.9g}, {o[0]:.9g}, {o[1]:.9g}, {o[2]:.9g}, {a[0]:.9g}, {a[1]:.9g}, {a[2]:.9g}\n")
        if kind == "frequency":
            if centrif:   # prestressed (spinning) modal: nonlinear static spin-up, then perturbation frequency step
                f.write("*STEP, NLGEOM\n*STATIC\n")
                _cen()
                f.write("*END STEP\n*STEP, PERTURBATION\n")
            else:
                f.write("*STEP\n")
            f.write(f"*FREQUENCY\n{n_modes}\n*NODE PRINT, NSET=NALL\nU\n*END STEP\n")
            return
        f.write("*STEP\n*STATIC\n" if kind == "static" else "*STEP\n*BUCKLE\n2\n")
        _cen()
        if cload:
            f.write("*CLOAD\n")
        for nid, F in cload.items():
            for d in range(3):
                if abs(F[d]) > 0:
                    f.write(f"{int(nid) + 1}, {d + 1}, {F[d]:.9g}\n")
        if kind == "static":
            f.write("*NODE PRINT, NSET=NALL\nU\n*EL PRINT, ELSET=EALL\nS\n*EL FILE\nS\n")
        f.write("*END STEP\n")


def _read_dat(path):
    disp, stress, mode = [], [], None
    with open(path) as f:
        for line in f:
            l = line.strip()
            if l.startswith("displacements"):
                mode = "u"
                continue
            if l.startswith("stresses"):
                mode = "s"
                continue
            if not l:
                continue
            parts = l.split()
            try:
                vals = [float(x) for x in parts]
            except ValueError:
                continue
            if mode == "u" and len(vals) == 4:
                disp.append(vals)
            elif mode == "s" and len(vals) == 8:
                vals[0] -= 1  # element index 0-based
                stress.append(vals)
    if not disp or not stress:
        return None, None
    d = np.array(disp)
    d[:, 0] -= 1
    return d, np.array(stress)


def _read_frd_stress(path, nn):
    """Nodal stresses as extrapolated from the integration points and averaged by CalculiX itself (.frd, *EL FILE S).

    Returned in cadqa order sxx syy szz sxy sxz syz; None when the file or block is missing."""
    if not os.path.exists(path):
        return None
    out = np.full((nn, 6), np.nan)
    found = False
    with open(path) as f:
        block = False
        for line in f:
            if line.startswith(" -4  STRESS"):
                block, found = True, True
                continue
            if block:
                if line.startswith(" -3"):
                    break
                if line.startswith(" -1"):
                    nid = int(line[3:13]) - 1
                    v = [float(line[13 + 12 * j:25 + 12 * j]) for j in range(6)]   # SXX SYY SZZ SXY SYZ SZX
                    if 0 <= nid < nn:
                        out[nid] = [v[0], v[1], v[2], v[3], v[5], v[4]]
    return out if found else None


def _nodal_diameters(nodes, shapes, axis, origin):
    """Count nodal diameters from the axial displacement around the outer rim."""
    v = nodes - origin
    z = v @ axis
    rad = v - np.outer(z, axis)
    r = np.linalg.norm(rad, axis=1)
    rim = np.where(r > 0.93 * r.max())[0]
    e1 = rad[rim[0]] / (np.linalg.norm(rad[rim[0]]) + 1e-12)
    e2 = np.cross(axis, e1)
    th = np.arctan2(rad[rim] @ e2, rad[rim] @ e1)
    order_ = np.argsort(th)
    bins = np.linspace(-np.pi, np.pi, 73)
    out = []
    for sh in shapes:
        w = (sh[rim] @ axis)[order_]
        tb = th[order_]
        idx = np.digitize(tb, bins)
        prof = np.array([w[idx == k].mean() if np.any(idx == k) else 0 for k in range(1, 73)])
        if np.abs(prof).max() < 1e-12:
            out.append(None)
            continue
        # dominant circumferential harmonic of the rim's axial motion = nodal diameters
        # (robust to window-induced ripple, unlike counting sign changes)
        spec = np.abs(np.fft.rfft(prof))
        out.append(int(np.argmax(spec[:12])))
    return out


def _southwell(base, spun, nodes, centrif, rpm):
    """Southwell: f(W)^2 = f0^2 + B W^2. Backward travelling wave of n nodal diameters is stationary (excited by a fixed jet)
    when f(W) = n W, giving W_crit^2 = f0^2 / (n^2 - B)."""
    _, origin, axis = centrif
    n0 = _nodal_diameters(nodes, base["shapes"], axis, origin)
    n1 = _nodal_diameters(nodes, spun["shapes"], axis, origin)
    W = rpm / 60.0
    rows = []
    for n in sorted({x for x in n0 if x is not None}):
        f0s = [f for f, k in zip(base["frequencies_hz"], n0) if k == n]
        f1s = [f for f, k in zip(spun["frequencies_hz"], n1) if k == n]
        if not f0s or not f1s:
            continue
        f0, f1 = min(f0s), min(f1s)
        B = (f1 ** 2 - f0 ** 2) / W ** 2
        row = {"nodal_diameters": n, "f_static_hz": round(f0, 2), f"f_at_{int(rpm)}rpm_hz": round(f1, 2), "southwell_B": round(B, 3)}
        if n >= 2 and n ** 2 > B:
            wc = math.sqrt(f0 ** 2 / (n ** 2 - B)) * 60
            row["critical_rpm"] = round(wc)
            row["margin_vs_design"] = round(wc / rpm, 3)
        rows.append(row)
    crit = [r for r in rows if "critical_rpm" in r]
    return {"rows": rows, "governing_critical_rpm": min((r["critical_rpm"] for r in crit), default=None),
            "design_rpm": rpm,
            "method": "Prestressed (spinning) modal at design speed vs non-rotating modal; Southwell fit per nodal-diameter family; "
                      "critical speed where the backward travelling wave becomes stationary (fixed jet excitation). n = 0 and 1 excluded."}


def _run_modal(ccx, outdir, nodes, tets, fixed, mat, order, material_cfg, sspec, centrif=None, tag="static"):
    dens = (mat.get("density_g_cm3") or material_cfg.get("density_g_cm3"))
    if not dens:
        return {"error": "Density unknown; modal analysis not run."}
    n = sspec["modal"].get("modes", 6) if isinstance(sspec["modal"], dict) else 6
    if centrif is not None:
        n = max(n, 12)
    elif sspec.get("centrifugal"):
        n = max(n, 12)
    job = os.path.join(outdir, f"fea_modal_{tag}")
    _write_inp(job + ".inp", nodes, tets, fixed, {}, mat, order, kind="frequency", density=dens * 1e-9, n_modes=n, centrif=centrif)
    p = subprocess.run([find_ccx(), "-i", os.path.basename(job)], cwd=outdir, capture_output=True, text=True, timeout=3600)
    if not os.path.exists(job + ".dat"):
        return {"error": "CalculiX modal run failed: " + (p.stdout + p.stderr)[-400:]}
    freqs, shape = [], None
    with open(job + ".dat") as f:
        lines = f.readlines()
    for i, l in enumerate(lines):
        if "E I G E N V A L U E   O U T P U T" in l:
            for k in lines[i + 1:]:
                parts = k.split()
                if len(parts) == 5 and parts[0].isdigit():
                    freqs.append(float(parts[3]))
                elif freqs and not k.strip():
                    continue
                elif freqs and parts and not parts[0].isdigit():
                    break
            break
    shapes, block, started = [], [], False
    for l in lines:
        if l.strip().startswith("displacements"):
            if block:
                shapes.append(block)
            block, started = [], True
            continue
        if started:
            parts = l.split()
            if len(parts) == 4:
                try:
                    block.append([float(x) for x in parts])
                except ValueError:
                    pass
    if block:
        shapes.append(block)
    arrs = []
    for b in shapes:
        b = np.array(b)
        a = np.zeros((len(nodes), 3))
        a[b[:, 0].astype(int) - 1] = b[:, 1:4]
        arrs.append(a)
    shape = arrs[0] if arrs else None
    return {"frequencies_hz": freqs[:n], "density_g_cm3": dens, "shape": shape, "shapes": arrs[:len(freqs[:n])],
            "note": "Linear modal analysis with the static-case constraints; no damping, no preload."}


def _run_buckle(ccx, outdir, nodes, tets, fixed, cload, mat, order):
    job = os.path.join(outdir, "fea_buckle")
    _write_inp(job + ".inp", nodes, tets, fixed, cload, mat, order, kind="buckle")
    p = subprocess.run([find_ccx(), "-i", "fea_buckle"], cwd=outdir, capture_output=True, text=True, timeout=1800)
    if not os.path.exists(job + ".dat"):
        return {"error": "CalculiX buckling run failed: " + (p.stdout + p.stderr)[-400:]}
    facs = []
    with open(job + ".dat") as f:
        lines = f.readlines()
    for i, l in enumerate(lines):
        if "B U C K L I N G   F A C T O R   O U T P U T" in l:
            for k in lines[i + 1:]:
                parts = k.split()
                if len(parts) == 2 and parts[0].isdigit():
                    facs.append(float(parts[1]))
            break
    if not facs:
        return {"error": "No buckling factor in output (load may be purely tensile)."}
    return {"factors": facs, "note": "Linear eigenvalue buckling; real buckling loads are lower with imperfections."}
