"""Drawing helpers shared by the report, the paper figures and the review page: flat-L4 panels with barrel outlines
coloured by row, the probe-dye (signal channel) overlay, and slab flattening."""
import matplotlib
import matplotlib.colors
import numpy as np
from scipy import ndimage

from .atlas import BARREL_NAMES, S, SEPTA, row_of
from .register import PIX


ACR = dict(zip(S.id.astype(int), S.acronym))


def name(k):
    return BARREL_NAMES[int(k) - 1] if 0 < int(k) <= len(BARREL_NAMES) else ""


PAL = {"A": "#FF6F6F", "B": "#FFB547", "C": "#B5E655", "D": "#4DD4E8", "E": "#A98BFF", "S": "#F77FE0"}


def rowcol(k):
    return PAL[row_of(name(k))]


ROW_LABEL = {"A": "row A", "B": "row B", "C": "row C", "D": "row D", "E": "row E", "S": "straddlers"}


REF_COL = "white"


SIG_COL = "#FF3B30"  # signal channel (probe dye) overlay


def flatten(img, valid, sigma=30, fine=0.8):
    """Slab with the slow brightness gradient removed: ratio to a normalised-convolution Gaussian (300 um)."""
    w = valid.astype(np.float32)
    x = np.where(valid, np.nan_to_num(img), 0).astype(np.float32)
    bg = ndimage.gaussian_filter(x, sigma) / np.maximum(ndimage.gaussian_filter(w, sigma), 1e-3)
    return ndimage.gaussian_filter(x, fine) / np.maximum(ndimage.gaussian_filter(w, fine), 1e-3) / np.maximum(bg, 1e-6)


def square_box(mask, pad=25):
    """Square (y0, y1, x0, x1) around a mask, pad in flat px (10 um)."""
    ys, xs = np.where(mask)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    h = max(ys.max() - ys.min(), xs.max() - xs.min()) / 2 + pad
    return cy - h, cy + h, cx - h, cx + h


def draw(ax, cols, lw=1.0, names=True, fs=8, ls="-", alpha=1.0):
    """Barrel outlines (smoothed contour of each barrel mask) coloured by row, names at the centroids."""
    for k in np.unique(cols):
        if k <= 0 or k >= SEPTA:
            continue
        m = ndimage.gaussian_filter((cols == k).astype(np.float32), 1.0)
        ax.contour(m, [0.5], colors=[rowcol(k)], linewidths=lw, linestyles=ls, alpha=alpha)
        if names:
            cy, cx = np.argwhere(cols == k).mean(0)
            ax.text(cx, cy, name(k), color=rowcol(k), fontsize=fs, ha="center", va="center", weight="bold")


def draw_ref(ax, blobs, lw=0.7):
    """Reference: outline of each image barrel (watershed blob) the atlas barrels were matched to."""
    for k in np.unique(blobs):
        if k <= 0:
            continue
        m = ndimage.gaussian_filter((blobs == k).astype(np.float32), 1.0)
        ax.contour(m, [0.5], colors=[REF_COL], linewidths=lw, alpha=0.9)


def signal_flat(sig3, F, region, flat_lo, shape):
    """Signal channel projected onto the flat map: per flat pixel the 99th percentile over the whole column (pia to
    WM), background-subtracted and scaled to 0..1 (median -> 0, 99.9th percentile of the field -> 1)."""
    m = region & np.isfinite(F).all(-1)
    ij = np.rint((F[m] - flat_lo) / PIX - 0.5).astype(int)
    ok = (ij >= 0).all(1) & (ij[:, 0] < shape[0]) & (ij[:, 1] < shape[1])
    ij, v = ij[ok], sig3[m][ok].astype(np.float32)
    lin = ij[:, 0] * shape[1] + ij[:, 1]
    o = np.lexsort((v, lin))
    lin, v = lin[o], v[o]
    starts = np.r_[0, np.flatnonzero(np.diff(lin)) + 1]
    ends = np.r_[starts[1:], len(lin)]
    out = np.full(shape[0] * shape[1], np.nan, np.float32)
    out[lin[starts]] = v[starts + ((ends - starts - 1) * 0.99).astype(int)]
    out = out.reshape(shape)
    have = np.isfinite(out)
    out = ndimage.gaussian_filter(np.where(have, out, 0), 1.0) / np.maximum(
        ndimage.gaussian_filter(have.astype(np.float32), 1.0), 1e-3)
    lo, hi = np.nanpercentile(out[have], (50, 99.9))
    return np.where(have, np.clip((out - lo) / max(hi - lo, 1e-6), 0, 1), 0)


def draw_signal(ax, sig, gamma=1.5, amax=0.85):
    rgba = np.zeros(sig.shape + (4,), np.float32)
    rgba[..., :3] = matplotlib.colors.to_rgb(SIG_COL)
    rgba[..., 3] = amax * sig ** gamma
    ax.imshow(rgba, interpolation="bilinear")


def flat_panel(ax, img, valid, box, cols=None, cols_ghost=None, signed=False, title="", fs=7, bar=True, names=True,
               ref=None, ls="-", sig=None, cross=()):
    """One square flat-L4 view: grey image (contrast from the visible valid pixels), barrel outlines, 500 um bar."""
    y0, y1, x0, x1 = box
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    inbox = valid & (yy >= y0) & (yy <= y1) & (xx >= x0) & (xx <= x1)
    v = img[inbox] if inbox.any() else img[valid]
    if signed:
        s_ = np.percentile(np.abs(v), 99)
        lo, hi = -s_, s_
    else:
        lo, hi = np.percentile(v, (1, 99.5))
    ax.set_facecolor("black")
    ax.imshow(np.where(valid, img, np.nan), cmap="gray", vmin=lo, vmax=hi, interpolation="bilinear")
    if sig is not None:
        draw_signal(ax, sig)
    if ref is not None:
        draw_ref(ax, ref)
    if cols_ghost is not None:
        draw(ax, cols_ghost, lw=0.8, names=False, ls="dashed", alpha=0.8)
    if cols is not None:
        draw(ax, cols, lw=1.3, fs=fs, names=names, ls=ls)
    for r_, c_ in cross:
        ax.scatter([c_], [r_], s=70, facecolors="none", edgecolors="w", linewidths=1.6, zorder=5)
        ax.scatter([c_], [r_], s=70, facecolors="none", edgecolors=SIG_COL, linewidths=0.8, zorder=6)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    if bar:
        L = 500 / PIX
        bx, by = x0 + 0.05 * (x1 - x0), y1 - 0.05 * (y1 - y0)
        ax.plot([bx, bx + L], [by, by], color="w", lw=2.5, solid_capstyle="butt")
        ax.text(bx + L / 2, by - 0.025 * (y1 - y0), "500 um", color="w", ha="center", va="bottom", fontsize=fs)
    if title:
        ax.set_title(title, fontsize=fs + 2)
