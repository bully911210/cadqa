"""Each validation module is proven against a known-good model AND a deliberately defective one."""
import json
import os
import shutil
import tempfile

import numpy as np
import pytest

from cadqa import model as M, dimensional as D, validity as V, printability as P, slicer as S, clearance as C, fea as F
from cadqa import run as R, report
from cadqa.core import PASS, FAIL, WARNING, NOT_RUN, load_json
from cadqa.tests import fixtures as fx

PR = R.load_config("printers", "sparkx_i7")
MAT = R.load_config("materials", "pla")


@pytest.fixture
def tmp():
    d = tempfile.mkdtemp(prefix="cadqa_")
    yield d
    shutil.rmtree(d, ignore_errors=True)


def cad(path, tmp, params=None, tol=0.01):
    m = M.load_model(path, params=params)
    m.export_mesh(os.path.join(tmp, m.name + ".stl"), tolerance=tol)
    return m


def mesh(path):
    return M.load_model(path)


def check(res, name):
    for c in res.checks:
        if c.name.startswith(name):
            return c
    raise KeyError(name)


SPEC = {
    "units": "mm",
    "dimensions": [
        {"id": "D1", "type": "bbox", "axis": "x", "nominal": 80, "tol": 0.1},
        {"id": "D2", "type": "bbox", "axis": "y", "nominal": 30, "tol": 0.1},
        {"id": "D3", "type": "face_distance", "face_a": {"normal": [0, 0, -1], "near": [20, 0, 0]},
         "face_b": {"normal": [0, 0, 1], "near": [20, 0, 5]}, "nominal": 5, "tol": 0.05},
        {"id": "D4", "type": "hole_distance", "hole_a": "H1", "hole_b": "H2", "nominal": 60, "tol": 0.1},
        {"id": "D5", "type": "angle", "face_a": {"normal": [1, 0, 0], "near": [2.5, 0, 15]},
         "face_b": {"normal": [0, 0, 1], "near": [20, 0, 5]}, "nominal": 90, "tol": 0.5},
        {"id": "D6", "type": "wall_thickness", "point": [20, 5, 5], "direction": [0, 0, -1], "nominal": 5, "tol": 0.05},
    ],
    "holes": [
        {"id": "H1", "position": [-30, 0, 0], "diameter": 5.5, "tol_diameter": [0.05, 0.15], "tol_position": 0.1, "depth": "through"},
        {"id": "H2", "position": [30, 0, 0], "diameter": 5.5, "tol_diameter": [0.05, 0.15], "tol_position": 0.1, "depth": "through"},
    ],
}


# ---------------- PART 1: dimensions ----------------

def test_dimensions_pass_on_correct_model(tmp):
    m = cad(fx.bracket(), tmp)
    h, cache = D.run_holes(m, SPEC)
    t = D.run_dimensional(m, SPEC, cache)
    assert t.status == PASS, [c.to_dict() for c in t.checks if c.status != PASS]
    assert abs(check(t, "D5").actual - 90) < 1e-6
    assert abs(check(t, "D6").actual - 5) < 1e-3


def test_dimensions_fail_on_wrong_feature_even_if_bbox_right(tmp):
    m = cad(fx.bracket(), tmp, params={"thickness": 4.5, "hole_pitch": 58})
    h, cache = D.run_holes(m, SPEC)
    t = D.run_dimensional(m, SPEC, cache)
    assert t.status == FAIL
    assert check(t, "D1").status == PASS            # overall length still right
    assert check(t, "D3").status == FAIL and abs(check(t, "D3").deviation + 0.5) < 1e-6
    assert check(t, "D4").status == FAIL and abs(check(t, "D4").actual - 58) < 1e-6


def test_units_converted(tmp):
    m = cad(fx.bracket(), tmp)
    spec = {"units": "in", "dimensions": [{"id": "L", "type": "bbox", "axis": "x", "nominal": 80 / 25.4, "tol": 0.004}]}
    t = D.run_dimensional(m, spec, {})
    assert check(t, "L").status == PASS


def test_missing_nominal_not_invented_and_bbox_only_warns(tmp):
    m = cad(fx.bracket(), tmp)
    spec = {"dimensions": [{"id": "L", "type": "bbox", "axis": "x", "nominal": 80, "tol": 0.1},
                           {"id": "W", "type": "bbox", "axis": "y", "nominal": None}]}
    t = D.run_dimensional(m, spec, {})
    assert check(t, "W").status == NOT_RUN
    assert check(t, "Feature-level coverage").status == WARNING
    assert t.status != PASS


def test_inferred_and_ambiguous_flags(tmp):
    m = cad(fx.bracket(), tmp)
    spec = {"dimensions": [{"id": "L", "type": "bbox", "axis": "x", "nominal": 80, "tol": 0.1, "source": "inferred"},
                           {"id": "H", "type": "bbox", "axis": "z", "nominal": 25, "tol": 0.1, "source": "ambiguous"}]}
    t = D.run_dimensional(m, spec, {})
    assert check(t, "L").status == WARNING and "INFERRED" in check(t, "L").explanation
    assert check(t, "H").status == WARNING and "AMBIGUOUS" in check(t, "H").explanation


# ---------------- PART 5: holes ----------------

def test_holes_pass(tmp):
    m = cad(fx.bracket(), tmp)
    t, _ = D.run_holes(m, SPEC)
    assert t.status == PASS, [c.to_dict() for c in t.checks]


def test_hole_wrong_diameter_fails(tmp):
    m = cad(fx.bracket(), tmp, params={"hole_d": 5.0})
    t, _ = D.run_holes(m, SPEC)
    c = check(t, "H1 diameter")
    assert c.status == FAIL and abs(c.actual - 5.0) < 1e-9


def test_hole_right_diameter_wrong_position_fails(tmp):
    m = cad(fx.bracket(), tmp, params={"hole_pitch": 60.6})
    t, _ = D.run_holes(m, SPEC)
    assert check(t, "H1 diameter").status == PASS
    assert check(t, "H1 position").status == FAIL
    assert abs(check(t, "H1 position").deviation - 0.3) < 1e-6


def test_blind_hole_detected_as_not_through(tmp):
    src = fx.BRACKET.replace('.hole(p["hole_d"])', '.hole(p["hole_d"], 3)')
    p = fx.write("bracket_blind.py", src)
    m = cad(p, tmp)
    t, _ = D.run_holes(m, SPEC)
    assert check(t, "H1 clear through").status == FAIL


def test_holes_mesh_fallback_reports_tessellation(tmp):
    m = cad(fx.bracket(), tmp, tol=0.05)
    mm = M.load_model(m.mesh_path)
    t, _ = D.run_holes(mm, SPEC)
    c = check(t, "H1 diameter (mesh)")
    assert "Tessellation" in c.explanation and c.actual is not None


# ---------------- PART 2/3: watertight + manifold ----------------

def test_watertight_good_and_open():
    good = V.run_watertight(mesh(fx.good_cube_stl()))
    assert good.status == PASS
    bad = V.run_watertight(mesh(fx.open_cube_stl()))
    assert bad.status == FAIL
    c = check(bad, "Open boundary edges")
    assert c.actual == 4 and c.location
    assert bad.details["open_holes"] == 1


def test_cad_and_mesh_validated_independently(tmp):
    m = cad(fx.bracket(), tmp)
    assert V.run_cad_validity(m).status == PASS
    assert V.run_watertight(m).status == PASS
    m.mesh = mesh(fx.open_cube_stl()).mesh          # valid CAD, broken export
    assert V.run_watertight(m).status == FAIL


def test_manifold_detects_nonmanifold_edges():
    t = V.run_manifold(mesh(fx.nonmanifold_stl()))
    assert t.status == FAIL
    c = check(t, "Non-manifold edges")
    assert c.actual >= 1 and c.location


def test_manifold_detects_duplicates_and_flips():
    assert check(V.run_manifold(mesh(fx.duplicate_faces_stl())), "Duplicate faces").status == FAIL
    t = V.run_manifold(mesh(fx.flipped_stl()))
    assert check(t, "Face orientation").status == FAIL
    assert check(V.run_watertight(mesh(fx.flipped_stl())), "Consistent normals").status == FAIL


def test_self_intersection_and_overlapping_shells():
    w = V.run_watertight(mesh(fx.intersecting_stl()))
    assert check(w, "Self-intersections").status == FAIL
    assert check(w, "Connected shells").status == WARNING
    mf = V.run_manifold(mesh(fx.intersecting_stl()))
    assert check(mf, "Overlapping").status == WARNING


def test_manifold_good():
    assert V.run_manifold(mesh(fx.good_cube_stl())).status == PASS


# ---------------- PART 4: wall thickness ----------------

@pytest.mark.parametrize("wall,expect", [(0.5, FAIL), (2.0, PASS)])
def test_wall_thickness_known_walls(tmp, wall, expect):
    m = cad(fx.thin_box(), tmp, params={"wall": wall})
    t = P.run_wall_thickness(m, PR, MAT, {}, tmp, n_samples=4000)
    assert t.status == expect, t.summary
    mn = check(t, "Minimum wall thickness").actual
    assert abs(mn - wall) < 0.05, mn


def test_wall_thickness_uses_printer_rule(tmp):
    tmin, basis = P.min_wall({"line_width": 0.45, "required_wall_perimeters": 3, "nozzle_diameter": 0.4}, {})
    assert abs(tmin - 1.35) < 1e-9
    m = cad(fx.thin_box(), tmp, params={"wall": 1.2})
    t = P.run_wall_thickness(m, {**PR, "line_width": 0.45, "required_wall_perimeters": 3}, MAT, {}, tmp, n_samples=3000)
    assert t.status == FAIL
    assert t.artifacts.get("heatmap_png") and os.path.exists(t.artifacts["heatmap_png"])


# ---------------- PART 7: overhang ----------------

def test_overhang_detected_and_policy(tmp):
    m = cad(fx.t_shape(), tmp)
    allowed = P.run_overhang(m, PR, MAT, {"supports": {"policy": "allowed"}})
    assert allowed.status == WARNING
    forbidden = P.run_overhang(m, PR, MAT, {"supports": {"policy": "forbidden"}})
    assert forbidden.status == FAIL
    a = check(forbidden, "Unsupported overhang area").actual
    assert abs(a - (60 * 10 - 10 * 10)) < 1.0      # underside of the T arms
    rec = forbidden.details["orientation_ranking"][0]
    assert rec["unsupported_area_mm2"] < a


def test_no_overhang_on_bracket(tmp):
    assert P.run_overhang(cad(fx.bracket(), tmp), PR, MAT, {}).status == PASS


# ---------------- PART 8: build volume ----------------

def test_build_volume():
    assert P.run_build_volume(mesh(fx.good_cube_stl()), PR).status == PASS
    over = P.run_build_volume(mesh(fx.oversize_stl()), PR)
    assert over.status in (WARNING, FAIL) and over.status != PASS
    huge = P.run_build_volume(mesh(fx.huge_stl()), PR)
    assert huge.status == FAIL
    assert any(c.name == "Split required" for c in huge.checks)


def test_build_volume_accounts_for_brim():
    import trimesh
    p = os.path.join(fx.FIX, "edge.stl")
    trimesh.creation.box((254, 20, 10)).export(p)
    assert P.run_build_volume(mesh(p), {**PR, "skirts": 0, "brim_width": 0}).status == PASS
    t = P.run_build_volume(mesh(p), {**PR, "skirts": 0, "brim_width": 5})
    assert t.status != PASS


# ---------------- PART 9: real slicer ----------------

@pytest.mark.skipif(S.find_slicer() is None, reason="no slicer installed")
def test_slicer_real_good(tmp):
    m = cad(fx.bracket(), tmp)
    t, _ = S.run_slicer(m, PR, MAT, {}, tmp)
    assert t.status == PASS, [c.to_dict() for c in t.checks]
    assert t.details["estimated_time_s"] > 0 and t.details["layers"] > 100
    assert os.path.getsize(t.artifacts["gcode"]) > 10000


@pytest.mark.skipif(S.find_slicer() is None, reason="no slicer installed")
def test_slicer_reports_supports_and_failures(tmp):
    m = cad(fx.t_shape(), tmp)
    t, est = S.run_slicer(m, PR, MAT, {"supports": {"policy": "forbidden"}}, tmp)
    assert check(t, "Support material required").status == FAIL
    assert est["extra_filament_mm"] > 1
    # a model larger than the bed must not slice successfully
    big = mesh(fx.huge_stl())
    t2, _ = S.run_slicer(big, PR, MAT, {}, tmp)
    assert t2.status == FAIL


# ---------------- PART 6: clearance ----------------

def _asm(tmp, bore, shaft, translate=(0, 0, 0), motion=None):
    asm = {"parts": [{"name": "housing", "model": fx.housing(), "params": {"bore": bore}},
                     {"name": "shaft", "model": fx.shaft(), "params": {"shaft": shaft}, "transform": {"translate": list(translate)}}],
           "fits": [{"id": "F1", "hole": {"part": "housing", "near": [0, 0, 10]}, "shaft": {"part": "shaft", "near": [0, 0, 10]},
                     "axis": [0, 0, 1], "fit_type": "clearance", "min_clearance": 0.2, "max_clearance": 0.5}]}
    if motion:
        asm["motion"] = motion
    return asm


def test_clearance_pass_uncalibrated_is_warning(tmp):
    t = C.run_clearance(_asm(tmp, 8.3, 8.0), PR, MAT, fx.FIX, tmp)
    c = check(t, "F1 clearance fit")
    assert c.status == WARNING and abs(c.actual - 0.3) < 1e-6
    assert check(t, "No collision").status == PASS


def test_clearance_calibrated_pass_and_fail(tmp):
    pr = {**PR, "calibration": {"xy_hole_shrink_mm": 0.05, "xy_outer_growth_mm": 0.02}}
    ok = C.run_clearance(_asm(tmp, 8.4, 8.0), pr, MAT, fx.FIX, tmp)
    assert check(ok, "F1 clearance fit").status == PASS
    tight = C.run_clearance(_asm(tmp, 8.1, 8.0), pr, MAT, fx.FIX, tmp)
    assert check(tight, "F1 clearance fit").status == FAIL


def test_collision_and_motion(tmp):
    t = C.run_clearance(_asm(tmp, 7.8, 8.0), PR, MAT, fx.FIX, tmp)       # shaft bigger than bore
    assert check(t, "No collision").status == FAIL
    motion = [{"part": "shaft", "type": "translate", "axis": [1, 0, 0], "range": [0, 2], "steps": 8}]
    t2 = C.run_clearance(_asm(tmp, 8.3, 8.0, motion=motion), PR, MAT, fx.FIX, tmp)
    assert check(t2, "Motion shaft").status == FAIL                        # sliding sideways hits the bore wall
    motion_ok = [{"part": "shaft", "type": "rotate", "axis": [0, 0, 1], "range": [0, 360], "steps": 12}]
    t3 = C.run_clearance(_asm(tmp, 8.3, 8.0, motion=motion_ok), PR, MAT, fx.FIX, tmp)
    assert check(t3, "Motion shaft").status == PASS                        # spinning in the bore is free


# ---------------- PART 10: structural ----------------

def test_structural_not_run_without_data(tmp):
    m = cad(fx.beam(), tmp)
    assert F.run_structural(m, None, MAT, tmp).status == NOT_RUN
    t = F.run_structural(m, {"loads": [{"face": {"normal": [1, 0, 0], "near": [100, 5, 5]}, "force_N": [0, 0, -10]}]}, MAT, tmp)
    assert t.status == NOT_RUN and "constraints" in t.summary
    t2 = F.run_structural(m, {"loads": [1], "constraints": [1], "material": "PLA"}, MAT, tmp)
    assert t2.status == NOT_RUN and "Material properties" in t2.summary


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_structural_cantilever_matches_beam_theory(tmp):
    m = cad(fx.beam(), tmp)
    E, Fz, L, b, h = 3000.0, 10.0, 100.0, 10.0, 10.0
    sspec = {"material": {"E_xy_MPa": E, "E_z_MPa": E, "poisson": 0.33, "tensile_strength_xy_MPa": 45, "tensile_strength_z_MPa": 25},
             "constraints": [{"type": "fixed", "face": {"normal": [-1, 0, 0], "near": [0, 5, 5]}}],
             "loads": [{"face": {"normal": [1, 0, 0], "near": [100, 5, 5]}, "force_N": [0, 0, -Fz]}],
             "required_safety_factor": 2.0, "mesh_size_mm": 2.5}
    t = F.run_structural(m, sspec, MAT, tmp)
    I = b * h ** 3 / 12
    delta = Fz * L ** 3 / (3 * E * I)          # 1.333 mm Euler-Bernoulli
    got = t.details["max_displacement_mm"]
    assert abs(got - delta) / delta < 0.08, (got, delta)   # shear + Poisson make Timoshenko slightly stiffer/softer
    assert t.status == PASS
    # an overload must FAIL the safety factor
    sspec["loads"][0]["force_N"] = [0, 0, -300]
    sspec["required"] = True
    assert F.run_structural(m, sspec, MAT, tmp).status == FAIL


# ---------------- PART 11/12: repair loop + report ----------------

def test_repair_loop_restores_spec_and_is_traceable(tmp):
    spec = json.loads(json.dumps(SPEC))
    spec["holes"][0]["drives_param"] = "hole_d"
    spec["dimensions"] = [d for d in spec["dimensions"] if d["id"] != "D6"]
    cfg = {"model_path": fx.bracket(), "spec": spec, "printer": PR, "material": MAT, "outdir": os.path.join(tmp, "qa"),
           "params": {"hole_d": 5.0}}
    out = R.run(cfg, repair=True, max_iter=3, tests=["cad_validity", "dimensional", "holes", "watertight", "manifold"])
    assert out["repairs"], "no repair recorded"
    e = out["repairs"][0]
    assert {"problem", "root_cause", "modification", "previous_result", "new_result"} <= set(e)
    assert out["model"].params["hole_d"] == 5.5
    assert {t["test"]: t["status"] for t in out["results"]}["holes"] == PASS
    assert os.path.exists(out["paths"]["html"]) and os.path.exists(out["paths"]["json"])


def test_repair_thin_wall_via_adjustable_param(tmp):
    spec = {"adjustable_params": [{"param": "wall", "addresses": ["wall_thickness"], "max": 3}]}
    cfg = {"model_path": fx.thin_box(), "spec": spec, "printer": PR, "material": MAT, "outdir": os.path.join(tmp, "qa")}
    out = R.run(cfg, repair=True, tests=["wall_thickness"])
    assert out["model"].params["wall"] >= 0.84
    assert {t["test"]: t["status"] for t in out["results"]}["wall_thickness"] == PASS


def test_repair_refuses_locked_param_and_stops(tmp):
    spec = {"dimensions": [{"id": "W", "type": "bbox", "axis": "x", "nominal": 30, "tol": 0.1, "drives_param": "wall"}],
            "adjustable_params": [{"param": "wall", "addresses": ["wall_thickness"], "max": 3}]}
    cfg = {"model_path": fx.thin_box(), "spec": spec, "printer": PR, "material": MAT, "outdir": os.path.join(tmp, "qa")}
    out = R.run(cfg, repair=True, tests=["wall_thickness"])
    assert out["model"].params["wall"] == 0.5
    assert out["assessment"].get("human_intervention")


def test_mesh_repair_on_open_stl(tmp):
    cfg = {"model_path": fx.open_cube_stl(), "spec": {}, "printer": PR, "material": MAT, "outdir": os.path.join(tmp, "qa")}
    out = R.run(cfg, repair=True, tests=["watertight", "manifold"])
    st = {t["test"]: t["status"] for t in out["results"]}
    assert st["watertight"] == PASS and out["repairs"]


def test_overall_never_misleading(tmp):
    res = [{"test": "cad_validity", "category": "CAD geometry validity", "status": PASS, "critical": True},
           {"test": "dimensional", "category": "Dimensional compliance", "status": PASS, "critical": True}]
    a = report.assess(res)
    assert a["overall"] == "INCOMPLETE"          # slicer etc. never ran
    res2 = [dict(t, status=PASS) | {"test": n, "category": "x"} for n in report.REQUIRED_TESTS for t in res[:1]]
    res2[3]["status"] = FAIL
    assert report.assess(res2)["overall"] == FAIL


def test_bridge_vs_cantilever(tmp):
    short = P.run_overhang(cad(fx.bridge(), tmp, params={"gap": 8}), PR, MAT, {"supports": {"policy": "forbidden"}})
    assert short.status == WARNING and check(short, "Bridges").status == WARNING      # bridgeable, not a support failure
    long = P.run_overhang(cad(fx.bridge(), tmp, params={"gap": 30}), PR, MAT, {"supports": {"policy": "forbidden"}})
    assert long.status == FAIL                                                        # 30 mm span exceeds PLA bridge limit


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_modal_and_buckling_match_theory(tmp):
    import math
    m = cad(fx.beam(), tmp)
    ss = {"material": {"E_xy_MPa": 3000, "E_z_MPa": 3000, "poisson": 0.33, "tensile_strength_xy_MPa": 45,
                       "tensile_strength_z_MPa": 25, "density_g_cm3": 1.24},
          "constraints": [{"type": "fixed", "face": {"normal": [-1, 0, 0], "near": [0, 5, 5]}}],
          "loads": [{"face": {"normal": [1, 0, 0], "near": [100, 5, 5]}, "force_N": [-10, 0, 0]}],
          "mesh_size_mm": 2.5, "modal": {"modes": 4}, "buckling": True}
    t = F.run_structural(m, ss, MAT, tmp)
    f1 = 3.5160 / (2 * math.pi) * math.sqrt(3000 * 833.333 / (1.24e-9 * 100 * 100 ** 4))
    pcr = math.pi ** 2 * 3000 * 833.333 / (4 * 100 ** 2) / 10
    assert abs(t.details["modal"]["frequencies_hz"][0] - f1) / f1 < 0.03
    assert abs(t.details["buckling"]["factors"][0] - pcr) / pcr < 0.05


@pytest.mark.skipif(S.find_slicer() is None, reason="no slicer installed")
def test_layer_inspection_finds_floating_island(tmp):
    from cadqa import layers as LY
    good = cad(fx.bracket(), tmp)
    t, _ = S.run_slicer(good, PR, MAT, {"supports": {"policy": "forbidden"}}, os.path.join(tmp, "g"))
    lg = LY.run_layers(t.details["runs"]["no_supports"]["gcode"], PR)
    assert check(lg, "Floating islands").actual == 0
    bad = cad(fx.pendant(), tmp)
    t2, _ = S.run_slicer(bad, PR, MAT, {"supports": {"policy": "forbidden"}}, os.path.join(tmp, "b"))
    lb = LY.run_layers(t2.details["runs"]["no_supports"]["gcode"], PR)
    c = check(lb, "Floating islands")
    assert c.actual >= 1 and abs(c.location[0][2] - 24.2) < 0.5     # the pendant's first layer, in mid-air


def test_flat_skin_uses_layer_rule_not_perimeter_rule(tmp):
    import trimesh
    p = os.path.join(fx.FIX, "shim.stl")
    trimesh.creation.box((30, 30, 0.6)).export(p)                  # 3 layers at 0.2 mm: printable
    assert P.run_wall_thickness(mesh(p), PR, MAT, {}, tmp, n_samples=3000).status == PASS
    p2 = os.path.join(fx.FIX, "foil.stl")
    trimesh.creation.box((30, 30, 0.25)).export(p2)                 # about one layer: not printable as a part
    assert P.run_wall_thickness(mesh(p2), PR, MAT, {}, tmp, n_samples=3000).status == FAIL


# ---------------- 0.2: exact minimum gap ----------------

def _two_boxes(gap, min_gaps=None):
    asm = {"parts": [{"name": "rotor", "model": fx.box()},
                     {"name": "housing", "model": fx.box(), "transform": {"translate": [10 + gap, 0, 0]}}]}
    if min_gaps is not None:
        asm["min_gaps"] = min_gaps
    return asm


def test_min_gap_exact_and_reported(tmp):
    t = C.run_clearance(_two_boxes(0.5), PR, MAT, fx.FIX, tmp)
    c = check(t, "Minimum gap")
    assert abs(c.actual - 0.5) < 1e-3 and c.status == PASS and not c.critical     # unlisted pair: information only
    assert abs(c.location[0] - 10.25) < 1e-3
    assert "BRepExtrema" in c.explanation


def test_min_gap_limit_fails_and_passes(tmp):
    bad = C.run_clearance(_two_boxes(0.5, [{"a": "rotor", "b": "housing", "min": 1.0}]), PR, MAT, fx.FIX, tmp)
    c = check(bad, "Minimum gap")
    assert c.status == FAIL and c.critical and abs(c.deviation + 0.5) < 1e-3
    assert bad.status == FAIL
    ok = C.run_clearance(_two_boxes(1.2, [{"a": "housing", "b": "rotor", "min": 1.0}]), PR, MAT, fx.FIX, tmp)
    assert check(ok, "Minimum gap").status == PASS and abs(check(ok, "Minimum gap").actual - 1.2) < 1e-3


# ---------------- 0.2: FEA mesh convergence ----------------

BEAM_MAT = {"E_xy_MPa": 3000, "E_z_MPa": 3000, "poisson": 0.33, "tensile_strength_xy_MPa": 45, "tensile_strength_z_MPa": 25}


def _beam_spec(h, **kw):
    return {"material": BEAM_MAT, "constraints": [{"type": "fixed", "face": {"normal": [-1, 0, 0], "near": [0, 5, 5]}}],
            "loads": [{"face": {"normal": [1, 0, 0], "near": [100, 5, 5]}, "force_N": [0, 0, -10]}], "mesh_size_mm": h, **kw}


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_mesh_convergence_cantilever_pass(tmp):
    t = F.run_structural(cad(fx.beam(), tmp), _beam_spec(5.0, convergence=True), MAT, tmp)
    c = check(t, "Mesh convergence")
    cv = t.details["convergence"]
    assert c.status == PASS and not c.critical
    assert cv["disp_change_pct"] <= 5 and cv["fine"]["nodes"] > cv["coarse"]["nodes"]
    assert abs(cv["fine"]["mesh_size_mm"] - 5.0 / 1.5) < 1e-9
    assert abs(cv["fine"]["max_displacement_mm"] - 1.3333) / 1.3333 < 0.03         # Euler-Bernoulli 1.333 mm
    assert t.status == PASS


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_mesh_convergence_flags_coarse_linear_mesh(tmp):
    t = F.run_structural(cad(fx.beam(), tmp), _beam_spec(5.0, convergence=True), MAT, tmp, order=1)   # stiff tet4
    c = check(t, "Mesh convergence")
    assert c.status == WARNING and t.details["convergence"]["disp_change_pct"] > 5
    assert "too coarse" in c.explanation


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_mesh_convergence_flags_stress_singularity(tmp):
    ss = {"material": BEAM_MAT, "constraints": [{"type": "fixed", "face": {"normal": [0, 0, -1], "near": [0, 0, 0]}}],
          "loads": [{"face": {"normal": [0, 0, 1], "near": [25, 0, 35]}, "force_N": [0, 0, -20]}], "mesh_size_mm": 2.0,
          "convergence": True}
    t = F.run_structural(cad(fx.t_shape(), tmp), ss, MAT, tmp)
    c = check(t, "Mesh convergence")
    cv = t.details["convergence"]
    assert c.status == WARNING and cv["disp_change_pct"] <= 5 and cv["stress_change_pct"] > 15
    assert "sharp corner" in c.explanation
    assert abs(c.location[0]) < 7 and abs(c.location[2] - 30) < 3          # peak sits at the unfilleted stem/arm corner


# ---------------- 0.2: loads and constraints on cylindrical faces ----------------

def _hoop_at_bore(t, ri, z_mid, band=2.0):
    """Hoop stress at the bore at mid-length, from CalculiX's own nodal stresses (integration points extrapolated to the
    nodes and averaged by the solver, .frd). Mean over bore-surface nodes within +-band of mid-length."""
    f = np.load(t.artifacts["fea_fields"])
    N, S = f["nodes"], f["s6_extrap"]
    r = np.hypot(N[:, 0], N[:, 1])
    sel = (np.abs(r - ri) < 1e-3) & (np.abs(N[:, 2] - z_mid) < band)
    c, s = N[sel, 0] / r[sel], N[sel, 1] / r[sel]
    hoop = S[sel, 0] * s ** 2 + S[sel, 1] * c ** 2 - 2 * S[sel, 3] * s * c      # e_theta = (-sin, cos, 0)
    return float(hoop.mean()), int(sel.sum())


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_internal_pressure_on_bore_matches_lame(tmp):
    ri, ro, L, p = 5.0, 10.0, 40.0, 2.0
    ss = {"material": BEAM_MAT, "constraints": [{"type": "fixed", "face": {"normal": [0, 0, -1], "near": [7.5, 0, 0]}}],
          "loads": [{"cylinder": {"near": [0, 0, 20], "axis": [0, 0, 1], "diameter": 10, "kind": "hole"}, "pressure_MPa": p}],
          "mesh_size_mm": 2.0}
    t = F.run_structural(cad(fx.tube(), tmp), ss, MAT, tmp)
    ld = t.details["loads"][0]
    assert abs(ld["found_diameter_mm"] - 10) < 1e-6 and ld["found_kind"] == "hole"
    assert abs(ld["area_mm2"] - 2 * np.pi * ri * L) / (2 * np.pi * ri * L) < 0.01
    assert np.linalg.norm(ld["force_N"]) < 1e-3 * p * ld["area_mm2"]           # radial pressure is self-equilibrated
    lame = p * (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)                          # 3.333 MPa
    hoop, n = _hoop_at_bore(t, ri, L / 2)
    assert n > 10
    assert abs(hoop - lame) / lame < 0.10, (hoop, lame)


@pytest.mark.skipif(F.find_ccx() is None, reason="CalculiX not installed")
def test_cylinder_constraint_and_force_and_missing_selector(tmp):
    m = cad(fx.tube(), tmp)
    ss = {"material": BEAM_MAT,
          "constraints": [{"type": "fixed", "cylinder": {"near": [0, 0, 20], "axis": [0, 0, 1], "diameter": 20, "kind": "boss"}}],
          "loads": [{"cylinder": {"near": [0, 0, 20], "axis": [0, 0, 1], "diameter": 10, "kind": "hole"}, "force_N": [100, 0, 0]}],
          "mesh_size_mm": 2.5}
    t = F.run_structural(m, ss, MAT, tmp)
    assert t.status == PASS, t.summary
    cn = t.details["constraints"][0]
    assert cn["found_kind"] == "boss" and abs(cn["found_diameter_mm"] - 20) < 1e-6 and cn["nodes"] > 50
    f = np.load(t.artifacts["fea_fields"])
    r_fixed = np.hypot(*f["nodes"][f["fixed"], :2].T)
    assert np.all(np.abs(r_fixed - 10) < 0.2)              # only outer-wall nodes (midsides sit on chords)
    assert t.details["loads"][0]["force_N"] == [100, 0, 0]
    # a cylinder selector on a part with no cylinders must stop the setup, not guess
    bad = dict(ss, constraints=[{"type": "fixed", "cylinder": {"near": [0, 5, 5], "axis": [1, 0, 0], "diameter": 4, "kind": "hole"}}],
               loads=[{"face": {"normal": [1, 0, 0], "near": [100, 5, 5]}, "force_N": [0, 0, -10]}])
    tb = F.run_structural(cad(fx.beam(), tmp), bad, MAT, tmp)
    assert check(tb, "FEA setup").status == WARNING and "not found" in check(tb, "FEA setup").explanation


# ---------------- 0.2: mass properties ----------------

def test_mass_properties_offset_cylinder(tmp):
    import math
    from cadqa import massprops as MP
    m = cad(fx.offset_cylinder(), tmp)                # r 10, h 20, axis 3 mm off the Z axis
    V = math.pi * 10 ** 2 * 20
    mass = V * 1.24 / 1000                            # 7.791 g in PLA
    U = mass * 3.0
    om = 3000 * 2 * math.pi / 60
    spec = {"rotation": {"axis": [0, 0, 1], "origin": [0, 0, 0], "rpm": 3000}}
    t = MP.run_mass_properties(m, MAT, spec)
    d = t.details
    assert t.status == PASS and not t.critical
    assert abs(d["volume_mm3"] - V) / V < 1e-6 and abs(d["mass_g"] - mass) < 1e-4
    assert np.allclose(d["cg_mm"], [3, 0, 10], atol=1e-6)
    assert abs(d["cg_offset_mm"] - 3.0) < 1e-6 and abs(d["static_unbalance_gmm"] - U) < 1e-3
    assert abs(d["centrifugal_force_N"] - U * 1e-6 * om ** 2) < 1e-6 and abs(d["centrifugal_force_N"] - 2.307) < 0.01
    # a balance limit turns it into a pass/fail check
    bad = MP.run_mass_properties(m, MAT, {"rotation": dict(spec["rotation"], max_unbalance_gmm=10)})
    assert check(bad, "Static unbalance").status == FAIL and bad.status == FAIL and not bad.critical
    good = MP.run_mass_properties(m, MAT, {"rotation": dict(spec["rotation"], max_unbalance_gmm=30)})
    assert check(good, "Static unbalance").status == PASS
    # mesh-only fallback agrees with the tessellated volume
    mm = MP.run_mass_properties(M.load_model(m.mesh_path), MAT, spec)
    assert "mesh" in mm.details["method"] and abs(mm.details["volume_mm3"] - V) / V < 0.01
    assert abs(mm.details["cg_offset_mm"] - 3.0) < 0.01
    # centred cylinder: no unbalance
    c0 = MP.run_mass_properties(cad(fx.offset_cylinder(), tmp, params={"offset": 0.0}), MAT, spec)
    assert c0.details["static_unbalance_gmm"] < 1e-6


def test_mass_properties_is_informational_in_assessment(tmp):
    cfg = {"model_path": fx.bracket(), "spec": {}, "printer": PR, "material": MAT, "outdir": os.path.join(tmp, "qa")}
    out = R.run(cfg, tests=["cad_validity", "mass_properties"])
    mp = next(t for t in out["results"] if t["test"] == "mass_properties")
    assert mp["status"] == PASS and mp["category"] == "Dimensional compliance" and not mp["critical"]
    assert out["assessment"]["categories"]["Dimensional compliance"] == NOT_RUN     # an info PASS does not fill a category
    assert "mass_properties" not in report.REQUIRED_TESTS
    res = [dict(test=n, category="x", status=PASS, critical=True) for n in report.REQUIRED_TESTS]
    res.append(dict(test="mass_properties", category="Dimensional compliance", status=FAIL, critical=False))
    assert report.assess(res)["overall"] == "CONDITIONAL PASS"


# ---------------- 0.2: spec preview ----------------

def test_preview_flags_wrong_selectors_only(tmp):
    from cadqa import preview as PV
    from cadqa.__main__ import main
    spec = json.loads(json.dumps(SPEC))
    spec["dimensions"][2]["face_b"]["near"] = [20, 0, 12]               # D3 top face: near point 7 mm above the face
    spec["holes"][1]["diameter"] = 8.0                                   # H2: real hole is 5.5 mm
    spec["structural"] = {"constraints": [{"type": "fixed", "face": {"normal": [0, 0, -1], "near": [0, 0, 0]}}],
                          "loads": [{"face": {"normal": [0.7071, 0.7071, 0], "near": [0, 0, 20]}, "force_N": [0, 0, -5]},
                                    {"cylinder": {"near": [-30, 0, 2], "axis": [0, 0, 1], "diameter": 5.5, "kind": "hole"},
                                     "pressure_MPa": 1.0}]}
    res = PV.preview(fx.bracket(), spec)
    rows = {r["id"]: r for r in res["rows"]}
    warned = {k for k, r in rows.items() if r["warnings"]}
    assert warned == {"D3.face_b", "H2", "load[0]"}, warned
    assert abs(rows["D3.face_b"]["match_distance_mm"] - 7.0) < 1e-6
    assert abs(rows["H2"]["found"]["diameter_mm"] - 5.5) < 1e-9 and "31%" in rows["H2"]["warnings"][0]
    assert rows["load[0]"]["found"] is None and "found nothing" in rows["load[0]"]["warnings"][0]
    assert abs(rows["H1"]["found"]["length_mm"] - 5.0) < 1e-6 and rows["H1"]["match_distance_mm"] < 1e-9
    assert abs(rows["D6"]["match_distance_mm"]) < 1e-6 and abs(rows["constraint[0]"]["found"]["area_mm2"] - 2352.5) < 1
    assert abs(rows["load[1]"]["found"]["diameter_mm"] - 5.5) < 1e-9
    # CLI: table + preview.json, non-zero exit when anything is suspicious, zero on the correct spec
    sp = os.path.join(tmp, "spec.json")
    json.dump(spec, open(sp, "w"))
    assert main(["preview", "--model", fx.bracket(), "--spec", sp, "--out", tmp]) == 3
    js = load_json(os.path.join(tmp, "preview.json"))
    assert js["n_warnings"] == 3
    json.dump(SPEC, open(sp, "w"))
    assert main(["preview", "--model", fx.bracket(), "--spec", sp, "--out", tmp]) == 0


# ---------------- 0.2: project mode ----------------

def _finished_run(tmp, sub, params, name="bracket"):
    cfg = {"model_path": fx.bracket(), "spec": SPEC, "printer": PR, "material": MAT, "outdir": os.path.join(tmp, sub),
           "params": params, "name": name, "skip_orientation_study": True, "inspection_report": True}
    R.run(cfg, tests=["cad_validity", "dimensional", "holes", "watertight", "manifold", "mass_properties"])
    return cfg["outdir"]


def test_project_dossier_and_retest(tmp):
    from pypdf import PdfReader
    from cadqa import project as PJ
    from cadqa.__main__ import main
    good = _finished_run(tmp, "good", None, name="bracket")
    bad = _finished_run(tmp, "bad", {"hole_d": 5.0}, name="bracket_b")            # both holes undersize
    regs = {d: load_json(os.path.join(d, "defect_register.json")) for d in (good, bad)}
    n_crit = sum(1 for d in regs.values() for x in d if x["severity"] == "Critical")
    n_major = sum(1 for d in regs.values() for x in d if x["severity"] == "Major")
    assert n_crit >= 2
    out = os.path.join(tmp, "proj")
    assert main(["project", "--dirs", good, bad, "--out", out, "--title", "Test project"]) == 0
    sm = load_json(os.path.join(out, "project_summary.json"))
    assert sm["totals"]["parts"] == 2 and sm["totals"]["critical"] == n_crit and sm["totals"]["major"] == n_major
    assert len(sm["critical_major_defects"]) == n_crit + n_major
    parts = {p["part"]: p for p in sm["parts"]}
    assert parts["bracket_b"]["overall"] == FAIL and parts["bracket_b"]["defect_counts"]["Critical"] >= 2
    assert parts["bracket"]["defect_counts"]["Critical"] == 0
    assert parts["bracket"]["mass_g"] > 10 and parts["bracket"]["filament_g"] is None      # slicer not run: no number invented
    assert all(d["part"] == "bracket_b" for d in sm["critical_major_defects"] if d["severity"] == "Critical")
    pages = len(PdfReader(os.path.join(out, "project_dossier.pdf")).pages)
    parts_pages = sum(len(PdfReader(os.path.join(d, "inspection_sheet.pdf")).pages) for d in (good, bad))
    assert pages == len(PdfReader(os.path.join(out, "project_summary.pdf")).pages) + parts_pages
    # retest: the bad part re-run as fixed -> every baseline defect FIXED; against itself -> all STILL OPEN
    base = PJ.build_project([bad], os.path.join(tmp, "p_base"), title="Baseline")
    fixed = _finished_run(tmp, "fixed", None, name="bracket_b")
    rt = PJ.build_project([fixed], os.path.join(tmp, "p_fix"), baseline=base["json"])["summary"]["retest"]
    nb = len(base["summary"]["defects"])
    crit_b = sum(1 for x in base["summary"]["defects"] if x["severity"] == "Critical")
    assert rt["counts"]["FIXED"] >= crit_b and rt["counts"]["STILL OPEN"] + rt["counts"]["FIXED"] == nb
    assert all(x["class"] != "FIXED" or x["severity"] != "Critical" or x["part"] == "bracket_b" for x in rt["rows"])
    same = PJ.build_project([bad], os.path.join(tmp, "p_same"), baseline=base["json"])["summary"]["retest"]
    assert same["counts"] == {"NEW": 0, "STILL OPEN": nb, "FIXED": 0, "NOT RETESTED": 0}
    other = PJ.build_project([good], os.path.join(tmp, "p_other"), baseline=base["json"])["summary"]["retest"]
    assert other["counts"]["NOT RETESTED"] == nb and other["counts"]["FIXED"] == 0      # a part not re-run is never "fixed"
