"""Per-brain report (default profile): <work_dir>/<brain>/report/<brain>_report.pdf

  page 1   every candidate fit on its own L4 slab (fitted barrels solid, chosen fit framed), the global (brainreg)
           barrels, the main metrics and the barrel each probe track lands in under each fit
  page 2+  one page per probe track through the barrel field (target [tracks] target, or no target in the probe
           table): the paper figure, also saved as <brain>_h<hv>_<track>_paper_figure.{png,pdf,svg}
             a  flat L4, brainreg (global) barrels, probe dye and the track's L4 crossing
             b  flat L4, chosen (refined) barrels, same crop
             c  coronal slice through the track's L4 crossing: ch0 + probe dye, refined (solid) and brainreg (dashed)
             d  barrel along the probe vs depth below the pia, brainreg and refined, with the cortical layers
Needs the candidates' debug dumps (h<hv>/debug.npz, debug3d.npz), which every default-profile fit writes.
"""
import glob
import json
import os
import re

import matplotlib
import numpy as np
import tifffile

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402
from scipy import ndimage  # noqa: E402

from . import pipeline  # noqa: E402
from .atlas import SEPTA, collapse  # noqa: E402
from .register import PIX  # noqa: E402
from .tracks import hemisphere_tracks, insertions, l4_crossing  # noqa: E402
from .viz import ACR, PAL, ROW_LABEL, SIG_COL, flat_panel, flatten, name, rowcol, signal_flat, square_box  # noqa: E402

VOX = 10.0  # um, downsampled sample space
LAYERS = ("1", "2/3", "4", "5", "6a", "6b")
STYLE = {"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 7,
         "svg.fonttype": "none", "pdf.fonttype": 42, "axes.linewidth": 0.6}


def runs(v):
    """(start, stop, value) of the constant runs of a 1D array."""
    v = np.asarray(v)
    cut = np.flatnonzero(v[1:] != v[:-1]) + 1
    st, en = np.r_[0, cut], np.r_[cut, len(v)]
    return [(s, e, v[s]) for s, e in zip(st, en)]


def outlines(ax, lab, ls="-", lw=1.0, names=True, fs=6, alpha=1.0):
    """Smoothed outline of each barrel label in a 2D slice, row colours."""
    for k in np.unique(lab):
        if k <= 0 or k >= SEPTA:
            continue
        m = ndimage.gaussian_filter((lab == k).astype(np.float32), 0.8)
        ax.contour(m, [0.5], colors=[rowcol(k)], linewidths=lw, linestyles=ls, alpha=alpha)
        if names and (lab == k).sum() >= 300:
            cy, cx = np.argwhere(lab == k).mean(0)
            ax.text(cx, cy, name(k), color=rowcol(k), fontsize=fs, ha="center", va="center", weight="bold")


def barrel_at(lab, rc, win=40):
    """Barrel name at a flat (row, col), else the nearest barrel within win px ('' if none)."""
    r, c = int(round(rc[0])), int(round(rc[1]))
    if 0 <= r < lab.shape[0] and 0 <= c < lab.shape[1] and 0 < lab[r, c] < SEPTA:
        return name(lab[r, c])
    sub = lab[max(r - win, 0):r + win + 1, max(c - win, 0):c + win + 1]
    ys, xs = np.where((sub > 0) & (sub < SEPTA))
    if not len(ys):
        return ""
    i = int(np.hypot(ys + max(r - win, 0) - r, xs + max(c - win, 0) - c).argmin())
    return name(sub[ys[i], xs[i]]) + "?"


def load(d, hv):
    return dict(np.load(f"{d}/h{hv}/debug.npz")), np.load(f"{d}/h{hv}/debug3d.npz"), \
        json.load(open(f"{d}/h{hv}/metrics.json"))


# ------------------------------------------------------------------ page 1
def summary_page(cfg, bid, hv, cands, chosen, trk, V):
    names = sorted(cands, key=lambda n: (n.startswith("seeded"), n))
    n = len(names) + 1
    nc = min(n, 5)
    nr = int(np.ceil(n / nc))
    H = 1.3 + 2.75 * nr  # in: title strip + one row of square panels with their captions per row
    fig = plt.figure(figsize=(11.7, H))
    gs = fig.add_gridspec(nr, nc, left=0.02, right=0.98, top=1 - 0.95 / H, bottom=0.35 / H, hspace=0.32, wspace=0.06)
    F, rel = V["v_F"].astype(np.float32), V["v_rel"].astype(np.float32)
    dec = chosen["decision"] if chosen else "undecided"
    pick = chosen["candidate"] if chosen else None
    ttl = (f"{bid}, hemisphere {hv}: decision {dec}" + (f", fit {pick} ({chosen['source']})" if chosen and dec != "use_global"
                                                          else ""))
    fig.suptitle(ttl, fontsize=12, x=0.02, y=1 - 0.12 / H, ha="left", va="top")
    fig.text(0.02, 1 - 0.55 / H, "Each fit on its own L4 slab; solid = fitted barrels, rings = probe tracks at L4 "
             "(red = target). Contr. = barrel contrast (pass >= 0.30), LOO = leave-one-out warp error.", fontsize=8)
    base = [os.path.basename(t[0]) for t in trk]  # track labels: file name, with its folder when that is ambiguous
    short = {t[0]: (t[0] if base.count(os.path.basename(t[0])) > 1 else os.path.basename(t[0])) for t in trk}
    D0 = None
    for i, nm in enumerate([None] + names):
        ax = fig.add_subplot(gs[i // nc, i % nc])
        d = cands[pick if nm is None and pick else nm or names[0]]
        D = dict(np.load(f"{d}/h{hv}/debug.npz"))
        m = json.load(open(f"{d}/h{hv}/metrics.json"))
        D0 = D0 or D
        off = int(D["chosen_offset"])
        p = f"o{off}_"
        box = square_box((D["cols"] > 0) | (D["cols_new"] > 0))
        lab = D["cols"] if nm is None else D["cols_new"]
        flat_panel(ax, flatten(D[p + "l4"], D[p + "valid"]), D[p + "valid"], box, cols=lab, names=True, fs=5,
                   ls="dashed" if nm is None else "-", bar=i == 0)
        probe = []
        for tname, tgt, X, q in trk:
            x = l4_crossing(q, F, rel, D["flat_lo"], off, PIX)
            if x is None:
                continue
            col = "#ef4444" if tgt == cfg.track_target else "#cbd5e1"
            ax.scatter([x[1]], [x[0]], s=40, facecolors="none", edgecolors=col, linewidths=1.2, zorder=6)
            probe.append(f"{short[tname]}: {barrel_at(lab, x) or '-'}")
        if nm is None:
            head = "global (brainreg)"
            body = f"~{m['err_initial_um']:.0f} um from the image barrels"
        else:
            head = nm + ("  [chosen]" if nm == pick else "")
            body = (f"{m['n_matched']} matched, contr. {m['contrast_after']:.2f}, LOO {m['err_tps_loo_um']:.0f} um, "
                    f"slab {off:+d} um" + (f", seed {m['seed_residual_um']:.0f} um" if m.get("seed_residual_um") else ""))
        ax.set_title(head, fontsize=8, color="#15803d" if nm == pick else "k", weight="bold" if nm == pick else None)
        ax.text(0.5, -0.03, body + ("\n" + "; ".join(probe) if probe else ""), transform=ax.transAxes, ha="center",
                va="top", fontsize=6)
        if nm == pick:
            for s in ax.spines.values():
                s.set_visible(True)
                s.set_color("#15803d")
                s.set_linewidth(2.5)
    h = [Line2D([], [], color=PAL[r], lw=1.5, label=ROW_LABEL[r]) for r in "ABCDES"]
    fig.legend(handles=h, loc="upper right", bbox_to_anchor=(0.98, 1 - 0.1 / H), ncol=6, fontsize=7, frameon=False)
    return fig


# ------------------------------------------------------------------ paper figure (one track)
def paper_figure(cfg, bid, hv, d, tname, X, q, half_width_um=900):
    D, V, met = load(d, hv)
    reg = cfg.reg_dir(bid)
    d_off = int(D["chosen_offset"])
    p = f"o{d_off}_"
    cols, cols_new, flat_lo = D["cols"], D["cols_new"], D["flat_lo"]
    atl, out, region = V["v_atl"], V["v_out"], V["v_region"]
    depth = V["v_depth"].astype(np.float32)
    ch0 = V["v_ch0"].astype(np.float32)
    lab_reg = collapse(atl) * (V["v_hemi"] > 0)
    F, rel = V["v_F"].astype(np.float32), V["v_rel"].astype(np.float32)
    sl_ = tuple(slice(int(s0), int(s1)) for s0, s1 in D["sl"])
    sig_ch = [c for c in cfg.channels(reg) if c != 0]
    sig3 = (np.asarray(tifffile.memmap(cfg.ds_file(reg, sig_ch[0]), mode="r")[sl_]).astype(np.float32) if sig_ch
            else None)
    Fq, rq = F[tuple(q.T)], rel[tuple(q.T)]
    k4 = np.isfinite(Fq).all(1) & (np.abs(rq - d_off) < 60)
    cross = [tuple((Fq[k4] - flat_lo).mean(0) / PIX - 0.5)] if k4.any() else []
    i4 = int(np.flatnonzero(k4)[len(np.flatnonzero(k4)) // 2]) if k4.any() else len(q) // 2
    z4, y4, x4 = q[i4]

    plt.rcParams.update(STYLE)
    W, H = 4.9, 5.5
    fig = plt.figure(figsize=(W, H))
    side, gap, left = 2.0, 0.55, 0.3
    pw, ph = side / W, side / H
    xs = [(left + i * (side + gap)) / W for i in range(2)]
    ys = [(H - 0.25 - side) / H, (H - 0.25 - 2 * side - 0.38) / H]
    ax = {k: fig.add_axes([xs[i % 2], ys[i // 2], pw, ph]) for i, k in enumerate("abcd")}

    # a, b: flat L4 views
    sig = signal_flat(sig3, F, region & (V["v_hemi"] > 0), flat_lo, D[p + "l4"].shape) if sig3 is not None else None
    valid = D[p + "valid"]
    l4 = flatten(D[p + "l4"], valid)
    box = square_box((cols > 0) | (cols_new > 0))
    blobs = D[p + "blobs"]
    ref = np.where(np.isin(blobs, np.asarray(D["ib"]) + 1), blobs, 0)
    for k, lab, t, ls in (("a", cols, "brainreg (global)", "dashed"), ("b", cols_new, "refined (local)", "-")):
        flat_panel(ax[k], l4, valid, box, cols=lab, names=True, title=t, fs=5.5, bar=k == "a", ref=ref, ls=ls,
                   sig=sig, cross=cross)
        ax[k].title.set_fontsize(8)

    # c: coronal slice centred on the probe dye near the track's L4 crossing
    hw, r_ = int(half_width_um / VOX), int(400 / VOX)
    yc, xc = y4, x4
    if sig3 is not None:
        ya, xa = max(y4 - r_, 0), max(x4 - r_, 0)
        win = sig3[z4, ya:y4 + r_, xa:x4 + r_]
        if win.size:
            cy_, cx_ = np.argwhere(win >= np.percentile(win, 99.5)).mean(0)
            yc, xc = int(round(ya + cy_)), int(round(xa + cx_))
    y0, y1 = max(yc - hw, 0), min(yc + hw, ch0.shape[1])
    x0, x1 = max(xc - hw, 0), min(xc + hw, ch0.shape[2])
    img = ch0[z4, y0:y1, x0:x1]
    axd = ax["c"]
    vlo, vhi = np.nanpercentile(img, (1, 99.5))
    axd.imshow(img, cmap="gray", vmin=vlo, vmax=vhi, interpolation="bilinear")
    if sig3 is not None:
        s1 = sig3[z4, y0:y1, x0:x1]
        slo, shi = np.nanpercentile(s1, (50, 99.9))
        s = np.clip((s1 - slo) / max(shi - slo, 1e-6), 0, 1)
        rgba = np.zeros(s.shape + (4,), np.float32)
        rgba[..., :3] = matplotlib.colors.to_rgb(SIG_COL)
        rgba[..., 3] = 0.85 * s ** 1.5
        axd.imshow(rgba, interpolation="bilinear")
    outlines(axd, lab_reg[z4, y0:y1, x0:x1], ls="dashed", lw=0.6, names=False, alpha=0.7)
    outlines(axd, out[z4, y0:y1, x0:x1], ls="-", lw=1.1, names=True, fs=6)
    axd.scatter([x4 - x0], [y4 - y0], s=40, facecolors="none", edgecolors="w", linewidths=1.4, zorder=5)
    axd.scatter([x4 - x0], [y4 - y0], s=40, facecolors="none", edgecolors=SIG_COL, linewidths=0.7, zorder=6)
    L = 500 / VOX
    axd.plot([0.05 * (x1 - x0), 0.05 * (x1 - x0) + L], [0.95 * (y1 - y0)] * 2, color="w", lw=2, solid_capstyle="butt")
    axd.text(0.05 * (x1 - x0) + L / 2, 0.93 * (y1 - y0), "500 um", color="w", ha="center", va="bottom", fontsize=6)
    axd.set_xticks([])
    axd.set_yticks([])
    for sp_ in axd.spines.values():
        sp_.set_visible(False)
    axd.set_title(f"coronal, track {os.path.basename(tname)} at L4", fontsize=8)

    # d: barrel along the probe
    axe = ax["d"]
    dq = depth[tuple(q.T)].astype(float)
    acr = [ACR.get(int(v), "") for v in atl[tuple(q.T)]]
    lay = np.array([m.group(1) if (m := re.search(r"(1|2/3|4|5|6a|6b)$", s_)) and s_.startswith("SSp") else ""
                    for s_ in acr])
    inc = np.flatnonzero(lay != "")
    if len(inc) == 0:
        inc = np.arange(len(q))
    i0, i1 = inc[0], inc[-1] + 1
    dmax = np.nanmax(dq[i0:i1]) + 20
    for s_, e_, v in runs(lay[i0:i1]):
        if not v:
            continue
        a_, b_ = dq[i0 + s_], dq[i0 + e_ - 1] + VOX
        axe.add_patch(Rectangle((-0.5, a_), 3.0, b_ - a_, color="0.93" if LAYERS.index(v) % 2 == 0 else "0.86", lw=0,
                                zorder=0))
        axe.text(-0.45, (a_ + b_) / 2, f"L{v}", fontsize=6.5, va="center", ha="left", color="0.3")
    for i, lab in enumerate((lab_reg, out)):
        b = lab[tuple(q.T)][i0:i1].astype(int)
        b = np.where(b >= SEPTA, 0, b)
        rr = runs(b)
        for j in range(1, len(rr) - 1):  # fill gaps of <= 30 um between runs of the same barrel
            s0, e0, v0 = rr[j]
            if v0 == 0 and e0 - s0 <= 3 and rr[j - 1][2] == rr[j + 1][2] > 0:
                b[s0:e0] = rr[j - 1][2]
        xc_ = 0.75 + i * 1.0
        for s_, e_, v in runs(b):
            if v <= 0:
                continue
            a_, b_ = dq[i0 + s_], dq[i0 + e_ - 1] + VOX
            axe.add_patch(Rectangle((xc_ - 0.3, a_), 0.6, b_ - a_, color=rowcol(v), lw=0, zorder=2))
            if b_ - a_ >= 40:
                axe.text(xc_, (a_ + b_) / 2, name(v), fontsize=7, ha="center", va="center", weight="bold",
                         color="0.1", zorder=3)
    bimg = np.nanmedian(V["v_bimg"][tuple(q.T)].astype(float))
    axe.axhline(bimg, color="0.2", lw=0.7, ls=":", zorder=4)
    axe.text(1.25, bimg - 6, "image L4 bottom", fontsize=5, va="bottom", ha="center", color="0.2", zorder=4)
    axe.set_xlim(-0.5, 2.5)
    axe.set_ylim(dmax, max(np.nanmin(dq[i0:i1]) - 20, 0))
    axe.set_xticks([0.75, 1.75], ["brainreg", "refined"])
    axe.tick_params(axis="x", length=0)
    axe.set_ylabel("depth below pia (um)")
    for sp_ in ("top", "right"):
        axe.spines[sp_].set_visible(False)
    axe.set_title("barrel along the probe", fontsize=8)

    h = [Line2D([], [], color=PAL[r], lw=1.5, label=ROW_LABEL[r]) for r in "ABCDES"]
    h += [Line2D([], [], color="0.3", lw=1.0, ls="--", label="brainreg"),
          Line2D([], [], color="0.3", lw=1.0, label="refined"),
          Line2D([], [], color="0.7", lw=0.8, label="image barrels"),
          Line2D([], [], ls="", marker="o", mfc="none", mec=SIG_COL, mew=1.0, ms=5, label="track L4 crossing")]
    if sig3 is not None:
        h.append(Patch(color=SIG_COL, alpha=0.7, label=f"probe dye (ch{sig_ch[0]})"))
    fig.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=4, fontsize=6, frameon=False,
               handlelength=1.6, columnspacing=1.2)
    for k in "abcd":
        bb = ax[k].get_position()
        fig.text(bb.x0 - 0.01, bb.y1 + 0.012, k, fontsize=11, weight="bold", ha="right", va="bottom")
    return fig


# ------------------------------------------------------------------ the report
def report(cfg, bid):
    """Write <work_dir>/<brain>/report/<brain>_report.pdf and the paper figures. Returns the PDF path."""
    hv = cfg.hemispheres[0]
    cands = pipeline.existing(cfg, bid)
    if not cands:
        print(f"{bid}: no candidate fits, no report")
        return None
    cf = f"{cfg.home_dir(bid)}/chosen.json"
    chosen = json.load(open(cf)) if os.path.exists(cf) else None
    pick = chosen["candidate"] if chosen else max(cands, key=lambda n: pipeline.score(pipeline.metrics(cands[n], (hv,))))
    D, V, _ = load(cands[pick], hv)
    trk = hemisphere_tracks(cfg, bid, D, V, insertions(cfg))
    rd = cfg.report_dir(bid)
    os.makedirs(rd, exist_ok=True)
    for f in glob.glob(f"{rd}/{bid}_h{hv}_*_paper_figure.*"):
        os.remove(f)
    foot = ndimage.binary_dilation(D["foot"], iterations=20)
    F, rel = V["v_F"].astype(np.float32), V["v_rel"].astype(np.float32)
    pdf_path = f"{rd}/{bid}_report.pdf"
    with PdfPages(pdf_path + ".tmp") as pdf:
        plt.rcParams.update(plt.rcParamsDefault)
        fig = summary_page(cfg, bid, hv, cands, chosen, trk, V)
        pdf.savefig(fig)
        plt.close(fig)
        if not chosen or chosen["decision"] != "use_global":
            for tname, tgt, X, q in trk:
                x = l4_crossing(q, F, rel, D["flat_lo"], int(D["chosen_offset"]), PIX)
                in_field = x is not None and foot[int(np.clip(round(x[0]), 0, foot.shape[0] - 1)),
                                                  int(np.clip(round(x[1]), 0, foot.shape[1] - 1))]
                if not in_field or tgt not in (cfg.track_target, ""):
                    continue
                fig = paper_figure(cfg, bid, hv, cands[pick], tname, X, q)
                stem = f"{rd}/{bid}_h{hv}_{tname.replace('/', '_')}_paper_figure"
                for ext in ("png", "pdf", "svg"):
                    fig.savefig(f"{stem}.{ext}", dpi=300, facecolor="white")
                pdf.savefig(fig)
                plt.close(fig)
                plt.rcParams.update(plt.rcParamsDefault)
    os.replace(pdf_path + ".tmp", pdf_path)
    print(f"{bid}: report {pdf_path}", flush=True)
    return pdf_path


def stale(cfg, bid):
    """True when the report is missing or older than the brain's choice or one of its candidates."""
    f = f"{cfg.report_dir(bid)}/{bid}_report.pdf"
    if not os.path.exists(f):
        return True
    t = os.path.getmtime(f)
    src = [f"{cfg.home_dir(bid)}/chosen.json"] + [f"{d}/h{cfg.hemispheres[0]}/metrics.json"
                                                  for d in pipeline.existing(cfg, bid).values()]
    return any(os.path.exists(s) and os.path.getmtime(s) > t for s in src)
