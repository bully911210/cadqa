"""cadqa command line.

  python -m cadqa env                                  # environment + dependency report
  python -m cadqa run --model part.py --spec spec.json --printer sparkx_i7 --material pla --out qa_out [--repair]
  python -m cadqa selftest                             # run the defect-fixture test suite
  python -m cadqa template --out spec.json             # write a starter dimensional spec
  python -m cadqa preview --model part.py --spec spec.json [--params '{...}'] [--out dir]   # resolve selectors, no tests
  python -m cadqa project --dirs qa/a qa/b --out project_out [--title T] [--baseline old/project_summary.json]
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import platform
import shutil
import subprocess
import sys

from .core import load_json
from . import run as R, slicer, fea

HERE = os.path.dirname(os.path.abspath(__file__))


def env():
    rep = {"python": sys.version.split()[0], "platform": platform.platform(), "modules": {}, "tools": {}}
    for m in ["numpy", "scipy", "trimesh", "manifold3d", "rtree", "networkx", "cadquery", "OCP", "gmsh", "matplotlib", "weasyprint"]:
        try:
            mod = importlib.import_module(m)
            rep["modules"][m] = getattr(mod, "__version__", "ok")
        except Exception as e:
            rep["modules"][m] = f"MISSING ({type(e).__name__})"
    rep["tools"]["slicer"] = slicer.find_slicer() or "MISSING"
    rep["tools"]["calculix_ccx"] = fea.find_ccx() or "MISSING"
    rep["tools"]["freecadcmd"] = shutil.which("freecadcmd") or shutil.which("FreeCADCmd") or "not found (optional)"
    rep["tools"]["orca-slicer"] = shutil.which("orca-slicer") or "not found (optional)"
    need = {"trimesh": "pip install trimesh rtree networkx scipy", "manifold3d": "pip install manifold3d",
            "cadquery": "pip install cadquery", "gmsh": "pip install gmsh (Linux also needs libglu1-mesa)",
            "matplotlib": "pip install matplotlib", "weasyprint": "pip install weasyprint (PDF only)"}
    rep["install_hints"] = {k: v for k, v in need.items() if str(rep["modules"].get(k, "")).startswith("MISSING")}
    if rep["tools"]["slicer"] == "MISSING":
        rep["install_hints"]["slicer"] = "Install PrusaSlicer (Linux: apt install prusa-slicer; Windows: prusa-slicer-console.exe on PATH)"
    if rep["tools"]["calculix_ccx"] == "MISSING":
        rep["install_hints"]["ccx"] = "Install CalculiX (Linux: apt install calculix-ccx; Windows: bConverged CalculiX build, ccx.exe on PATH)"
    print(json.dumps(rep, indent=2))
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cadqa")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("env")
    sub.add_parser("selftest")
    ri = sub.add_parser("reinspect", help="rebuild inspection sheet + 3D viewer from a finished run")
    ri.add_argument("--dir", required=True)
    ri.add_argument("--model", required=True)
    ri.add_argument("--spec")
    ri.add_argument("--printer", default="sparkx_i7")
    ri.add_argument("--material", default="pla")
    pv = sub.add_parser("preview", help="resolve every selector in a spec (faces, holes, FEA loads/constraints) without running tests")
    pv.add_argument("--model", required=True)
    pv.add_argument("--spec", required=True)
    pv.add_argument("--structural", help="structural load case JSON (else spec['structural'])")
    pv.add_argument("--params", help="JSON dict of CadQuery parameter overrides")
    pv.add_argument("--out", default=".", help="directory for preview.json")
    pj = sub.add_parser("project", help="combine finished runs into a project summary and one dossier PDF")
    pj.add_argument("--dirs", nargs="+", required=True, help="output directories of finished runs (qa_report.json inside)")
    pj.add_argument("--out", default="project_out")
    pj.add_argument("--title", default="Project inspection dossier")
    pj.add_argument("--baseline", help="project_summary.json of an earlier project run, for the retest table")
    pj.add_argument("--match-mm", type=float, default=5.0, help="location distance for matching defects in the retest table")
    t = sub.add_parser("template")
    t.add_argument("--out", default="spec.json")
    r = sub.add_parser("run")
    r.add_argument("--model", required=True, help="STEP, CadQuery .py (build(params)/result), or STL/3MF")
    r.add_argument("--spec", help="dimensional + requirements spec JSON")
    r.add_argument("--printer", default="sparkx_i7")
    r.add_argument("--material", default="pla")
    r.add_argument("--assembly", help="assembly/fit spec JSON")
    r.add_argument("--structural", help="structural load case JSON")
    r.add_argument("--params", help="JSON dict of CadQuery parameter overrides")
    r.add_argument("--out", default="qa_out")
    r.add_argument("--name")
    r.add_argument("--version", default="1")
    r.add_argument("--repair", action="store_true")
    r.add_argument("--max-iter", type=int, default=3)
    r.add_argument("--tests", help="comma list subset: " + ",".join(R.ALL_TESTS))
    r.add_argument("--no-inspection", action="store_true", help="skip the visual inspection report (sheet + 3D viewer)")
    r.add_argument("--slicer-path")
    r.add_argument("--slicer-ini", help="extra PrusaSlicer .ini exported from your real profile (appended last)")
    a = ap.parse_args(argv)
    if a.cmd == "env":
        env()
        return 0
    if a.cmd == "selftest":
        return subprocess.call([sys.executable, "-m", "pytest", "-q", os.path.join(HERE, "tests")])
    if a.cmd == "reinspect":
        from . import inspection
        spec = load_json(a.spec) if a.spec else {}
        cfg = {"model_path": a.model, "spec": spec, "printer": R.load_config("printers", a.printer),
               "material": R.load_config("materials", a.material), "structural": spec.get("structural"), "outdir": a.dir}
        print(json.dumps({k: v for k, v in inspection.rebuild(a.dir, cfg).items() if k != "figures"}, indent=1))
        return 0
    if a.cmd == "preview":
        from . import preview as PV
        spec = load_json(a.spec)
        res = PV.preview(a.model, spec, json.loads(a.params) if a.params else None,
                         load_json(a.structural) if a.structural else None)
        print(PV.format_table(res))
        print(f"\npreview.json: {PV.write(res, a.out)}")
        return 0 if res["n_warnings"] == 0 else 3
    if a.cmd == "project":
        from . import project as PJ
        res = PJ.build_project(a.dirs, a.out, title=a.title, baseline=a.baseline, match_mm=a.match_mm)
        t = res["summary"]["totals"]
        print(f"{t['parts']} part(s): {t['by_overall']}. Critical {t['critical']}, Major {t['major']}.")
        if res["summary"].get("retest"):
            print(f"Retest vs baseline: {res['summary']['retest']['counts']}")
        print(f"Summary JSON: {res['json']}\nSummary PDF:  {res['summary_pdf']}\nDossier PDF:  {res['dossier_pdf']}")
        for w in res["summary"].get("warnings", []):
            print(f"  ! {w}")
        return 0
    if a.cmd == "template":
        src = os.path.join(HERE, "schemas", "example_spec.json")
        shutil.copy(src, a.out)
        print(f"wrote {a.out}")
        return 0
    spec = load_json(a.spec) if a.spec else {}
    cfg = {"model_path": a.model, "spec": spec, "printer": R.load_config("printers", a.printer),
           "material": R.load_config("materials", a.material), "outdir": a.out, "name": a.name, "version": a.version,
           "assembly": load_json(a.assembly) if a.assembly else spec.get("assembly"),
           "structural": load_json(a.structural) if a.structural else spec.get("structural"),
           "params": json.loads(a.params) if a.params else None, "base_dir": os.path.dirname(os.path.abspath(a.assembly or a.model)),
           "slicer_path": a.slicer_path, "slicer_ini": a.slicer_ini, "inspection_report": not a.no_inspection}
    tests = a.tests.split(",") if a.tests else None
    res = R.run(cfg, repair=a.repair, max_iter=a.max_iter, tests=tests)
    fa = res["assessment"]
    print(f"\nOVERALL: {fa['overall']}")
    for c, s in fa["categories"].items():
        print(f"  {c:<26} {s}")
    for t in res["results"]:
        print(f"  - {t['test']:<15} {t['status']:<8} {t['summary']}")
    for x in fa["reasons"]:
        print(f"  * {x}")
    for x in fa.get("human_intervention", []):
        print(f"  ! HUMAN: {x}")
    ins = res.get("inspection") or {}
    if ins:
        print(f"\nInspection sheet (PDF): {ins.get('sheet_pdf')}\nInteractive 3D report:  {ins.get('viewer')}\nDefects registered:     {ins.get('defects')}")
    print(f"\nReport: {res['paths']['html']}\nJSON:   {res['paths']['json']}\nPDF:    {res['paths']['pdf']}")
    return 0 if fa["overall"] in ("PASS", "CONDITIONAL PASS") else 2


if __name__ == "__main__":
    sys.exit(main())
