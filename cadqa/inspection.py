"""Virtual engineering inspection report: field maps rendered on the geometry, forensic defect register with
zoom-ins, PDF results sheet and an interactive 3D inspection page. Geometry is never modified: maps are colours only."""
from __future__ import annotations

import base64
import datetime as dt
import html
import json
import math
import os

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

from . import render as RD, defects as DF, printability as P, orient as OR, layers as LY
from .validity import merged
from .core import r as rnd

SEV_COL = {"Critical": "#b3261e", "Major": "#d9480f", "Minor": "#a86400", "Observation": "#5f6b7a"}
ST_COL = {"PASS": "#1b7f3b", "FAIL": "#b3261e", "WARNING": "#a86400", "NOT RUN": "#6b7280", "CONDITIONAL PASS": "#a86400",
          "INCOMPLETE": "#4b5563", "REVIEW": "#a86400", "CORRECTED": "#1b7f3b"}


def _res(results, name):
    return next((t for t in results if t["test"] == name), None)


def _fmt(v, nd=3):
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:.{nd}f}".rstrip("0").rstrip(".") if abs(v) < 1e5 else f"{v:.3g}"
    if isinstance(v, list):
        return ", ".join(_fmt(x, nd) for x in v[:6]) + (" ..." if len(v) > 6 else "")
    return str(v)


# ------------------------------------------------------------------ fields
def collect_fields(out):
    md, results, cfg = out["model"], out["results"], out["cfg"]
    printer, material, spec = cfg["printer"], cfg["material"], cfg["spec"]
    pm = merged(md.mesh)
    V, Fc = pm.vertices, pm.faces
    flds = {"part": {"V": V, "F": Fc}}
    wt = _res(results, "wall_thickness")
    tmin = (wt or {}).get("details", {}).get("min_required_mm")
    npz = ((wt or {}).get("artifacts") or {}).get("thickness_field")
    if npz and os.path.exists(npz):
        d = np.load(npz)
        flds["thick"] = {"V": d["vertices"], "F": d["faces"], "face": d["face_thickness"], "tmin": float(d["tmin"])}
    # overhang angle in print orientation (same face order)
    Vt = (np.c_[V, np.ones(len(V))] @ md.orientation.T)[:, :3]
    tri = Vt[Fc]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
    ang = np.degrees(np.arcsin(np.clip(-n[:, 2], 0, 1)))
    on_bed = np.all(tri[:, :, 2] <= Vt[:, 2].min() + 0.05, axis=1)
    ang[on_bed] = 0
    thr = (spec.get("supports", {}) or {}).get("overhang_threshold_deg") or material.get("overhang_max_deg", 45)
    flds["overhang"] = {"face": ang, "thr": thr}
    # warp heuristic (vertices of a merged oriented copy, mapped back)
    import trimesh
    om = trimesh.Trimesh(Vt, Fc, process=False)
    risk, info = OR.warp_risk_field(om, material, printer)
    Vw = (np.c_[info["vertices"], np.ones(len(info["vertices"]))] @ np.linalg.inv(md.orientation).T)[:, :3] if "vertices" in info else V
    flds["warp"] = {"V": Vw, "F": info.get("faces", Fc), "vert": risk, "info": {k: v for k, v in info.items() if k not in ("vertices", "faces")}}
    # printability composite per face (0 ok .. 1 problem)
    comp = np.zeros(len(Fc))
    comp = np.maximum(comp, np.where(ang > thr, 0.75, 0))
    if "thick" in flds and len(flds["thick"]["face"]) == len(Fc):
        th = flds["thick"]["face"]
        comp = np.maximum(comp, np.where(th < flds["thick"]["tmin"], 1.0, np.where(th < 1.5 * flds["thick"]["tmin"], 0.45, 0)))
    if len(flds["warp"]["vert"]) == len(V):
        comp = np.maximum(comp, 0.6 * risk[Fc].mean(axis=1))
    flds["print"] = {"face": comp}
    return flds, tmin


def thick_vmax(th):
    """Colour range that resolves thin walls: up to the median wall, at least 5 x the minimum, at most 12 mm."""
    med = float(np.nanpercentile(th["face"], 50))
    return float(min(max(5 * th["tmin"], med), 12.0))


# ------------------------------------------------------------------ static figures
def figures(out, flds, reg, F, figdir):
    os.makedirs(figdir, exist_ok=True)
    md, results = out["model"], out["results"]
    figs = {}
    V, Fc = flds["part"]["V"], flds["part"]["F"]
    callouts = [(d["id"], d["location"]) for d in reg if d.get("location") and d["severity"] in ("Critical", "Major")][:8]
    figs["cover"] = RD.render(V, Fc, os.path.join(figdir, "cover.png"), view="iso", callouts=callouts, size=(6.2, 4.6),
                              title="Inspected geometry (as modelled)")
    figs["cover_back"] = RD.render(V, Fc, os.path.join(figdir, "cover_back.png"), view="iso_back", size=(4, 3.2))
    dmk = [(d["id"], d["location"]) for d in reg if d["id"][:2] in ("DM", "HL") and d.get("location")]
    holes = (_res(results, "holes") or {}).get("details", {}).get("holes", [])
    dmk += [(h["id"], h["centre"]) for h in holes if h.get("centre")]
    figs["dims"] = RD.render(V, Fc, os.path.join(figdir, "dims.png"), view="top", callouts=dmk[:10], size=(5.2, 4.0),
                             title="Feature map (top view)")
    if "thick" in flds:
        th = flds["thick"]
        vmax = thick_vmax(th)
        for v in ("iso", "iso_back"):
            figs[f"thick_{v}"] = RD.render(th["V"], th["F"], os.path.join(figdir, f"thick_{v}.png"), field=th["face"], vmin=0, vmax=vmax,
                                           cmap="turbo_r", view=v, cbar_label="wall thickness (mm)", size=(4.6, 3.6),
                                           title=f"Wall thickness, min req. {th['tmin']:.2f} mm")
    oh = flds["overhang"]
    figs["overhang"] = RD.render(V, Fc, os.path.join(figdir, "overhang.png"), field=oh["face"], vmin=0, vmax=90, cmap="inferno",
                                 view="bottom_iso", highlight=oh["face"] > oh["thr"], cbar_label="overhang angle from vertical (deg)",
                                 size=(4.6, 3.6), title=f"Overhang (magenta > {oh['thr']} deg, needs support)")
    w = flds["warp"]
    figs["warp"] = RD.render(w["V"], w["F"], os.path.join(figdir, "warp.png"), field=RD.node_to_face(w["F"], w["vert"]), vmin=0, vmax=1,
                             cmap="magma", view="bottom_iso", cbar_label="warp/lift risk index (heuristic)", size=(4.6, 3.6),
                             title="Thermal / warping risk (HEURISTIC)")
    figs["print"] = RD.render(V, Fc, os.path.join(figdir, "print.png"), field=flds["print"]["face"], vmin=0, vmax=1, cmap="RdYlGn_r",
                              view="iso", cbar_label="printability concern (0 ok, 1 problem)", size=(4.6, 3.6), title="Printability composite")
    if F is not None:
        Vn, Ft = F["nodes_model"], F["tris"]
        um = np.linalg.norm(F["u_model"], axis=1)
        size = float(np.ptp(Vn, axis=0).max())
        ex = 0.08 * size / (um.max() + 1e-12)
        mat = F["details"]["material_used"]
        fixed, loaded = F["fixed"], F["loaded"]
        bc = [("FIX", Vn[fixed].mean(axis=0))] if len(fixed) else []
        if len(loaded):
            bc.append(("LOAD", Vn[loaded].mean(axis=0)))
        figs["stress"] = RD.render(Vn, Ft, os.path.join(figdir, "stress.png"), field=RD.node_to_face(Ft, F["vm"]), cmap="turbo",
                                   cbar_label="von Mises (MPa)", callouts=bc, size=(4.6, 3.6), title="Von Mises stress, with fixture and load")
        figs["sf"] = RD.render(Vn, Ft, os.path.join(figdir, "sf.png"), field=np.minimum(RD.node_to_face(Ft, F["sf"]), 10), vmin=0, vmax=10,
                               cmap="RdYlGn", cbar_label="factor of safety (capped at 10)", size=(4.6, 3.6), title="Factor of safety")
        figs["disp_true"] = RD.render(Vn + F["u_model"], Ft, os.path.join(figdir, "disp_true.png"), field=RD.node_to_face(Ft, um),
                                      cmap="viridis", cbar_label="displacement (mm)", size=(4.6, 3.6), title="Displacement, TRUE scale (x1)")
        figs["disp_ex"] = RD.render(Vn + F["u_model"] * ex, Ft, os.path.join(figdir, "disp_ex.png"), field=RD.node_to_face(Ft, um),
                                    cmap="viridis", cbar_label="displacement (mm)", size=(4.6, 3.6), title=f"Displacement, EXAGGERATED x{ex:.0f}")
        figs["strain"] = RD.render(Vn, Ft, os.path.join(figdir, "strain.png"), field=RD.node_to_face(Ft, F["strain_eq"] * 100), cmap="plasma",
                                   cbar_label="equivalent strain (%)", size=(4.6, 3.6), title="Equivalent strain")
        la = np.clip(F["szz"] / mat["tensile_strength_z_MPa"], 0, None)
        figs["layer"] = RD.render(Vn, Ft, os.path.join(figdir, "layer.png"), field=RD.node_to_face(Ft, la), vmin=0, vmax=max(0.5, float(la.max())),
                                  cmap="YlOrRd", cbar_label="interlayer tension / layer strength", size=(4.6, 3.6),
                                  title="Layer adhesion utilisation (sigma_zz)")
        figs["s1"] = RD.render(Vn, Ft, os.path.join(figdir, "s1.png"), field=RD.node_to_face(Ft, F["s1"]), cmap="coolwarm",
                               vmin=-abs(F["s1"]).max(), vmax=abs(F["s1"]).max(), cbar_label="max principal stress (MPa)", size=(4.6, 3.6),
                               title="Maximum principal stress (tension +)")
        if "mode1" in F:
            m1 = F["mode1"] @ np.linalg.inv(md.orientation)[:3, :3].T
            mm = np.linalg.norm(m1, axis=1)
            sc = 0.1 * size / (mm.max() + 1e-12)
            f1 = (F["details"].get("modal") or {}).get("frequencies_hz", [None])[0]
            figs["mode1"] = RD.render(Vn + m1 * sc, Ft, os.path.join(figdir, "mode1.png"), field=RD.node_to_face(Ft, mm / mm.max()),
                                      cmap="cividis", cbar_label="relative modal amplitude", size=(4.6, 3.6),
                                      title=f"Mode 1 shape, {f1:.1f} Hz (scaled)" if f1 else "Mode 1 shape")
    # zoom-ins
    for d in reg:
        if not d.get("location"):
            continue
        loc = np.asarray(d["location"], float)
        rad = max(6.0, 0.12 * float(np.ptp(V, axis=0).max()))
        f = d.get("field", "geometry")
        p = os.path.join(figdir, f"zoom_{d['id']}.png")
        try:
            if f in ("stress", "szz") and F is not None:
                fld = F["vm"] if f == "stress" else F["szz"]
                RD.render(F["nodes_model"], F["tris"], p, field=RD.node_to_face(F["tris"], fld), cmap="turbo" if f == "stress" else "YlOrRd",
                          zoom=(loc, rad), size=(2.6, 2.6), dpi=150, callouts=[(d["id"], loc)])
            elif f == "thickness" and "thick" in flds:
                th = flds["thick"]
                RD.render(th["V"], th["F"], p, field=th["face"], vmin=0, vmax=thick_vmax(th), cmap="turbo_r", zoom=(loc, rad),
                          size=(2.6, 2.6), dpi=150, callouts=[(d["id"], loc)], view="iso")
            elif f == "overhang":
                RD.render(V, Fc, p, field=flds["overhang"]["face"], vmin=0, vmax=90, cmap="inferno", highlight=flds["overhang"]["face"] > flds["overhang"]["thr"],
                          zoom=(loc, rad), size=(2.6, 2.6), dpi=150, view="bottom_iso", callouts=[(d["id"], loc)])
            else:
                RD.render(V, Fc, p, zoom=(loc, rad), size=(2.6, 2.6), dpi=150, callouts=[(d["id"], loc)])
            d["zoom"] = p
        except Exception as e:
            d["zoom_error"] = str(e)
    # slicer evidence
    sl = _res(results, "slicer")
    gpath = ((sl or {}).get("artifacts") or {}).get("gcode")
    if gpath and os.path.exists(gpath):
        Ls = LY.parse_layers(gpath)
        if Ls:
            fig, axs = plt.subplots(1, 3, figsize=(10.5, 3.3), dpi=150, gridspec_kw={"width_ratios": [1, 1, 1.3]})
            for ax, (L, name) in zip(axs[:2], [(Ls[0], "First layer"), (Ls[len(Ls) // 2], f"Layer {len(Ls) // 2 + 1} (z {Ls[len(Ls) // 2]['z']:.2f})")]):
                segs = L["segs"]
                cols = ["#1f4e79" if "perimeter" in t.lower() else ("#c2185b" if "support" in t.lower() else "#9aa5b1") for t in L["types"]]
                if len(segs):
                    ax.add_collection(LineCollection(segs.reshape(-1, 2, 2), colors=cols, linewidths=0.5))
                    ax.set_xlim(segs[:, [0, 2]].min() - 2, segs[:, [0, 2]].max() + 2)
                    ax.set_ylim(segs[:, [1, 3]].min() - 2, segs[:, [1, 3]].max() + 2)
                ax.set_aspect("equal")
                ax.set_title(name, fontsize=8, loc="left", fontweight="bold")
                ax.tick_params(labelsize=6)
            lay = (_res(results, "layers") or {}).get("details", {}).get("layers", [])
            if lay:
                axs[2].fill_between([l["z"] for l in lay], [l["extrusion_mm"] for l in lay], color="#1f4e79", alpha=0.85, step="mid")
                axs[2].set_xlabel("layer z (mm)", fontsize=7)
                axs[2].set_ylabel("extrusion path per layer (mm)", fontsize=7)
                axs[2].tick_params(labelsize=6)
                axs[2].set_title("Material per layer (from G-code)", fontsize=8, loc="left", fontweight="bold")
            fig.tight_layout()
            p = os.path.join(figdir, "toolpaths.png")
            fig.savefig(p)
            plt.close(fig)
            figs["toolpaths"] = p
    # bed footprint diagram
    bvres = _res(results, "build_volume")
    if bvres:
        pr = out["cfg"]["printer"]["build_volume"]
        om = md.oriented_mesh()
        fig, axs = plt.subplots(1, 2, figsize=(5.6, 2.8), dpi=150, gridspec_kw={"width_ratios": [1, 0.55]})
        ax = axs[0]
        ax.add_patch(plt.Rectangle((0, 0), pr["x"], pr["y"], fc="#eef1f4", ec="#111", lw=1))
        v = om.vertices[:, :2] - om.vertices[:, :2].mean(axis=0) + np.array([pr["x"] / 2, pr["y"] / 2])
        try:
            from scipy.spatial import ConvexHull
            h = ConvexHull(v)
            ax.fill(v[h.vertices, 0], v[h.vertices, 1], fc="#1f4e79", alpha=0.8)
        except Exception:
            ax.scatter(v[:, 0], v[:, 1], s=1)
        ax.set_xlim(-5, pr["x"] + 5)
        ax.set_ylim(-5, pr["y"] + 5)
        ax.set_aspect("equal")
        ax.set_title(f"Bed footprint ({pr['x']} x {pr['y']} mm)", fontsize=8, loc="left", fontweight="bold")
        ax.tick_params(labelsize=6)
        ax = axs[1]
        hgt = float(np.ptp(om.bounds[:, 2]))
        ax.bar([0], [pr["z"]], color="#eef1f4", edgecolor="#111", width=0.6)
        ax.bar([0], [hgt], color="#1f4e79", width=0.6)
        ax.set_xticks([])
        ax.set_title(f"Height {hgt:.1f} / {pr['z']} mm", fontsize=8, loc="left", fontweight="bold")
        ax.tick_params(labelsize=6)
        fig.tight_layout()
        p = os.path.join(figdir, "bed.png")
        fig.savefig(p)
        plt.close(fig)
        figs["bed"] = p
    return figs


# ------------------------------------------------------------------ PDF results sheet
CSS = """
@page { size: A4 landscape; margin: 11mm 11mm 14mm 11mm;
  @bottom-left { content: "cadqa virtual engineering inspection"; font-size: 7pt; color: #6b7280; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font-size: 7pt; color: #6b7280; } }
* { box-sizing: border-box; }
body { font-family: Inter, "Helvetica Neue", Arial, sans-serif; font-size: 8.4pt; color: #111; margin: 0; }
.page { page-break-after: always; }
.page:last-child { page-break-after: auto; }
.hdr { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2.2pt solid #111; padding-bottom: 3pt; margin-bottom: 7pt; }
.hdr .t { font-size: 15pt; font-weight: 800; letter-spacing: .3pt; }
.hdr .s { font-size: 8pt; color: #374151; text-align: right; }
h2 { font-size: 10.5pt; margin: 6pt 0 4pt; text-transform: uppercase; letter-spacing: .6pt; }
.grid { display: grid; gap: 6pt; }
.g2 { grid-template-columns: 1fr 1fr; } .g3 { grid-template-columns: 1fr 1fr 1fr; } .g4 { grid-template-columns: repeat(4, 1fr); }
.card { border: .7pt solid #c9ced6; padding: 5pt; border-radius: 2pt; }
.card img { max-height: 70mm; margin: auto; }
img { max-width: 100%; display: block; }
table { border-collapse: collapse; width: 100%; font-size: 7.4pt; }
th { background: #111; color: #fff; text-align: left; padding: 2.5pt 4pt; font-weight: 600; }
td { border-bottom: .5pt solid #d6dae0; padding: 2.2pt 4pt; vertical-align: top; }
.b { display: inline-block; color: #fff; padding: 1pt 5pt; border-radius: 2pt; font-weight: 700; font-size: 7pt; }
.stamp { font-size: 19pt; font-weight: 900; padding: 5pt 10pt; border: 3pt solid; display: inline-block; letter-spacing: 1pt; }
.kpi { text-align: center; } .kpi .n { font-size: 20pt; font-weight: 800; } .kpi .l { font-size: 7pt; color: #4b5563; text-transform: uppercase; }
.small { font-size: 7pt; color: #4b5563; }
.defect { display: grid; grid-template-columns: 34mm 1fr; gap: 6pt; border: .7pt solid #c9ced6; border-left: 4pt solid; padding: 4pt; margin-bottom: 5pt; page-break-inside: avoid; }
.defect .id { font-weight: 800; font-size: 9.5pt; }
.kv { display: grid; grid-template-columns: 26mm 1fr; gap: 1pt 6pt; font-size: 7.4pt; }
.kv div:nth-child(odd) { color: #4b5563; }
.tb { display: grid; grid-template-columns: repeat(6, 1fr); border: 1pt solid #111; margin-top: 6pt; font-size: 7pt; }
.tb div { border-right: .5pt solid #111; padding: 2pt 4pt; } .tb div:last-child { border-right: 0; }
.tb b { display: block; font-size: 6pt; color: #4b5563; font-weight: 600; text-transform: uppercase; }
"""


def _b(s):
    return f'<span class="b" style="background:{ST_COL.get(s, SEV_COL.get(s, "#444"))}">{html.escape(str(s))}</span>'


def _img(p, style=""):
    if not p or not os.path.exists(p):
        return ""
    return f'<img src="file://{os.path.abspath(p)}" style="{style}">'


def _hdr(title, meta, fa):
    return (f'<div class="hdr"><div><div class="t">{html.escape(title)}</div><div class="small">{html.escape(meta["name"])} · '
            f'Version {html.escape(str(meta["version"]))} · {html.escape(meta["date_time"][:16].replace("T", " "))}</div></div>'
            f'<div class="s">ENGINEERING INSPECTION REPORT<br>Overall: {_b(fa["overall"])}</div></div>')


def _title_block(meta, cfg):
    pr, mt = cfg["printer"], cfg["material"]
    return (f'<div class="tb"><div><b>Part</b>{html.escape(meta["name"])}</div><div><b>Source</b>{html.escape(os.path.basename(meta["source_model"]))}</div>'
            f'<div><b>Method</b>{html.escape(meta["cad_generation_method"])}</div><div><b>Printer</b>{html.escape(pr["name"])}</div>'
            f'<div><b>Material</b>{html.escape(mt["name"])}</div><div><b>Orientation</b>{html.escape(meta["print_orientation"])}</div></div>')


def sheet_html(out, reg, figs, F, flds):
    meta, fa, results, cfg = out["meta"], out["assessment"], out["results"], out["cfg"]
    pr, mt, spec = cfg["printer"], cfg["material"], cfg["spec"]
    counts = {k: sum(1 for d in reg if d["severity"] == k and d["status"] != "CORRECTED") for k in SEV_COL}
    n_checks = sum(len(t["checks"]) for t in results)
    n_pass = sum(1 for t in results for c in t["checks"] if c["status"] == "PASS")
    not_assessed = [t["test"] for t in results if t["status"] == "NOT RUN"] + [n for n, _ in DF.NOT_ASSESSED]
    P_ = []
    # ---- page 1 executive
    cats = "".join(f'<div class="card kpi"><div class="l">{html.escape(c)}</div><div style="margin-top:4pt">{_b(s)}</div></div>'
                   for c, s in fa["categories"].items())
    top = "".join(f'<tr><td><b>{d["id"]}</b></td><td>{_b(d["severity"])}</td><td>{html.escape(d["title"])}</td><td>{html.escape(_fmt(d["measured"]))}</td>'
                  f'<td>{html.escape(_fmt(d["limit"]))}</td></tr>' for d in [x for x in reg if x["status"] != "CORRECTED"][:5])
    stamp_col = ST_COL.get(fa["overall"], "#111")
    struct = _res(results, "structural")
    purpose = spec.get("purpose") or "Not stated in the specification."
    P_.append(f"""<div class="page">{_hdr("Executive assessment", meta, fa)}
<div class="grid" style="grid-template-columns: 1.25fr 1fr">
 <div>{_img(figs.get("cover"), "max-height:92mm;margin:auto")}</div>
 <div>
  <div class="stamp" style="color:{stamp_col};border-color:{stamp_col}">{html.escape(fa["overall"])}</div>
  <p style="margin:5pt 0">{html.escape(fa["print_ready_claim"])}</p>
  <div class="grid g4" style="margin:6pt 0">
   <div class="card kpi"><div class="n" style="color:{SEV_COL['Critical']}">{counts['Critical']}</div><div class="l">Critical</div></div>
   <div class="card kpi"><div class="n" style="color:{SEV_COL['Major']}">{counts['Major'] + counts['Minor']}</div><div class="l">Major / minor</div></div>
   <div class="card kpi"><div class="n" style="color:#1b7f3b">{n_pass}/{n_checks}</div><div class="l">Checks passed</div></div>
   <div class="card kpi"><div class="n" style="color:#6b7280">{len(not_assessed)}</div><div class="l">Not assessed</div></div>
  </div>
  <div class="kv"><div>Purpose</div><div>{html.escape(purpose)}</div><div>Drawing</div><div>{html.escape(spec.get('source_drawing', 'not supplied'))}</div>
   <div>Printer</div><div>{html.escape(pr['name'])}, {pr['nozzle_diameter']} mm nozzle, {pr.get('layer_height')} mm layers, {pr.get('line_width')} mm lines</div>
   <div>Material</div><div>{html.escape(mt['name'])}</div><div>Tests run</div><div>{sum(1 for t in results if t['status'] != 'NOT RUN')} of {len(results)} modules, {n_checks} individual checks</div>
   <div>Structural</div><div>{html.escape(struct['summary'] if struct else 'not supplied')}</div></div>
  <ul class="small" style="padding-left:12pt;margin:5pt 0">{''.join(f'<li>{html.escape(x)}</li>' for x in fa['reasons'])}</ul>
 </div></div>
<div class="grid g4" style="grid-template-columns: repeat(5,1fr); margin-top:5pt">{cats}</div>
<h2>Most serious findings</h2><table><tr><th>ID</th><th>Severity</th><th>Finding</th><th>Measured</th><th>Limit</th></tr>{top or '<tr><td colspan=5>No defects detected.</td></tr>'}</table>
{_title_block(meta, cfg)}</div>""")
    # ---- page 2 dimensional
    rows = []
    for name in ("dimensional", "holes"):
        t = _res(results, name)
        for c in (t or {}).get("checks", []):
            rows.append(f'<tr><td>{html.escape(c["name"])}</td><td>{html.escape(_fmt(c["requested"]))}</td><td>{html.escape(_fmt(c["actual"]))}</td>'
                        f'<td>{html.escape(_fmt(c["deviation"]))}</td><td>{html.escape(_fmt(c["tolerance"]))}</td><td>{_b(c["status"])}</td>'
                        f'<td class="small">{html.escape((c.get("explanation") or "")[:60])}</td></tr>')
    P_.append(f"""<div class="page">{_hdr("Dimensional inspection", meta, fa)}
<div class="grid" style="grid-template-columns: 1.9fr 1fr"><div><table style="font-size:6.6pt"><tr><th>Feature</th><th>Requested</th><th>Actual</th><th>Deviation</th><th>Tolerance</th><th>Verdict</th><th>Method / note</th></tr>
{''.join(rows) or '<tr><td colspan=7>No dimensional specification supplied: dimensions are never invented.</td></tr>'}</table>
<p class="small">All values in mm (angles in degrees). Measured from the CAD kernel (exact cylinders, planes) unless marked mesh. Units converted from the drawing where specified.</p></div>
<div>{_img(figs.get("dims"))}</div></div></div>""")
    # ---- page 3 printability maps
    P_.append(f"""<div class="page">{_hdr("Inspection maps: printability", meta, fa)}
<div class="grid g3">{''.join(f'<div class="card">{_img(figs.get(k))}</div>' for k in ("thick_iso", "thick_iso_back", "overhang", "warp", "print") if figs.get(k))}
<div class="card small"><b>Reading the maps</b><br>Colours are painted on the unmodified geometry. Wall thickness: inward ray cast from {(_res(results, 'wall_thickness') or {}).get('details', {}).get('samples', '-')} surface samples;
minimum = line width x required perimeters. Overhang: downward surface angle in the print orientation; magenta needs support at the configured threshold.
Warping map is a labelled geometric HEURISTIC (corners far from the footprint centre, low on the bed, scaled by footprint span and material shrinkage), not a thermal simulation.</div></div>
</div>""")
    # ---- page 4 structural
    if F is not None:
        d = F["details"]
        mat = d["material_used"]
        modal = d.get("modal") or {}
        buck = d.get("buckling") or {}
        P_.append(f"""<div class="page">{_hdr("Structural analysis", meta, fa)}
<div class="grid g3">{''.join(f'<div class="card">{_img(figs.get(k))}</div>' for k in ("stress", "sf", "layer", "disp_true", "disp_ex", "strain") if figs.get(k))}</div></div>
<div class="page">{_hdr("Structural analysis: results, vibration and assumptions", meta, fa)}
<div class="grid g3" style="margin-top:5pt"><div class="card"><div class="kv">
<div>Solver</div><div>{html.escape(d['solver'])}, {d['nodes']} nodes, {d['elements']} elements, h = {_fmt(d['mesh_size_mm'])} mm</div>
<div>Max von Mises</div><div>{_fmt(d['max_von_mises_MPa'])} MPa</div><div>Max principal</div><div>{_fmt(d.get('max_principal_MPa'))} MPa (min {_fmt(d.get('min_principal_MPa'))})</div>
<div>Interlayer tension</div><div>{_fmt(d['max_sigma_zz_tension_MPa'])} MPa vs {mat['tensile_strength_z_MPa']} MPa</div>
<div>Max displacement</div><div>{_fmt(d['max_displacement_mm'], 4)} mm</div><div>Safety factor</div><div>{_fmt(d.get('safety_factor'))} (required {d.get('required_safety_factor')})</div>
<div>Modal</div><div>{html.escape(', '.join(f'{x:.1f}' for x in modal.get('frequencies_hz', [])) + ' Hz') if modal.get('frequencies_hz') else 'not requested'}</div>
<div>Buckling factor</div><div>{_fmt((buck.get('factors') or [None])[0]) if buck.get('factors') else 'not requested'}</div></div></div>
<div class="card"><div class="kv"><div>Material</div><div>E_xy {mat['E_xy_MPa']} / E_z {mat['E_z_MPa']} MPa, nu {mat['poisson']}, strength XY {mat['tensile_strength_xy_MPa']} / Z {mat['tensile_strength_z_MPa']} MPa</div>
<div>Source</div><div class="small">{html.escape(mat.get('source', ''))}</div>
<div>Loads</div><div>{html.escape(json.dumps(d['loads']))}</div><div>Constraints</div><div>{html.escape(json.dumps([{k: v for k, v in c.items() if k != 'face'} for c in d['constraints']]))}</div>
<div>Contact</div><div>{html.escape(str(d.get('contact')))}</div></div></div>
<div class="card small"><b>Assumptions and limitations</b><ul style="padding-left:11pt;margin:2pt 0">{''.join(f'<li>{html.escape(a)}</li>' for a in d['assumptions'])}</ul>{html.escape(d['limitations'])}</div></div>
<div class="grid g3" style="margin-top:5pt">{''.join(f'<div class="card">{_img(figs.get(k))}</div>' for k in ('s1', 'mode1') if figs.get(k))}</div>
</div>""")
    else:
        st = _res(results, "structural")
        P_.append(f"""<div class="page">{_hdr("Structural analysis", meta, fa)}<div class="card"><h2>NOT RUN</h2><p>{html.escape(st['summary'] if st else 'No structural requirements.')}</p>
<p>No strength, stiffness, fatigue or service-life claim is made for this part. Supply material properties, loads and constraints to run Gmsh + CalculiX
(static, modal, buckling) with print-direction (orthotropic) properties.</p></div></div>""")
    # ---- defect register pages (6 per page)
    cards = []
    for d in reg:
        cards.append(f"""<div class="defect" style="border-left-color:{SEV_COL.get(d['severity'], '#444')}"><div>{_img(d.get('zoom'), 'width:34mm') or '<div class="small">no location</div>'}</div>
<div><div class="id">{d['id']} | {html.escape(d['title'])} {_b(d['severity'])} {_b(d['status'])}</div>
<div class="kv" style="margin-top:2pt"><div>Location (mm)</div><div>{html.escape(_fmt(d.get('location')))}</div><div>Measured</div><div>{html.escape(_fmt(d['measured']))}</div>
<div>Limit</div><div>{html.escape(_fmt(d['limit']))}</div><div>Deviation</div><div>{html.escape(_fmt(d['deviation']))}</div>
<div>Finding</div><div>{html.escape(d['explanation'])}</div><div>Correction</div><div>{html.escape(d['correction'])}</div>
<div>Retest</div><div>{html.escape(d.get('retest', 'Outstanding'))}</div></div></div></div>""")
    for i in range(0, max(len(cards), 1), 6):
        chunk = cards[i:i + 6] or ['<p>No defects recorded.</p>']
        P_.append(f'<div class="page">{_hdr("Defect register", meta, fa)}<div class="grid g2">{"".join(chunk)}</div></div>')
    # ---- manufacturing
    sl = _res(results, "slicer") or {"details": {}, "checks": []}
    lay = _res(results, "layers") or {"details": {}, "checks": []}
    ori = _res(results, "orientation") or {"details": {}}
    od = ori["details"].get("rows", [])
    orows = "".join(
        f'<tr><td>{"&#9733; " if r.get("orientation") == ori["details"].get("best") else ""}{html.escape(r["orientation"])}</td><td>{"yes" if r.get("fits") else "NO"}</td>'
        f'<td>{html.escape(str(r.get("print_time") or "-"))}</td><td>{_fmt(r.get("filament_g"))}</td><td>{_fmt(r.get("support_ratio"))}</td>'
        f'<td>{_fmt(r.get("overhang_area_mm2"))}</td><td>{_fmt(r.get("bed_contact_mm2"))}</td><td>{_fmt(r.get("load_across_layers_pct"))}</td>'
        f'<td>{_fmt(r.get("warp_risk_index"))}</td><td>{_fmt(r.get("material_cost"))}</td><td>{_fmt(r.get("score"))}</td></tr>' for r in od)
    sd = sl["details"]
    cost = None
    if sd.get("filament_g") and mt.get("price_per_kg"):
        cost = sd["filament_g"] / 1000 * mt["price_per_kg"]
    lchecks = "".join(f'<tr><td>{html.escape(c["name"])}</td><td>{_b(c["status"])}</td><td>{html.escape(_fmt(c["actual"]))}</td><td class="small">{html.escape(c["explanation"][:120])}</td></tr>'
                      for c in sl.get("checks", []) + lay.get("checks", []))
    P_.append(f"""<div class="page">{_hdr("Manufacturing analysis", meta, fa)}
<div class="grid" style="grid-template-columns: 1fr 1.6fr"><div class="card"><div class="kv">
<div>Printer</div><div>{html.escape(pr['name'])}</div><div>Build volume</div><div>{pr['build_volume']['x']} x {pr['build_volume']['y']} x {pr['build_volume']['z']} mm</div>
<div>Nozzle / line</div><div>{pr['nozzle_diameter']} / {pr.get('line_width')} mm</div><div>Layer height</div><div>{pr.get('layer_height')} mm ({pr.get('first_layer_height')} first)</div>
<div>Material</div><div>{html.escape(mt['name'])}, {mt.get('nozzle_temp')} / {mt.get('bed_temp')} C</div><div>Orientation</div><div>{html.escape(meta['print_orientation'])}</div>
<div>Slicer</div><div>{html.escape(os.path.basename(str(sd.get('slicer', '-'))))} (real CLI run)</div><div>Print time</div><div>{html.escape(str(sd.get('estimated_time', '-')))}</div>
<div>Filament</div><div>{_fmt(sd.get('filament_g'))} g ({_fmt(sd.get('filament_mm'))} mm)</div><div>Support material</div><div>{_fmt(sd.get('support_extra_cm3'))} cm3 extra if enabled</div>
<div>Layers</div><div>{_fmt(sd.get('layers'))}</div><div>Material cost</div><div>{(f'{mt.get("price_currency", "")} {cost:.2f} at {mt["price_per_kg"]}/kg (assumed price)') if cost else 'not estimated'}</div></div></div>
<div>{_img(figs.get('toolpaths'), 'max-height:52mm')}</div></div>
<div class="grid" style="grid-template-columns: 1.6fr 1fr; margin-top:5pt"><div><h2>Orientation study (real slices per orientation)</h2>
<table style="font-size:6.6pt"><tr><th>Orientation</th><th>Fits</th><th>Time</th><th>Filament g</th><th>Support ratio</th><th>Overhang mm2</th><th>Bed mm2</th><th>Load across layers %</th><th>Warp idx</th><th>Cost</th><th>Score</th></tr>{orows or '<tr><td colspan=11>Not run.</td></tr>'}</table>
<p class="small">Score (lower is better): 35% time, 25% support ratio, 25% share of the load acting across layers, 15% warp heuristic.</p></div><div>{_img(figs.get('bed'), 'max-height:48mm')}</div></div>
<h2>G-code and layer-by-layer validation</h2><table style="font-size:6.6pt"><tr><th>Check</th><th>Status</th><th>Value</th><th>Note</th></tr>{lchecks}</table>
</div>""")
    # ---- actions + not assessed + sign-off
    act = "".join(f'<tr><td><b>{d["id"]}</b></td><td>{_b(d["severity"])}</td><td>{html.escape(d["title"])}</td><td>{html.escape(d["correction"])}</td>'
                  f'<td>{_b("CORRECTED") if d["status"] == "CORRECTED" else html.escape(d.get("retest", "Outstanding"))}</td></tr>' for d in reg)
    rl = "".join(f'<tr><td>{x.get("iteration")}</td><td>{html.escape(x.get("problem", ""))}</td><td>{html.escape(x.get("root_cause", ""))}</td>'
                 f'<td>{html.escape(x.get("modification", ""))}</td><td>{html.escape(_fmt(x.get("previous_result")))}</td><td>{html.escape(_fmt(x.get("new_result")))}</td></tr>'
                 for x in out.get("repairs") or [])
    na = "".join(f'<tr><td>{html.escape(n)}</td><td>{html.escape(w)}</td></tr>' for n, w in DF.NOT_ASSESSED)
    na += "".join(f'<tr><td>{html.escape(t["test"])}</td><td>{html.escape(t["summary"])}</td></tr>' for t in results if t["status"] == "NOT RUN")
    hum = fa.get("human_intervention") or []
    P_.append(f"""<div class="page">{_hdr("Action register and retesting", meta, fa)}
<table><tr><th>Issue</th><th>Severity</th><th>Finding</th><th>Recommended action</th><th>Status</th></tr>{act or '<tr><td colspan=5>No actions.</td></tr>'}</table>
<h2>Automated repair log</h2><table><tr><th>Iter</th><th>Problem</th><th>Root cause</th><th>Modification</th><th>Before</th><th>After</th></tr>{rl or '<tr><td colspan=6>No automated repairs attempted.</td></tr>'}</table>
{('<h2>Human intervention required</h2><ul>' + ''.join(f'<li>{html.escape(h)}</li>' for h in hum) + '</ul>') if hum else ''}
<div class="grid g2"><div><h2>Not assessed (inputs missing, nothing invented)</h2><table><tr><th>Analysis</th><th>Needed to run it</th></tr>{na}</table></div>
<div><h2>Sign-off</h2><div class="card"><p class="small">This report is generated from executed tests, documented assumptions and stated limitations. A PASS is not a certification
of safety or a guarantee of a successful physical print. Where failure matters, print test coupons and have an engineer review the load case.</p>
<div class="kv" style="margin-top:8pt"><div>Inspected by</div><div>cadqa engine (automated)</div><div>Reviewed by</div><div>______________________</div><div>Date</div><div>______________________</div></div></div></div></div>
{_title_block(meta, cfg)}</div>""")
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(P_)}</body></html>'


# ------------------------------------------------------------------ interactive viewer data
def _soup(V, F, face_vals=None, vert_vals=None, nd=4):
    tri = np.asarray(V)[np.asarray(F)].reshape(-1, 3)
    out = {"pos": np.round(tri, 3).ravel().tolist()}
    if face_vals is not None:
        out["val"] = np.round(np.repeat(np.asarray(face_vals, float), 3), nd).tolist()
    if vert_vals is not None:
        out["val"] = np.round(np.asarray(vert_vals, float)[np.asarray(F)].ravel(), nd).tolist()
    return out


def viewer_data(out, flds, reg, F):
    md, results, cfg = out["model"], out["results"], out["cfg"]
    V, Fc = flds["part"]["V"], flds["part"]["F"]
    geo = {"part": _soup(V, Fc)}
    modes = [{"key": "original", "label": "Original model", "geom": "part", "plain": True, "desc": "Clean CAD geometry as exported. Every map below only recolours this geometry."}]

    def add(key, label, geom, unit, vmin, vmax, cmap, desc, thr=None, thr_label=None, deform=False):
        modes.append({"key": key, "label": label, "geom": geom, "unit": unit, "vmin": float(vmin), "vmax": float(vmax), "cmap": cmap,
                      "desc": desc, "thr": thr, "thrLabel": thr_label, "deform": deform})

    def na(key, label, reason):
        modes.append({"key": key, "label": label, "available": False, "reason": reason})

    if "thick" in flds:
        th = flds["thick"]
        geo["thick"] = _soup(th["V"], th["F"], face_vals=th["face"])
        geo["thick"]["thick"] = geo["thick"].pop("val")
        add("thick", "Wall thickness", "thick", "mm", 0, thick_vmax(th), "turbo_r",
            "Local wall thickness by inward ray cast. Below the threshold the slicer cannot lay the required perimeters.", th["tmin"], "minimum")
    else:
        na("thick", "Wall thickness", "Wall-thickness test not run.")
    if F is not None:
        Vn, Ft = F["nodes_model"], F["tris"]
        mat = F["details"]["material_used"]
        um = np.linalg.norm(F["u_model"], axis=1)
        g = _soup(Vn, Ft)
        g["dvec"] = np.round(F["u_model"][Ft].reshape(-1, 3), 6).ravel().tolist()
        geo["fea"] = g
        for key, label, vals, unit, cmap, desc, thr, thl, vmin, vmax in [
            ("vm", "Stress (von Mises)", F["vm"], "MPa", "turbo", "Equivalent stress under the specified load case.", mat["tensile_strength_xy_MPa"], "XY strength", 0, None),
            ("s1", "Principal stress (max)", F["s1"], "MPa", "coolwarm", "Largest principal stress; positive = tension.", None, None, -abs(F["s1"]).max(), abs(F["s1"]).max()),
            ("disp", "Displacement", um, "mm", "viridis", "Resultant displacement. Use the deformation slider: x1 is true scale.", None, None, 0, None),
            ("sf", "Safety factor", np.minimum(F["sf"], 10), "", "RdYlGn", "min(XY strength / von Mises, layer strength / interlayer tension). Capped at 10.",
             F["details"].get("required_safety_factor"), "required", 0, 10),
            ("strain", "Strain (equivalent)", F["strain_eq"] * 100, "%", "plasma", "Equivalent strain from orthotropic compliance.", None, None, 0, None),
            ("layer", "Layer adhesion", np.clip(F["szz"] / mat["tensile_strength_z_MPa"], 0, None), "ratio", "YlOrRd",
             "Interlayer tension divided by layer-adhesion strength (Z = build direction). 1.0 = delamination predicted.", 1.0, "failure", 0, None)]:
            g[key] = np.round(np.asarray(vals, float)[Ft].ravel(), 5).tolist()
            vmax = float(np.nanmax(vals)) if vmax is None else vmax
            add(key, label, "fea", unit, vmin, vmax if vmax > vmin else vmin + 1e-6, cmap, desc, thr, thl, deform=True)
        if "mode1" in F:
            m1 = F["mode1"] @ np.linalg.inv(md.orientation)[:3, :3].T
            g["mode1"] = np.round(np.linalg.norm(m1, axis=1)[Ft].ravel() / (np.linalg.norm(m1, axis=1).max() + 1e-12), 4).tolist()
            g["mode1disp"] = np.round((m1 / (np.linalg.norm(m1, axis=1).max() + 1e-12))[Ft].reshape(-1, 3), 5).ravel().tolist()
            f1 = (F["details"].get("modal") or {}).get("frequencies_hz", [0])[0]
            add("mode1", f"Mode 1 ({f1:.1f} Hz)", "fea", "rel.", 0, 1, "cividis", "First natural vibration mode shape (relative amplitude).", deform=True)
    else:
        for k, l in [("vm", "Stress (von Mises)"), ("s1", "Principal stress"), ("disp", "Displacement"), ("sf", "Safety factor"),
                     ("strain", "Strain"), ("layer", "Layer adhesion")]:
            na(k, l, "Structural analysis NOT RUN: supply material, loads and constraints.")
    oh = flds["overhang"]
    geo["part"]["overhang"] = np.round(np.repeat(oh["face"], 3), 2).tolist()
    add("overhang", "Overhang analysis", "part", "deg", 0, 90, "inferno", "Downward surface angle from vertical in the print orientation.", oh["thr"], "support needed")
    geo["part"]["print"] = np.round(np.repeat(flds["print"]["face"], 3), 3).tolist()
    add("print", "Printability", "part", "0-1", 0, 1, "RdYlGn_r", "Composite of thin walls, overhang and warp heuristic.", 0.7, "problem")
    w = flds["warp"]
    geo["warp"] = _soup(w["V"], w["F"], vert_vals=w["vert"])
    geo["warp"]["warp"] = geo["warp"].pop("val")
    add("warp", "Thermal risk (heuristic)", "warp", "index", 0, 1, "magma", "HEURISTIC warping/lift risk, not a thermal simulation.", 0.5, "watch")
    dm = [d for d in reg if d["id"][:2] in ("DM", "HL")]
    modes.append({"key": "dims", "label": "Dimensional deviation", "geom": "part", "plain": True, "markers": "dims",
                  "desc": "Measured features vs specification; out-of-tolerance features are flagged as markers. Full-surface deviation needs a reference model."})
    cl = _res(results, "clearance")
    if cl and cl["status"] != "NOT RUN":
        modes.append({"key": "clear", "label": "Clearance analysis", "geom": "part", "plain": True, "markers": "clear", "desc": cl["summary"]})
    else:
        na("clear", "Clearance analysis", "Single part: no assembly or fit specification supplied.")
    na("wear", "Wear analysis", "Not assessed: needs contact pressure, sliding distance, friction and wear coefficients.")
    dims = []
    for name in ("dimensional", "holes"):
        t = _res(results, name)
        for c in (t or {}).get("checks", []):
            dims.append({k: c.get(k) for k in ("name", "requested", "actual", "deviation", "tolerance", "status")})
    if out.get("repairs") and out.get("initial"):
        im = merged(out["initial"]["model"].mesh)
        geo["original"] = _soup(im.vertices, im.faces)
    cmaps = {}
    for m in modes:
        c = m.get("cmap")
        if c and c not in cmaps:
            cm_ = plt.get_cmap(c)
            cmaps[c] = [[round(float(x), 4) for x in cm_(i / 63)[:3]] for i in range(64)]
    cmaps.setdefault("turbo", [[round(float(x), 4) for x in plt.get_cmap("turbo")(i / 63)[:3]] for i in range(64)])
    return {"cmaps": cmaps, "geo": geo, "modes": modes, "defects": rnd([{k: v for k, v in d.items() if k not in ("zoom", "zoom_error")} for d in reg]),
            "dims": rnd(dims), "assessment": out["assessment"], "meta": rnd(out["meta"]),
            "results": [{"test": t["test"], "status": t["status"], "summary": t["summary"], "category": t["category"]} for t in results],
            "printer": cfg["printer"]["name"], "material": cfg["material"]["name"], "notAssessed": DF.NOT_ASSESSED,
            "repairs": rnd(out.get("repairs") or []), "orientation": rnd((_res(results, "orientation") or {}).get("details", {}).get("rows", [])),
            "slicer": rnd({k: v for k, v in (_res(results, "slicer") or {}).get("details", {}).items() if k in ("estimated_time", "filament_g", "filament_mm", "layers", "support_extra_cm3")}),
            "structural": rnd({k: v for k, v in (F["details"] if F is not None else {}).items() if k in ("max_von_mises_MPa", "max_displacement_mm", "safety_factor", "required_safety_factor", "modal", "buckling", "assumptions", "limitations", "loads", "max_sigma_zz_tension_MPa")})}


def _three_sources():
    here = os.path.join(os.path.dirname(__file__), "assets")
    with open(os.path.join(here, "three.module.min.js")) as f:
        three = f.read()
    with open(os.path.join(here, "OrbitControls.js")) as f:
        orbit = f.read()
    return three, orbit


def _globalise(three, orbit):
    """Turn the ES modules into plain inline scripts (CSP-safe, offline): exports -> window.THREE / window.OrbitControls."""
    import re
    m = re.search(r"export\s*\{([^}]*)\}\s*;?\s*$", three)
    pairs = []
    for item in m.group(1).split(","):
        item = item.strip()
        if not item:
            continue
        a, _, b = item.partition(" as ")
        pairs.append(f"{(b or a).strip()}:{a.strip()}")
    three_js = "(function(){" + three[:m.start()] + ";window.THREE={" + ",".join(pairs) + "};})();"
    im = re.search(r"import\s*\{([^}]*)\}\s*from\s*['\"]three['\"];?", orbit)
    names = [x.strip() for x in im.group(1).split(",") if x.strip()]
    body = orbit[:im.start()] + orbit[im.end():]
    body = re.sub(r"export\s*\{\s*OrbitControls\s*\};?", "", body)
    orbit_js = "(function(){const {" + ",".join(names) + "}=window.THREE;" + body + ";window.OrbitControls=OrbitControls;})();"
    return three_js, orbit_js


def viewer_html(data):
    from .viewer_template import TEMPLATE
    three, orbit = _globalise(*_three_sources())
    payload = json.dumps(data, separators=(",", ":"), default=lambda o: float(o) if isinstance(o, np.floating) else (o.tolist() if hasattr(o, "tolist") else str(o)))
    return (TEMPLATE.replace("/*__DATA__*/", payload.replace("</", "<\\/"))
            .replace("/*__THREE__*/", three.replace("</script", "<\\/script"))
            .replace("/*__ORBIT__*/", orbit.replace("</script", "<\\/script")))


# ------------------------------------------------------------------ entry
def build(out, outdir):
    cfg = out["cfg"]
    reg, F = DF.build_register(out["model"], out["results"], cfg["spec"], cfg["printer"], cfg["material"], out.get("repairs"),
                               (out.get("initial") or {}).get("results"))
    flds, tmin = collect_fields(out)
    figdir = os.path.join(outdir, "figures")
    figs = figures(out, flds, reg, F, figdir)
    html_s = sheet_html(out, reg, figs, F, flds)
    hp = os.path.join(outdir, "inspection_sheet.html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(html_s)
    pdf = None
    try:
        from weasyprint import HTML
        pdf = os.path.join(outdir, "inspection_sheet.pdf")
        HTML(hp).write_pdf(pdf)
    except Exception as e:
        pdf = None
    vp = os.path.join(outdir, "inspection_viewer.html")
    with open(vp, "w", encoding="utf-8") as f:
        f.write(viewer_html(viewer_data(out, flds, reg, F)))
    with open(os.path.join(outdir, "defect_register.json"), "w") as f:
        json.dump(rnd([{k: v for k, v in d.items()} for d in reg]), f, indent=2, default=str)
    return {"sheet_pdf": pdf, "sheet_html": hp, "viewer": vp, "defects": len(reg), "figures": figs}


def rebuild(outdir, cfg):
    """Regenerate the sheet + viewer from a finished run's qa_report.json without re-running the tests."""
    from . import model as M, printability as P_
    rep = json.load(open(os.path.join(outdir, "qa_report.json")))
    meta = rep["model"]
    md = M.load_model(cfg["model_path"], params=meta.get("parameters") or None, name=meta["name"])
    if md.has_cad:
        md.export_mesh(os.path.join(outdir, f"{md.name}.stl"), tolerance=meta.get("export_tolerance_mm") or 0.01)
    lab = meta.get("print_orientation")
    for l, T in P_.axis_orientations():
        if l == lab:
            md.orientation, md.orientation_label = T, l
    out = {"model": md, "results": rep["test_results"], "assessment": rep["final_assessment"], "meta": meta,
           "repairs": rep.get("repair_log") or [], "initial": None, "cfg": cfg}
    return build(out, outdir)
