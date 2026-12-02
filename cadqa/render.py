"""Headless engineering renderer: painter's-algorithm orthographic shading with scalar field maps,
numbered callouts and zoom-in crops. Pure numpy + matplotlib (no GPU, no display)."""
from __future__ import annotations

import math
import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib import cm, colors as mcolors

VIEWS = {"iso": (28, -52), "iso_back": (28, 128), "top": (89.9, -90), "front": (0, -90), "right": (0, 0), "bottom_iso": (-30, -52)}
STEEL = np.array([0.74, 0.77, 0.80])


def view_matrix(elev, azim):
    e, a = math.radians(elev), math.radians(azim)
    # camera looks from direction d toward origin
    d = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.999 else np.array([0, 1.0, 0])
    x = np.cross(up, d)
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    return np.vstack([x, y, d])  # rows: screen x, screen y, depth (toward viewer)


def project(R, pts):
    p = np.asarray(pts) @ R.T
    return p[..., :2], p[..., 2]


def shade(normals, R, base_rgb, ambient=0.38):
    light = np.array([0.35, 0.55, 0.75])
    light = light / np.linalg.norm(light)
    n_cam = normals @ R.T
    diff = np.clip(n_cam @ light, 0, 1)
    spec = np.clip(n_cam @ (light + np.array([0, 0, 1])) / np.linalg.norm(light + np.array([0, 0, 1])), 0, 1) ** 24
    k = ambient + (1 - ambient) * diff
    rgb = np.clip(base_rgb[:, :3] * k[:, None] + 0.18 * spec[:, None], 0, 1)
    return rgb


def face_colors(n_faces, field=None, vmin=None, vmax=None, cmap="turbo", highlight=None, highlight_rgb=(0.86, 0.1, 0.55)):
    if field is None:
        base = np.tile(STEEL, (n_faces, 1))
        norm = None
    else:
        f = np.asarray(field, float)
        vmin = np.nanmin(f) if vmin is None else vmin
        vmax = np.nanmax(f) if vmax is None else vmax
        norm = mcolors.Normalize(vmin=vmin, vmax=vmax if vmax > vmin else vmin + 1e-9)
        base = plt.get_cmap(cmap)(norm(np.nan_to_num(f, nan=vmin)))[:, :3]
    if highlight is not None:
        base = base.copy()
        base[np.asarray(highlight, bool)] = highlight_rgb
    return base, norm


def draw(ax, V, F, R, rgb_faces, clip_box=None, alpha=1.0):
    tri = V[F]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1)
    ok = ln > 0
    n[ok] /= ln[ok, None]
    xy, z = project(R, tri)
    depth = z.mean(axis=1)
    front = (n @ R[2]) > -1e-6
    sel = front & ok
    if clip_box is not None:
        cx, cy, r = clip_box
        c2 = xy.mean(axis=1)
        sel &= (np.abs(c2[:, 0] - cx) < 1.6 * r) & (np.abs(c2[:, 1] - cy) < 1.6 * r)
    idx = np.where(sel)[0]
    idx = idx[np.argsort(depth[idx])]
    rgb = shade(n[idx], R, np.asarray(rgb_faces)[idx])
    pc = PolyCollection(xy[idx], facecolors=rgb, edgecolors=rgb, linewidths=0.25, antialiased=True, alpha=alpha)
    ax.add_collection(pc)
    return xy


def render(V, F, path=None, field=None, vmin=None, vmax=None, cmap="turbo", view="iso", title=None, cbar_label=None,
           callouts=None, highlight=None, zoom=None, size=(5.2, 4.2), dpi=170, ax=None, bg="white", note=None):
    """callouts: list of (label, xyz). zoom: (xyz, radius_mm). Returns path or fig."""
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    R = view_matrix(*VIEWS.get(view, view if isinstance(view, tuple) else VIEWS["iso"]))
    rgb, norm = face_colors(len(F), field, vmin, vmax, cmap, highlight)
    own = ax is None
    if own:
        fig, ax = plt.subplots(figsize=size, dpi=dpi)
        fig.patch.set_facecolor(bg)
    clip = None
    if zoom is not None:
        zc, zr = zoom
        zxy, _ = project(R, np.asarray(zc)[None])
        clip = (zxy[0, 0], zxy[0, 1], zr)
    draw(ax, V, F, R, rgb, clip)
    allxy, _ = project(R, V)
    if zoom is None:
        lo, hi = allxy.min(axis=0), allxy.max(axis=0)
        pad = 0.08 * (hi - lo).max() + 1e-6
        ax.set_xlim(lo[0] - pad, hi[0] + pad)
        ax.set_ylim(lo[1] - pad, hi[1] + pad)
    else:
        ax.set_xlim(clip[0] - zr, clip[0] + zr)
        ax.set_ylim(clip[1] - zr, clip[1] + zr)
    ax.set_aspect("equal")
    ax.axis("off")
    if callouts:
        span = (ax.get_xlim()[1] - ax.get_xlim()[0])
        for k, (lab, p) in enumerate(callouts):
            pxy, _ = project(R, np.asarray(p)[None])
            x, y = pxy[0]
            ang = math.radians(35 + 70 * (k % 4))
            dx, dy = 0.13 * span * math.cos(ang), 0.13 * span * math.sin(ang)
            ax.plot([x], [y], marker="o", ms=5, mfc="none", mec="#111", mew=1.3, zorder=50)
            ax.annotate(lab, (x, y), (x + dx, y + dy), fontsize=7.5, fontweight="bold", color="white", ha="center", va="center",
                        zorder=51, bbox=dict(boxstyle="circle,pad=0.25", fc="#111", ec="white", lw=0.6),
                        arrowprops=dict(arrowstyle="-", color="#111", lw=0.9))
    if zoom is not None:
        ax.add_patch(plt.Circle((clip[0], clip[1]), 0.22 * zr, fill=False, ec="#111", lw=1.4, ls="--", zorder=40))
        # scale bar
        L = _nice(zr * 0.6)
        x0, y0 = clip[0] - zr * 0.9, clip[1] - zr * 0.88
        ax.plot([x0, x0 + L], [y0, y0], color="#111", lw=2.2, zorder=60)
        ax.text(x0 + L / 2, y0 + zr * 0.05, f"{L:g} mm", ha="center", va="bottom", fontsize=7, zorder=60)
    if title:
        ax.set_title(title, fontsize=9, fontweight="bold", loc="left")
    if note:
        ax.text(0.01, 0.01, note, transform=ax.transAxes, fontsize=6.5, color="#333", va="bottom")
    if norm is not None and cbar_label and own:
        sm = cm.ScalarMappable(norm=norm, cmap=cmap)
        cb = fig.colorbar(sm, ax=ax, fraction=0.04, pad=0.02)
        cb.set_label(cbar_label, fontsize=7.5)
        cb.ax.tick_params(labelsize=7)
    if own:
        fig.tight_layout()
        if path:
            fig.savefig(path, dpi=dpi, facecolor=fig.get_facecolor())
            plt.close(fig)
            return path
        return fig
    return ax


def _nice(x):
    if x <= 0:
        return 1
    e = 10 ** math.floor(math.log10(x))
    for m in (5, 2, 1):
        if m * e <= x:
            return m * e
    return e


def node_to_face(F, nodal):
    return np.asarray(nodal)[np.asarray(F)].mean(axis=1)
