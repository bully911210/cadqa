"""Project mode: combine several finished runs into one summary (JSON + PDF) and one dossier PDF, with an optional
retest comparison against an earlier project summary (FIXED / STILL OPEN / NEW)."""
from __future__ import annotations

import datetime as dt
import html
import json
import os

import numpy as np

from .core import load_json, r as rnd

SEV_ORDER = {"Critical": 0, "Major": 1, "Minor": 2, "Observation": 3}
CLASS_COL = {"FIXED": "#1b7f3b", "STILL OPEN": "#b3261e", "NEW": "#d9480f", "NOT RETESTED": "#6b7280"}


def _res(results, name):
    return next((t for t in results if t["test"] == name), None)


def _prefix(did):
    return str(did).split("-")[0]


def read_run(d):
    """Pull the headline numbers and the defect register from one finished run directory."""
    rp = os.path.join(d, "qa_report.json")
    if not os.path.isfile(rp):
        raise FileNotFoundError(f"{d}: no qa_report.json (is this a finished cadqa run directory?)")
    rep = load_json(rp)
    meta, fa, results = rep.get("model", {}), rep.get("final_assessment", {}), rep.get("test_results", [])
    warn = []
    dp = os.path.join(d, "defect_register.json")
    if os.path.isfile(dp):
        reg = load_json(dp)
    else:
        reg = []
        warn.append(f"{d}: no defect_register.json (run without the inspection report); defects not listed for this part.")
    open_reg = [x for x in reg if x.get("status") != "CORRECTED"]
    sl = (_res(results, "slicer") or {}).get("details", {})
    st = _res(results, "structural") or {}
    sd = st.get("details", {}) if st.get("status") != "NOT RUN" else {}
    mp = (_res(results, "mass_properties") or {}).get("details", {})
    sheet = os.path.join(d, "inspection_sheet.pdf")
    part = {
        "part": meta.get("name"), "version": meta.get("version"), "run_dir": os.path.abspath(d), "date_time": meta.get("date_time"),
        "overall": fa.get("overall"), "categories": fa.get("categories", {}),
        "print_time": sl.get("estimated_time"), "print_time_s": sl.get("estimated_time_s"), "filament_g": sl.get("filament_g"),
        "peak_stress_MPa": sd.get("max_von_mises_MPa"), "safety_factor": sd.get("safety_factor"),
        "required_safety_factor": sd.get("required_safety_factor"), "structural_status": st.get("status", "NOT RUN"),
        "mass_g": mp.get("mass_g"),
        "defect_counts": {k: sum(1 for x in open_reg if x.get("severity") == k) for k in SEV_ORDER},
        "inspection_sheet": sheet if os.path.isfile(sheet) else None,
    }
    if part["inspection_sheet"] is None:
        warn.append(f"{d}: no inspection_sheet.pdf; this part is missing from the dossier body.")
    defects = [{"part": part["part"], "id": x.get("id"), "title": x.get("title"), "severity": x.get("severity"), "status": x.get("status"),
                "location": x.get("location"), "measured": x.get("measured"), "limit": x.get("limit"), "source": x.get("source")}
               for x in open_reg]
    return part, defects, warn


def _close(a, b, tol):
    if a.get("location") is None or b.get("location") is None:
        return a.get("location") is None and b.get("location") is None and a.get("title") == b.get("title"), 0.0
    d = float(np.linalg.norm(np.asarray(a["location"], float) - np.asarray(b["location"], float)))
    return d <= tol, d


def retest(baseline_defects, current_defects, current_parts, match_mm=5.0):
    """Match baseline to current defects: same part, same ID prefix (defect class) and location within match_mm
    (or both unlocated with the same title). Greedy nearest-first, one-to-one."""
    cand = []
    for i, b in enumerate(baseline_defects):
        for j, c in enumerate(current_defects):
            if b["part"] != c["part"] or _prefix(b["id"]) != _prefix(c["id"]):
                continue
            ok, dist = _close(b, c, match_mm)
            if ok:
                cand.append((dist, i, j))
    cand.sort()
    mb, mc, rows = {}, set(), []
    for dist, i, j in cand:
        if i in mb or j in mc:
            continue
        mb[i] = (j, dist)
        mc.add(j)
    for i, b in enumerate(baseline_defects):
        if i in mb:
            j, dist = mb[i]
            c = current_defects[j]
            rows.append({"class": "STILL OPEN", "part": b["part"], "baseline_id": b["id"], "current_id": c["id"], "title": c["title"],
                         "severity": c["severity"], "location": c["location"], "moved_mm": round(dist, 3)})
        elif b["part"] in current_parts:
            rows.append({"class": "FIXED", "part": b["part"], "baseline_id": b["id"], "current_id": None, "title": b["title"],
                         "severity": b["severity"], "location": b["location"], "moved_mm": None})
        else:
            rows.append({"class": "NOT RETESTED", "part": b["part"], "baseline_id": b["id"], "current_id": None, "title": b["title"],
                         "severity": b["severity"], "location": b["location"], "moved_mm": None})
    for j, c in enumerate(current_defects):
        if j not in mc:
            rows.append({"class": "NEW", "part": c["part"], "baseline_id": None, "current_id": c["id"], "title": c["title"],
                         "severity": c["severity"], "location": c["location"], "moved_mm": None})
    order = {"NEW": 0, "STILL OPEN": 1, "FIXED": 2, "NOT RETESTED": 3}
    rows.sort(key=lambda x: (order[x["class"]], x["part"] or "", SEV_ORDER.get(x["severity"], 9), x["current_id"] or x["baseline_id"] or ""))
    counts = {k: sum(1 for x in rows if x["class"] == k) for k in order}
    return {"rows": rows, "counts": counts, "match_mm": match_mm,
            "method": f"Same part, same defect-class ID prefix, location within {match_mm} mm (or both unlocated with the same title); "
                      "one-to-one, nearest first. Baseline parts absent from this project are NOT RETESTED, never FIXED."}


# ------------------------------------------------------------------ PDF
def _fmt(v, nd=2):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    if isinstance(v, list):
        return ", ".join(_fmt(x, nd) for x in v[:3])
    return str(v)


def summary_html(summary):
    from .inspection import CSS, ST_COL, SEV_COL

    def b(s):
        return f'<span class="b" style="background:{ST_COL.get(s, SEV_COL.get(s, "#444"))}">{html.escape(str(s))}</span>'
    tot = summary["totals"]
    gen = summary["generated"][:16].replace("T", " ")

    def hdr(t):
        return (f'<div class="hdr"><div><div class="t">{html.escape(t)}</div><div class="small">{html.escape(summary["title"])} · '
                f'{tot["parts"]} part(s) · {html.escape(gen)}</div></div><div class="s">PROJECT INSPECTION DOSSIER</div></div>')
    prow = "".join(
        f'<tr><td><b>{html.escape(str(p["part"]))}</b></td><td>{html.escape(str(p.get("version") or "-"))}</td><td>{b(p["overall"])}</td>'
        f'<td>{html.escape(str(p.get("print_time") or "-"))}</td><td>{_fmt(p.get("filament_g"), 1)}</td><td>{_fmt(p.get("mass_g"), 1)}</td>'
        f'<td>{_fmt(p.get("peak_stress_MPa"))}</td><td>{_fmt(p.get("safety_factor"))}'
        f'{(" / " + _fmt(p.get("required_safety_factor"), 1)) if p.get("safety_factor") is not None else ""}</td>'
        f'<td>{p["defect_counts"]["Critical"]}</td><td>{p["defect_counts"]["Major"]}</td><td>{p["defect_counts"]["Minor"]}</td>'
        f'<td class="small">{"included" if p.get("inspection_sheet") else "MISSING"}</td></tr>' for p in summary["parts"])
    drow = "".join(
        f'<tr><td>{html.escape(str(d["part"]))}</td><td><b>{html.escape(str(d["id"]))}</b></td><td>{b(d["severity"])}</td>'
        f'<td>{html.escape(str(d["title"]))}</td><td>{html.escape(_fmt(d.get("measured"), 3))}</td><td>{html.escape(_fmt(d.get("limit"), 3))}</td>'
        f'<td>{html.escape(_fmt(d.get("location"), 1))}</td></tr>' for d in summary["critical_major_defects"])
    kpi = "".join(f'<div class="card kpi"><div class="n">{v}</div><div class="l">{html.escape(k)}</div></div>' for k, v in
                  [("Parts", tot["parts"]), ("Passed", tot["by_overall"].get("PASS", 0)), ("Failed", tot["by_overall"].get("FAIL", 0)),
                   ("Critical defects", tot["critical"]), ("Major defects", tot["major"])])
    pages = [f"""<div class="page">{hdr("Project summary")}
<div class="grid" style="grid-template-columns: repeat(5, 1fr); margin-bottom:6pt">{kpi}</div>
<h2>Part verdicts</h2><table><tr><th>Part</th><th>Version</th><th>Overall</th><th>Print time</th><th>Filament g</th><th>Solid mass g</th>
<th>Peak stress MPa</th><th>Safety factor / req.</th><th>Critical</th><th>Major</th><th>Minor</th><th>Sheet</th></tr>{prow}</table>
<p class="small">Print time and filament come from the real slicer run of each part ("-" where the slicer test was not run). Peak stress is the maximum
von Mises stress from the FEA ("-" where structural analysis was not run or not supplied). Solid mass assumes 100% infill.
Each part's full inspection sheet follows this summary in the order listed.</p>
{('<h2>Notes</h2><ul class="small">' + ''.join(f'<li>{html.escape(w)}</li>' for w in summary.get("warnings", [])) + '</ul>') if summary.get("warnings") else ''}
</div>""",
             f"""<div class="page">{hdr("Critical and major defects, all parts")}
<table><tr><th>Part</th><th>ID</th><th>Severity</th><th>Finding</th><th>Measured</th><th>Limit</th><th>Location (mm)</th></tr>
{drow or '<tr><td colspan=7>No critical or major defects recorded.</td></tr>'}</table></div>"""]
    rt = summary.get("retest")
    if rt:
        rrow = "".join(
            f'<tr><td><span class="b" style="background:{CLASS_COL[x["class"]]}">{html.escape(x["class"])}</span></td>'
            f'<td>{html.escape(str(x["part"]))}</td><td>{html.escape(str(x["baseline_id"] or "-"))}</td><td>{html.escape(str(x["current_id"] or "-"))}</td>'
            f'<td>{b(x["severity"])}</td><td>{html.escape(str(x["title"]))}</td><td>{html.escape(_fmt(x.get("location"), 1))}</td></tr>'
            for x in rt["rows"])
        c = rt["counts"]
        pages.append(f"""<div class="page">{hdr("Retest against baseline")}
<p>Baseline: {html.escape(str(summary.get("baseline", {}).get("title", "")))} ({html.escape(str(summary.get("baseline", {}).get("generated", ""))[:16].replace("T", " "))}).
Fixed {c["FIXED"]}, still open {c["STILL OPEN"]}, new {c["NEW"]}, not retested {c["NOT RETESTED"]}.</p>
<table><tr><th>Class</th><th>Part</th><th>Baseline ID</th><th>Current ID</th><th>Severity</th><th>Finding</th><th>Location (mm)</th></tr>
{rrow or '<tr><td colspan=7>No defects in either run.</td></tr>'}</table><p class="small">{html.escape(rt["method"])}</p></div>""")
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(pages)}</body></html>'


def build_project(dirs, outdir, title="Project inspection dossier", baseline=None, match_mm=5.0):
    os.makedirs(outdir, exist_ok=True)
    parts, defects, warns = [], [], []
    for d in dirs:
        p, df, w = read_run(d)
        parts.append(p)
        defects.extend(df)
        warns.extend(w)
    names = [p["part"] for p in parts]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        warns.append(f"Part name(s) {dup} appear more than once; retest matching treats them as one part.")
    by_overall = {}
    for p in parts:
        by_overall[p["overall"]] = by_overall.get(p["overall"], 0) + 1
    cm = sorted([x for x in defects if x["severity"] in ("Critical", "Major")],
                key=lambda x: (SEV_ORDER[x["severity"]], names.index(x["part"]), str(x["id"])))
    summary = {"title": title, "generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "parts": parts,
               "totals": {"parts": len(parts), "by_overall": by_overall,
                          "critical": sum(p["defect_counts"]["Critical"] for p in parts),
                          "major": sum(p["defect_counts"]["Major"] for p in parts),
                          "minor": sum(p["defect_counts"]["Minor"] for p in parts),
                          "observation": sum(p["defect_counts"]["Observation"] for p in parts)},
               "critical_major_defects": cm, "defects": defects, "warnings": warns}
    if baseline:
        base = load_json(baseline)
        summary["baseline"] = {"path": os.path.abspath(baseline), "title": base.get("title"), "generated": base.get("generated")}
        summary["retest"] = retest(base.get("defects", []), defects, set(names), match_mm)
    summary = rnd(summary)
    jp = os.path.join(outdir, "project_summary.json")
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)
    hp = os.path.join(outdir, "project_summary.html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(summary_html(summary))
    spdf = dossier = None
    try:
        from weasyprint import HTML
        spdf = os.path.join(outdir, "project_summary.pdf")
        HTML(hp).write_pdf(spdf)
    except Exception as e:
        summary["warnings"].append(f"Summary PDF not produced: {e}")
    if spdf:
        from pypdf import PdfWriter
        w = PdfWriter()
        w.append(spdf, outline_item="Project summary")
        for p in parts:
            if p.get("inspection_sheet"):
                w.append(p["inspection_sheet"], outline_item=f"{p['part']} (v{p.get('version')})")
        dossier = os.path.join(outdir, "project_dossier.pdf")
        with open(dossier, "wb") as f:
            w.write(f)
        w.close()
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)
    return {"summary": summary, "json": jp, "html": hp, "summary_pdf": spdf, "dossier_pdf": dossier}
