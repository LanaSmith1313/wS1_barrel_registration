"""Probe tracks (brainglobe segmentation, sample space): read the clicked points, resample them along the track, and
find where each track crosses L4 of the barrel field."""
import glob
import os

import h5py
import numpy as np
import pandas as pd


def read_points(f):
    with h5py.File(f, "r") as h:
        return h["df/block0_values"][:].astype(np.float64)


def track_samples(P, depth, lo):
    """Clicked points (sample voxels) -> crop voxels every 10 um along the main axis, shallow end first."""
    P = P - lo
    c = P.mean(0)
    u = np.linalg.svd(P - c)[2][0]
    P = P[np.argsort((P - c) @ u)]
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    tt = np.arange(0, t[-1] + 1e-9, 1.0)
    X = np.stack([np.interp(tt, t, P[:, k]) for k in range(3)], 1)
    q = np.clip(np.rint(X).astype(int), 0, np.array(depth.shape) - 1)
    dq = depth[tuple(q.T)].astype(float)
    if np.nanmean(dq[: len(dq) // 4]) > np.nanmean(dq[-len(dq) // 4:]):
        X, q = X[::-1], q[::-1]
    return X, q


def insertions(cfg):
    """Probe table (optional, [tracks] insertions): mouse_name, probe_id, target_area."""
    if cfg.insertions and os.path.exists(cfg.insertions):
        return pd.read_csv(cfg.insertions)
    return pd.DataFrame(columns=["mouse_name", "probe_id", "target_area"])


def target_of(ins, bid, track_name):
    """Target area of a track from the probe table: mouse_name is a prefix of the brain id, probe_id the number in
    the track file name (imec<N>)."""
    probe = os.path.basename(track_name).replace("imec", "")
    m = ins.mouse_name.astype(str).map(bid.startswith) & (ins.probe_id.astype(str) == probe)
    t = ins[m].target_area
    return str(t.iloc[0]) if len(t) else ""


def hemisphere_tracks(cfg, bid, D, V, ins=None):
    """[(track name, target, X, q)] for every track file of the brain that runs mostly through the fitted hemisphere.
    D, V: the fit's debug.npz / debug3d.npz (crop origin, depth below the pia, hemisphere mask)."""
    ins = insertions(cfg) if ins is None else ins
    lo = np.array([s[0] for s in D["sl"]])
    depth, hemi = V["v_depth"].astype(np.float32), V["v_hemi"]
    root = f"{cfg.reg_dir(bid)}/{cfg.tracks_glob.split('**')[0].rstrip('/')}"
    out, seen = [], set()
    for f in sorted(glob.glob(f"{cfg.reg_dir(bid)}/{cfg.tracks_glob}", recursive=True)):
        name = os.path.relpath(f, root).replace(".points", "").replace("\\", "/")
        try:
            X, q = track_samples(read_points(f), depth, lo)
        except Exception:
            continue
        if (hemi[tuple(q.T)] > 0).mean() <= 0.5:
            continue
        key = tuple(np.round(X[[0, -1]]).astype(int).ravel())  # the same track is often saved twice
        if key in seen:
            continue
        seen.add(key)
        out.append((name, target_of(ins, bid, name), X, q))
    return out


def l4_crossing(q, F, rel, flat_lo, d_off, pix):
    """Flat (row, col) where a track crosses the fitted L4 slab (mean over the samples within 60 um of it)."""
    Fq, rq = F[tuple(q.T)], rel[tuple(q.T)]
    k = np.isfinite(Fq).all(1) & (np.abs(rq - d_off) < 60)
    if not k.any():
        return None
    r, c = (Fq[k] - flat_lo).mean(0) / pix - 0.5
    return float(r), float(c)
