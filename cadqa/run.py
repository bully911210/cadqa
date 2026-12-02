"""Central validation orchestrator + PART 11 automated repair and retest loop."""
from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
import time
import traceback

import numpy as np
import trimesh

from .core import (PASS, FAIL, WARNING, NOT_RUN, TestResult, Check, load_json, setup_logging, log, not_run)
from . import model as M
from . import dimensional, validity, printability, slicer, clearance, fea, report, layers, orient, massprops

HERE = os.path.dirname(os.path.abspath(__file__))
ALL_TESTS = ["cad_validity", "dimensional", "holes", "watertight", "manifold", "wall_thickness", "overhang",
             "build_volume", "slicer", "layers", "orientation", "clearance", "structural", "mass_properties"]


def load_config(kind, name_or_path):
    if name_or_path and os.path.isfile(name_or_path):
        return load_json(name_or_path)
    p = os.path.join(HERE, "configs", kind, f"{name_or_path}.json")
    if not os.path.isfile(p):
        avail = [f[:-5] for f in os.listdir(os.path.join(HERE, "configs", kind))]
        raise FileNotFoundError(f"No {kind[:-1]} config '{name_or_path}'. Available: {avail}")
    return load_json(p)


def orientation_by_label(label):
    for l, T in printability.axis_orientations():
        if l == label:
            return T
    return np.eye(4)


def single_pass(cfg, params=None, orientation=None, export_tol=None, mesh_override=None, tests=None, outdir=None):
    """Build/load -> export -> run every selected test. Returns (model, results[dict], timings)."""
    spec, printer, material = cfg["spec"], cfg["printer"], cfg["material"]
    tests = tests or ALL_TESTS
    outdir = outdir or cfg["outdir"]
    os.makedirs(outdir, exist_ok=True)
    md = M.load_model(cfg["model_path"], params=params, name=cfg.get("name"))
    tol = export_tol or spec.get("export", {}).get("tolerance_mm", 0.01)
    ext = spec.get("export", {}).get("format", "stl")
    if md.has_cad:
        md.export_mesh(os.path.join(outdir, f"{md.name}.{ext}"), tolerance=tol,
                       angular_tolerance=spec.get("export", {}).get("angular_tolerance", 0.1))
    if mesh_override is not None:
        md.mesh = mesh_override
        md.mesh_path = os.path.join(outdir, f"{md.name}_repaired.stl")
        mesh_override.export(md.mesh_path)
    if orientation is not None:
        md.orientation, md.orientation_label = orientation
    elif spec.get("print_orientation"):
        md.orientation_label = spec["print_orientation"]
        md.orientation = orientation_by_label(spec["print_orientation"])
    results, timings, cache = [], {}, {}

    def run(name, fn):
        if name not in tests:
            return None
        t0 = time.time()
        try:
            res = fn()
        except Exception as e:
            log.error(f"{name} crashed: {e}\n{traceback.format_exc()}")
            res = TestResult(name)
            res.add(Check("Test execution", FAIL, "completed", "crashed", explanation=f"{type(e).__name__}: {e}"))
            res.finalize("Test crashed; see errors.log.")
        timings[name] = round(time.time() - t0, 3)
        return res

    out = {}
    out["cad_validity"] = run("cad_validity", lambda: validity.run_cad_validity(md))
    hres = run("holes", lambda: dimensional.run_holes(md, spec))
    if hres is not None:
        out["holes"], cache = hres if isinstance(hres, tuple) else (hres, {})
    if "dimensional" in tests and not cache and spec.get("holes") and md.has_cad:
        _, cache, _ = dimensional.measure_holes(md, spec, spec.get("units", "mm"))
    out["dimensional"] = run("dimensional", lambda: dimensional.run_dimensional(md, spec, cache))
    out["watertight"] = run("watertight", lambda: validity.run_watertight(md))
    out["manifold"] = run("manifold", lambda: validity.run_manifold(md))
    out["wall_thickness"] = run("wall_thickness", lambda: printability.run_wall_thickness(md, printer, material, spec, outdir))
    out["build_volume"] = run("build_volume", lambda: printability.run_build_volume(md, printer, spec))
    sl = run("slicer", lambda: slicer.run_slicer(md, printer, material, spec, os.path.join(outdir, "slicer"),
                                                cfg.get("slicer_path"), cfg.get("slicer_ini")))
    support_est = None
    if sl is not None:
        out["slicer"], support_est = sl if isinstance(sl, tuple) else (sl, None)
    gpath = out["slicer"].artifacts.get("gcode") if out.get("slicer") is not None else None
    out["layers"] = run("layers", lambda: layers.run_layers(gpath, printer, material))
    lv = None
    if cfg.get("structural") and cfg["structural"].get("loads"):
        lv = np.sum([np.asarray(l["force_N"], float) if "force_N" in l else
                     (-np.asarray(l["face"]["normal"], float) if "face" in l else np.zeros(3))   # bore pressure nets ~zero
                     for l in cfg["structural"]["loads"]], axis=0)
    if not cfg.get("skip_orientation_study"):
        out["orientation"] = run("orientation", lambda: orient.run_orientation_study(md, printer, material, spec,
                                 os.path.join(outdir, "orientation"), lv, cfg.get("slicer_path")))
    out["overhang"] = run("overhang", lambda: printability.run_overhang(md, printer, material, spec, support_est))
    out["clearance"] = run("clearance", lambda: clearance.run_clearance(cfg.get("assembly"), printer, material,
                                                                       cfg.get("base_dir", "."), os.path.join(outdir, "assembly")))
    out["structural"] = run("structural", lambda: fea.run_structural(md, cfg.get("structural"), material, os.path.join(outdir, "fea")))
    out["mass_properties"] = run("mass_properties", lambda: massprops.run_mass_properties(md, material, spec))
    results = [out[k].to_dict() for k in ALL_TESTS if out.get(k) is not None]
    return md, results, timings


# ---------------- repair planning ----------------

def _status(results, name):
    for t in results:
        if t["test"] == name:
            return t["status"]
    return None


def _test(results, name):
    for t in results:
        if t["test"] == name:
            return t
    return None


def mesh_cleanup(mesh, max_hole_edges=64):
    m = trimesh.Trimesh(mesh.vertices.copy(), mesh.faces.copy(), process=False)
    before = len(m.faces)
    m.merge_vertices()
    m.update_faces(m.unique_faces())
    m.update_faces(m.nondegenerate_faces())
    m.remove_unreferenced_vertices()
    trimesh.repair.fix_winding(m)
    trimesh.repair.fix_inversion(m)
    filled = False
    if not m.is_watertight:
        filled = trimesh.repair.fill_holes(m)
    trimesh.repair.fix_normals(m)
    return m, {"faces_before": before, "faces_after": len(m.faces), "holes_filled": bool(filled), "watertight_after": m.is_watertight}


def plan_fixes(results, cfg, state, md):
    """Return list of (description dict, state mutation fn). Never touches specified dimensions except to restore them."""
    spec = cfg["spec"]
    rep = spec.get("repair", {})
    fixes, human = [], []
    crit_fail = {t["test"] for t in results if t["status"] == FAIL and t["critical"]}
    crashed = {t["test"] for t in results if any(c["name"] == "Test execution" for c in t.get("checks", []))}
    for c in sorted(crashed):
        human.append(f"Test '{c}' crashed (see errors.log); engine defect or unsupported geometry, not auto-repairable.")
    crit_fail -= crashed
    # 1. mesh export defects while CAD is valid
    if crit_fail & {"watertight", "manifold"}:
        if md.has_cad and _status(results, "cad_validity") == PASS and state["export_tol"] > 0.0011:
            new = max(state["export_tol"] / 4, 0.001)
            fixes.append(({"problem": "Exported mesh invalid while CAD solid is valid",
                           "root_cause": "Tessellation/export defect",
                           "modification": f"Re-export with tolerance {state['export_tol']} -> {new} mm"},
                          lambda s, new=new: s.update(export_tol=new)))
        elif not md.has_cad and rep.get("allow_mesh_repair", True) and not state.get("mesh_repaired"):
            fixed, info = mesh_cleanup(md.mesh, rep.get("max_hole_edges", 64))
            fixes.append(({"problem": "Mesh not watertight/manifold (mesh-only input)",
                           "root_cause": "Defective mesh file",
                           "modification": f"Mesh cleanup: merge vertices, drop duplicate/degenerate faces, fix winding, fill holes ({info}). "
                                           "Geometry intent not redesigned; filled holes must be reviewed."},
                          lambda s, fixed=fixed: s.update(mesh=fixed, mesh_repaired=True)))
        elif md.has_cad and _status(results, "cad_validity") == FAIL:
            human.append("CAD solid itself is invalid; fix the modelling operation that created it.")
    # 2. dimensions / holes that map to a driving parameter -> restore the specified value
    if md.has_cad and md.method.startswith("CadQuery") and crit_fail & {"dimensional", "holes"}:
        failing = set()
        for name in ("dimensional", "holes"):
            t = _test(results, name)
            for c in (t or {}).get("checks", []):
                if c["status"] == FAIL:
                    failing.add(c["name"].split()[0])
        for d in spec.get("dimensions", []) + spec.get("holes", []):
            did = d.get("id")
            if did in failing and d.get("drives_param"):
                p = d["drives_param"]
                scale = d.get("param_scale", 1.0)
                nominal = d.get("nominal", d.get("diameter"))
                target = nominal * scale
                if state["params"].get(p) != target:
                    fixes.append(({"problem": f"{did} out of tolerance", "root_cause": f"Parameter '{p}' = {state['params'].get(p)} does not produce the specified value",
                                   "modification": f"Set {p} = {target} (restores the specified dimension)"},
                                  lambda s, p=p, target=target: s["params"].update({p: target})))
            elif did in failing:
                human.append(f"{did} fails and no driving parameter is declared (add drives_param to allow automatic correction).")
    # 3. wall thickness via declared adjustable parameters that are not locked by specified dimensions
    if "wall_thickness" in crit_fail:
        t = _test(results, "wall_thickness")
        need = t["details"].get("min_required_mm", 0)
        done = False
        for a in spec.get("adjustable_params", []):
            if "wall_thickness" not in a.get("addresses", []):
                continue
            locked = [d["id"] for d in spec.get("dimensions", []) if d.get("drives_param") == a["param"]]
            if locked:
                human.append(f"Param {a['param']} would fix thin walls but drives specified dimension(s) {locked}; not changed.")
                continue
            cur = state["params"].get(a["param"])
            new = math.ceil((need + a.get("margin_mm", 0.1)) / 0.05) * 0.05
            if cur is not None and new > cur and new <= a.get("max", 1e9):
                fixes.append(({"problem": f"Walls thinner than {need:.3f} mm", "root_cause": f"Parameter '{a['param']}' = {cur} below printable minimum",
                               "modification": f"Set {a['param']} = {new:.2f} (within allowed max {a.get('max')})"},
                              lambda s, p=a["param"], new=round(new, 3): s["params"].update({p: new})))
                done = True
                break
        if not done and not any("wall" in h for h in human):
            human.append("Thin walls detected and no unlocked adjustable parameter addresses them; redesign needed.")
    # 4/5. orientation for build volume or forbidden supports
    locked_orient = spec.get("orientation_locked", False)
    need_orient = "build_volume" in crit_fail or ("overhang" in crit_fail) or (
        "slicer" in crit_fail and any(c["name"].startswith("Support") and c["status"] == FAIL for c in (_test(results, "slicer") or {}).get("checks", [])))
    if need_orient:
        if locked_orient:
            human.append("Orientation is locked by the spec; build-volume/support failure needs design change or splitting.")
        else:
            bv = _test(results, "build_volume")
            oh = _test(results, "overhang")
            fitting = {a["orientation"] for a in (bv or {}).get("details", {}).get("alternatives", []) if a["fits"]}
            ranking = (oh or {}).get("details", {}).get("orientation_ranking", [])
            policy = spec.get("supports", {}).get("policy", "allowed")
            cand = [r for r in ranking if r["orientation"] in fitting and r["orientation"] != state["orientation"][1]
                    and r["orientation"] not in state["tried_orientations"]]
            if policy == "forbidden":
                cand = [r for r in cand if r["unsupported_area_mm2"] <= spec.get("supports", {}).get("max_unsupported_area_mm2", 0.5)]
            if cand:
                lab = cand[0]["orientation"]
                fixes.append(({"problem": "Build volume or support policy violated", "root_cause": f"Orientation '{state['orientation'][1]}'",
                               "modification": f"Re-orient to '{lab}' (geometry unchanged; check load direction vs layer lines)"},
                              lambda s, lab=lab: (s.update(orientation=(orientation_by_label(lab), lab)), s["tried_orientations"].append(lab))))
            else:
                human.append("No orientation satisfies the build volume and support policy; split the part or allow supports.")
    other = crit_fail - {"watertight", "manifold", "dimensional", "holes", "wall_thickness", "build_volume", "overhang", "slicer"}
    for o in sorted(other):
        human.append(f"'{o}' failed and has no safe automatic correction.")
    return fixes, human


def run(cfg, repair=False, max_iter=3, tests=None):
    outdir = cfg["outdir"]
    setup_logging(outdir)
    state = {"params": dict(cfg.get("params") or {}), "export_tol": cfg["spec"].get("export", {}).get("tolerance_mm", 0.01),
             "orientation": None, "mesh": None, "tried_orientations": []}
    md, results, tim = single_pass(cfg, state["params"] or None, None, state["export_tol"], None, tests)
    initial = {"model": md, "results": results}
    state["params"] = dict(md.params)
    state["orientation"] = (md.orientation, md.orientation_label)
    state["tried_orientations"].append(md.orientation_label)
    repairs, human = [], []
    it = 0
    while repair and it < max_iter:
        fixes, human = plan_fixes(results, cfg, state, md)
        if not fixes:
            break
        it += 1
        prev = {t["test"]: t["status"] for t in results}
        snapshot = copy.deepcopy({k: v for k, v in state.items() if k != "mesh"}) | {"mesh": state["mesh"]}
        entries = []
        for desc, fn in fixes:
            fn(state)
            entries.append(dict(desc, iteration=it, previous_result={k: v for k, v in prev.items() if v != PASS}))
        log.info(f"repair iteration {it}: {[e['modification'] for e in entries]}")
        md2, res2, tim = single_pass(cfg, state["params"], state["orientation"], state["export_tol"], state["mesh"], tests,
                                     os.path.join(outdir, f"iter_{it}"))
        new = {t["test"]: t["status"] for t in res2}
        regress = [k for k, v in prev.items() if v == PASS and new.get(k) == FAIL]
        for e in entries:
            e["new_result"] = {k: v for k, v in new.items() if v != PASS} or "all PASS"
        if regress:
            for e in entries:
                e["reverted"] = f"Change reverted: it broke previously passing test(s) {regress}."
            repairs.extend(entries)
            state = snapshot
            human.append(f"Automatic fix caused regressions in {regress}; human review required.")
            break
        repairs.extend(entries)
        md, results = md2, res2
    if repair and it >= max_iter:
        fixes, h2 = plan_fixes(results, cfg, state, md)
        if fixes or h2:
            human.append(f"Iteration limit ({max_iter}) reached with unresolved issues.")
            human.extend(h2)
    elif repair and not human:
        _, human = plan_fixes(results, cfg, state, md)
    structural_required = bool((cfg.get("structural") or {}).get("required"))
    assessment = report.assess(results, structural_required, mesh_only=not md.has_cad)
    if human:
        assessment["human_intervention"] = sorted(set(human))
    meta = {"name": md.name, "version": cfg.get("version", "1"), "date_time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "source_drawing": cfg["spec"].get("source_drawing", "not supplied"), "source_model": cfg["model_path"],
            "cad_generation_method": md.method, "export_format": os.path.splitext(md.mesh_path or "")[1].lstrip(".").upper(),
            "export_tolerance_mm": state["export_tol"], "parameters": state["params"], "print_orientation": md.orientation_label,
            "test_durations_s": tim}
    paths = report.build_report(meta, cfg["printer"], cfg["material"], results, assessment, repairs, outdir)
    if state["params"] and repairs:
        with open(os.path.join(outdir, "final_params.json"), "w") as f:
            json.dump(state["params"], f, indent=2)
    hist = os.path.join(cfg.get("history_dir", os.path.dirname(os.path.abspath(outdir))), "qa_history.jsonl")
    with open(hist, "a") as f:
        f.write(json.dumps({"time": meta["date_time"], "model": md.name, "version": meta["version"], "overall": assessment["overall"],
                            "categories": assessment["categories"], "report": paths["json"], "repairs": len(repairs)}) + "\n")
    out = {"assessment": assessment, "results": results, "repairs": repairs, "paths": paths, "model": md,
           "initial": initial, "meta": meta, "cfg": cfg}
    if cfg.get("inspection_report", False):
        try:
            from . import inspection
            out["inspection"] = inspection.build(out, outdir)
        except Exception as e:
            log.error(f"inspection report failed: {e}\n{traceback.format_exc()}")
    return out
