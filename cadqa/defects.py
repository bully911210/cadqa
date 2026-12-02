"""Forensic defect register: every finding gets an ID, severity, location, evidence, correction and retest status."""
from __future__ import annotations

import numpy as np
from . import insights

PREFIX = {
    "dimensional": "DM", "holes": "HL", "cad_validity": "GE", "watertight": "GE", "manifold": "GE", "build_volume": "BV",
    "slicer": "SL", "layers": "LY", "clearance": "CL", "overhang": "OH", "structural": "ST", "orientation": "OR",
    "wall_thickness": "TH", "mass_properties": "MP",
}
INSIGHT_PREFIX = {
    "Peak stress": "ST", "Layer-line tension": "LA", "Thin wall": "TH", "Sharp internal corner": "SC",
    "Thin ligament": "LG", "Unsupported overhang": "OH", "Bearing / sliding": "WR",
}
SEV_RANK = {"Critical": 0, "Major": 1, "Minor": 2, "Observation": 3}
CORRECTIONS = {
    "DM": "Correct the driving parameter or sketch dimension to the specified nominal, regenerate, and rerun dimensional, mesh and slicer tests.",
    "HL": "Correct hole diameter/position in the parametric source; for printed fits, ream after printing or apply a calibrated hole compensation.",
    "GE": "Repair the CAD operation that produced invalid topology, or re-export at a finer tolerance; never hand-patch the mesh for production.",
    "BV": "Re-orient, scale is not permitted; otherwise split the part with alignment features.",
    "SL": "Review the slicer message; fix geometry or profile, then re-slice.",
    "LY": "Add supports, a chamfer, or re-orient so every island starts on material from the layer below.",
    "CL": "Adjust mating diameters to the fit class, using measured printer compensation.",
    "OR": "Adopt the recommended orientation if the load path allows it, then rerun structural and slicer tests.",
    "MP": "Rebalance the rotating part (move or remove mass so the centre of gravity lies on the rotation axis), then rerun mass properties.",
    "TH": "Increase local wall thickness to at least the minimum (whole number of extrusion lines), regenerate, rerun all tests.",
}


def _loc(c):
    l = c.get("location")
    if isinstance(l, list) and l and isinstance(l[0], (int, float)) and len(l) == 3:
        return l
    if isinstance(l, list) and l and isinstance(l[0], list) and len(l[0]) == 3:
        return l[0]
    if isinstance(l, dict):
        for v in l.values():
            if isinstance(v, list) and len(v) == 3:
                return v
    return None


def _sev_check(test, c):
    if c["status"] == "FAIL":
        return "Critical" if c.get("critical", True) and test.get("critical", True) else "Major"
    return "Minor"


def gcode_to_model(md, printer, p):
    """Map a G-code (bed) coordinate back to the model frame: the slicer centred the oriented part on the bed."""
    om = md.oriented_mesh()
    lo, hi = om.bounds
    bv = printer["build_volume"]
    q = np.array([p[0] - bv["x"] / 2 + (lo[0] + hi[0]) / 2, p[1] - bv["y"] / 2 + (lo[1] + hi[1]) / 2, p[2] + lo[2], 1.0])
    return (np.linalg.inv(md.orientation) @ q)[:3].round(3).tolist()


def build_register(md, results, spec, printer, material, repairs=None, initial_results=None):
    reg = []
    counters = {}

    def nid(prefix):
        counters[prefix] = counters.get(prefix, 0) + 1
        return f"{prefix}-{counters[prefix]:03d}"

    # findings from located engineering insights first (they carry the richest evidence)
    pts, F = insights.find_points(md, results, spec, printer, material)
    covered_tests = set()
    for p in pts:
        pre = next((v for k, v in INSIGHT_PREFIX.items() if p["category"].startswith(k)), "EN")
        sev = {"High": "Major", "Medium": "Minor", "Low": "Observation"}[p["severity"]]
        if pre == "TH" and any(t["test"] == "wall_thickness" and t["status"] == "FAIL" for t in results):
            sev = "Critical"
            covered_tests.add("wall_thickness")
        if pre == "ST" and any(t["test"] == "structural" and t["status"] == "FAIL" and t["critical"] for t in results) and p["severity"] == "High":
            sev = "Critical"
        if pre == "OH":
            covered_tests.add("overhang")
        reg.append({"id": nid(pre), "title": p["category"], "severity": sev, "status": "FAIL" if sev in ("Critical", "Major") else "REVIEW",
                    "location": p["location"], "measured": p["value"], "limit": p["limit"], "deviation": p.get("metric"),
                    "explanation": p["finding"], "correction": p["design_note"], "field": p["field"], "source": "engineering inspection"})
    # every failed / warned check from the tests
    for t in results:
        if t["test"] in ("structural",) or t["status"] in ("PASS", "NOT RUN"):
            continue
        if t["test"] in covered_tests and t["test"] in ("wall_thickness", "overhang"):
            continue
        pre = PREFIX.get(t["test"], "QA")
        for c in t["checks"]:
            if c["status"] in ("PASS", "NOT RUN"):
                continue
            if c["name"].startswith("Isolated thin samples"):
                continue
            sev = _sev_check(t, c)
            dev = c.get("deviation")
            loc = _loc(c)
            if t["test"] == "layers" and loc is not None:
                loc = gcode_to_model(md, printer, loc)
            reg.append({"id": nid(pre), "title": f"{t['test'].replace('_', ' ').title()}: {c['name']}", "severity": sev,
                        "status": c["status"], "location": loc, "measured": c.get("actual"), "limit": c.get("tolerance") or c.get("requested"),
                        "deviation": dev, "explanation": c.get("explanation", ""), "correction": CORRECTIONS.get(pre, "Review and correct at source, then retest."),
                        "field": {"wall_thickness": "thickness", "overhang": "overhang", "dimensional": "geometry", "holes": "geometry"}.get(t["test"], "geometry"),
                        "source": t["test"]})
    # retest status from the repair loop
    fixed_tests = set()
    for r in repairs or []:
        nr = r.get("new_result")
        prev = r.get("previous_result") or {}
        for k in prev:
            if nr == "all PASS" or (isinstance(nr, dict) and k not in nr):
                fixed_tests.add(k)
    corrected = []
    if initial_results is not None and repairs:
        for t in initial_results:
            if t["test"] in fixed_tests:
                for c in t["checks"]:
                    if c["status"] == "FAIL":
                        corrected.append({"id": nid("RX"), "title": f"{t['test'].replace('_', ' ').title()}: {c['name']}", "severity": "Critical",
                                          "status": "CORRECTED", "location": _loc(c), "measured": c.get("actual"),
                                          "limit": c.get("tolerance") or c.get("requested"), "deviation": c.get("deviation"),
                                          "explanation": "Failed in the original model; corrected by the automated repair loop and retested.",
                                          "correction": next((r["modification"] for r in repairs if t["test"] in (r.get("previous_result") or {})), ""),
                                          "field": "geometry", "source": t["test"], "retest": "Retested: PASS"})
    for d in reg:
        d["retest"] = "Outstanding"
    reg.sort(key=lambda d: (SEV_RANK[d["severity"]], d["id"]))
    return reg + corrected, F


NOT_ASSESSED = [
    ("Fatigue life", "Load history (cycles, amplitude, mean stress) and S-N data for the printed material."),
    ("Wear rate", "Contact pressure, sliding distance, friction coefficient and a wear coefficient for the material pair."),
    ("Thermal stress", "Operating temperature field and coefficient of thermal expansion."),
    ("Dynamic / impact response", "Time-varying load or impact energy and strain-rate material data."),
    ("Fracture / crack growth", "Fracture toughness and an initial flaw size for the printed material."),
    ("Contact pressure", "A multi-body assembly with defined contact pairs and friction."),
    ("Process (thermal) warping simulation", "A process simulator; this report uses a labelled geometric heuristic instead."),
]
