"""PART 12: structured QA report (JSON + HTML + PDF) and the final assessment logic."""
from __future__ import annotations

import datetime as dt
import html
import json
import os

from .core import PASS, FAIL, WARNING, NOT_RUN, CATEGORY, INFORMATIONAL, r

CATEGORIES = ["CAD geometry validity", "Dimensional compliance", "Mesh validity", "Printability", "Structural analysis"]
# tests that must run for an overall PASS (structural only when the user marks it required)
REQUIRED_TESTS = ["cad_validity", "dimensional", "watertight", "manifold", "wall_thickness", "overhang", "build_volume", "slicer"]


def assess(results, structural_required=False, mesh_only=False):
    by = {t["test"]: t for t in results}
    cats = {}
    for c in CATEGORIES:
        ts = [t for t in results if t["category"] == c and not (t["test"] in INFORMATIONAL and t["status"] in (PASS, NOT_RUN))]
        if not ts:
            cats[c] = NOT_RUN
            continue
        st = [t["status"] for t in ts]
        if any(t["status"] == FAIL and t["critical"] for t in ts):
            cats[c] = FAIL
        elif all(s == NOT_RUN for s in st):
            cats[c] = NOT_RUN
        elif WARNING in st or FAIL in st or NOT_RUN in st:
            cats[c] = "CONDITIONAL PASS"
        else:
            cats[c] = PASS
    required = list(REQUIRED_TESTS)
    if structural_required:
        required.append("structural")
    missing = [t for t in required if t not in by or by[t]["status"] == NOT_RUN]
    if mesh_only and "cad_validity" in missing:
        missing.remove("cad_validity")
    crit_fail = [t["test"] for t in results if t["status"] == FAIL and t["critical"]]
    warnings = [t["test"] for t in results if t["status"] in (WARNING,) or (t["status"] == FAIL and not t["critical"])]
    if crit_fail:
        overall = FAIL
    elif missing:
        overall = "INCOMPLETE"
    elif warnings or mesh_only or any(by[t]["status"] == NOT_RUN and by[t]["critical"] for t in by if t not in required):
        overall = "CONDITIONAL PASS"
    else:
        overall = PASS
    reasons = []
    if crit_fail:
        reasons.append(f"Critical failures: {', '.join(crit_fail)}.")
    if missing:
        reasons.append(f"Required tests not performed: {', '.join(missing)}.")
    if warnings:
        reasons.append(f"Warnings to resolve or accept: {', '.join(sorted(set(warnings)))}.")
    if mesh_only:
        reasons.append("Mesh-only input: no CAD-kernel validation; dimensions measured from tessellation.")
    st = by.get("structural")
    if st is None or st["status"] == NOT_RUN:
        reasons.append("Structural suitability NOT assessed: no strength claim is made.")
    print_ready = overall == PASS
    return {"overall": overall, "categories": cats, "reasons": reasons,
            "print_ready_claim": ("All required tests passed under the stated printer/material configuration. Physical print "
                                  "success is still not guaranteed.") if print_ready else
            "NOT claimed print-ready: see reasons."}


def build_report(meta, printer, material, results, assessment, repairs, outdir, base="qa_report"):
    rep = {"model": meta, "printer_configuration": _printer_block(printer, material), "test_results": results,
           "final_assessment": assessment, "repair_log": repairs,
           "generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
           "statement": "Every claim in this report is backed by a test result, a documented assumption or a stated limitation."}
    rep = r(rep)
    os.makedirs(outdir, exist_ok=True)
    jp = os.path.join(outdir, base + ".json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2, default=str)
    hp = os.path.join(outdir, base + ".html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(render_html(rep, outdir))
    pp = None
    try:
        from weasyprint import HTML
        pp = os.path.join(outdir, base + ".pdf")
        HTML(hp, base_url=outdir).write_pdf(pp)
    except Exception as e:
        rep.setdefault("notes", []).append(f"PDF not produced: {e}")
    return {"json": jp, "html": hp, "pdf": pp}


def _printer_block(p, m):
    return {"printer_model": p.get("name"), "build_volume": p.get("build_volume"), "nozzle_diameter": p.get("nozzle_diameter"),
            "filament_material": m.get("name"), "filament_profile": m.get("id"), "layer_height": p.get("layer_height"),
            "line_width": p.get("line_width"), "perimeters": p.get("perimeters"),
            "required_wall_perimeters": m.get("min_wall_perimeters") or p.get("required_wall_perimeters"),
            "overhang_threshold_deg": m.get("overhang_max_deg"), "brim_width": p.get("brim_width"),
            "calibration": p.get("calibration")}


COL = {PASS: "#1b7f3b", FAIL: "#b3261e", WARNING: "#a86400", NOT_RUN: "#666", "CONDITIONAL PASS": "#a86400", "INCOMPLETE": "#555"}


def _badge(s):
    return f'<span class="b" style="background:{COL.get(s, "#444")}">{html.escape(str(s))}</span>'


def _fmt(v):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.4g}"
    s = json.dumps(v, default=str) if isinstance(v, (list, dict)) else str(v)
    return html.escape(s if len(s) < 160 else s[:157] + "…")


def render_html(rep, outdir):
    m, fa = rep["model"], rep["final_assessment"]
    rows = []
    for t in rep["test_results"]:
        rows.append(f'<h3>{html.escape(t["test"])} {_badge(t["status"])} <small>{html.escape(t["category"])}'
                    f'{"" if t["critical"] else " · non-critical"}</small></h3><p>{html.escape(t["summary"])}</p>')
        if t["checks"]:
            rows.append("<table><tr><th>Check</th><th>Status</th><th>Requested</th><th>Actual</th><th>Tolerance</th>"
                        "<th>Deviation</th><th>Location</th><th>Explanation</th></tr>")
            for c in t["checks"]:
                rows.append(f"<tr><td>{html.escape(c['name'])}</td><td>{_badge(c['status'])}</td><td>{_fmt(c['requested'])}</td>"
                            f"<td>{_fmt(c['actual'])}</td><td>{_fmt(c['tolerance'])}</td><td>{_fmt(c['deviation'])}</td>"
                            f"<td>{_fmt(c['location'])}</td><td>{html.escape(c['explanation'] or '')}</td></tr>")
            rows.append("</table>")
        png = (t.get("artifacts") or {}).get("heatmap_png")
        if png and os.path.exists(png):
            rows.append(f'<img src="{html.escape(os.path.relpath(png, outdir))}" style="max-width:100%">')
        keep = {k: v for k, v in (t.get("details") or {}).items() if k in
                ("assumptions", "limitations", "limitation", "material_used", "loads", "constraints", "recommendation",
                 "orientation_ranking", "estimated_time", "filament_g", "filament_cm3", "layers", "thin_regions",
                 "support_extra_cm3", "regions", "alternatives", "fits", "note", "gaps", "convergence")}
        if keep:
            rows.append("<details><summary>Details</summary><pre>" + html.escape(json.dumps(keep, indent=1, default=str)) + "</pre></details>")
    cats = "".join(f"<tr><td>{c}</td><td>{_badge(s)}</td></tr>" for c, s in fa["categories"].items())
    reps = rep.get("repair_log") or []
    rep_rows = "".join(
        f"<tr><td>{x.get('iteration')}</td><td>{html.escape(x.get('problem', ''))}</td><td>{html.escape(x.get('root_cause', ''))}</td>"
        f"<td>{html.escape(x.get('modification', ''))}</td><td>{_fmt(x.get('previous_result'))}</td><td>{_fmt(x.get('new_result'))}</td></tr>"
        for x in reps)
    pc = rep["printer_configuration"]
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>QA report - {html.escape(str(m.get('name')))}</title>
<style>body{{font-family:Inter,Arial,sans-serif;margin:28px;color:#111;font-size:12px}} table{{border-collapse:collapse;width:100%;margin:6px 0 14px}}
td,th{{border:1px solid #ccc;padding:4px 6px;vertical-align:top;text-align:left}} th{{background:#f2f2f2}}
.b{{color:#fff;padding:2px 7px;border-radius:3px;font-size:11px;font-weight:600}} h1{{margin-bottom:2px}} small{{color:#666;font-weight:normal}}
.big{{font-size:20px}} pre{{white-space:pre-wrap;font-size:10px;background:#fafafa;padding:6px}}</style></head><body>
<h1>3D model QA report</h1><p class="big">Overall: {_badge(fa['overall'])}</p>
<p>{html.escape(fa['print_ready_claim'])}</p><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in fa['reasons'])}</ul>
<h2>Model information</h2><table>{''.join(f'<tr><th>{html.escape(k)}</th><td>{_fmt(v)}</td></tr>' for k, v in m.items())}</table>
<h2>Printer configuration</h2><table>{''.join(f'<tr><th>{html.escape(k)}</th><td>{_fmt(v)}</td></tr>' for k, v in pc.items())}</table>
<h2>Final assessment</h2><table>{cats}</table>
<h2>Test results</h2>{''.join(rows)}
<h2>Repair log</h2>{'<p>No automated repairs attempted.</p>' if not reps else '<table><tr><th>Iter</th><th>Problem</th><th>Root cause</th><th>Modification</th><th>Previous</th><th>New</th></tr>' + rep_rows + '</table>'}
<p><small>Generated {html.escape(rep['generated'])}. {html.escape(rep['statement'])}</small></p></body></html>"""
