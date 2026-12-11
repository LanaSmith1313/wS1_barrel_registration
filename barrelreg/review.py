"""Review page (default profile): compare every candidate fit of a brain, decide, and click seeds for a seeded refit.

build(cfg)   writes <work_dir>/review/: index.html (barrelreg/data/review.html), manifest.json (brain list and a
             summary of every fit), brains/<ID>.json (fits as barrel outlines, global outlines, atlas centroids for the
             live seed preview, probe tracks with the barrel each fit puts them in) and img/ (tile sheets: each fit's
             own L4 slab, the backgrounds, and the seed images). Only brains whose candidates changed are rebuilt.
serve(cfg)   serves the page on http://localhost:8000 and keeps its decisions as JSON files in
             <work_dir>/review/db/<collection>/<brain>.json (collections picks, seeds, requests, status).
             While it runs, a background worker fits every seed request (refit -> report -> page rebuild for that
             brain, one brain at a time, log in review/logs/) and runs the final export when the page asks for it.
             On a remote machine: ssh -L 8000:localhost:8000 <server>, then open http://localhost:8000.

Seed images (every brain): flat L4 slabs on the template flat grid, so a click is a flat pixel (row, col) of the grid
the fit uses (BARRELREG_SEEDS). Per channel (plus ch0+1, geometric mean), per slab (single depths, the mean of
-150..0 um, and "auto": per region the depth with the strongest barrel texture) and per sharpening amount, in six
renderings (bright puncta removed, flattened, holes masked, locally equalised):
  band    band-passed at the barrel scale (20-120 um): barrels bright, septa dark
  L4spec  band of (slab - mean of the L2/3 and L5 slabs): keeps what is specific to L4, removes vessels and damage
  pct25   band of a local 25th-percentile filter: stronger puncta suppression
  septa   black-hat (grey closing - image), inverted: the septa network as dark lines
  clean   despeckled slab only
  raw     flattened slab
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from multiprocessing import Pool

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage import exposure, measure

from . import pipeline
from .atlas import BARREL_NAMES, SEPTA
from .register import PIX
from .tracks import hemisphere_tracks, insertions, l4_crossing
from .viz import flatten, square_box

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "review.html")
SLABS = (-150, -100, -50, 0)  # single slabs shown (um from the L4 bottom, 25 um depth stack of debug.npz)
OTHER = ((-400, -250), (50, 150))  # L2/3 and L5 slabs for L4spec
MEAN_RANGE = (-150, 0)
AUTO_RANGE = (-250, 50)  # depths the auto slab may pick from
MODES = ["band", "L4spec", "pct25", "septa", "clean", "raw"]


# ------------------------------------------------------------------ image renderings
def disk(r):
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def stretch(g, valid, lo_hi=(1, 99.5)):
    lo, hi = np.percentile(g[valid], lo_hi)
    return np.clip((np.where(valid, g, lo) - lo) / max(hi - lo, 1e-9), 0, 1)


def fl(x, v):
    return np.log(np.maximum(flatten(x, v), 1e-3))


def despeck(x, v):
    """bright puncta < ~70 um removed (grey opening), then a 3 px median"""
    x = np.where(v, x, np.median(x[v]))
    return ndimage.median_filter(ndimage.grey_opening(x, footprint=disk(3)), 3)


def holes(x, v):
    """conservative damage mask: the darkest 2 % of the despeckled, flattened slab, opened and dilated"""
    h = v & (x < np.percentile(x[v], 2))
    return ndimage.binary_dilation(ndimage.binary_opening(h, iterations=2), iterations=3)


def band(x, v, s1=2, s2=12):
    w = v.astype(np.float32)
    xx = np.where(v, x, 0)
    return (ndimage.gaussian_filter(xx, s1) / np.maximum(ndimage.gaussian_filter(w, s1), 1e-3)
            - ndimage.gaussian_filter(xx, s2) / np.maximum(ndimage.gaussian_filter(w, s2), 1e-3))


def zs(x, v):
    return np.where(v, (x - x[v].mean()) / max(x[v].std(), 1e-9), 0)


def eq(x, v):
    return exposure.equalize_adapthist(stretch(x, v, (2, 98)), kernel_size=40, clip_limit=0.015)


def render(img, valid, other=None):
    """{mode: (image 0-1, valid)}. other: z-scored, despeckled, flattened mean of the L2/3 and L5 slabs (or None)."""
    out = {"raw": (stretch(flatten(img, valid), valid), valid)}
    x = fl(despeck(img, valid), valid)
    v = valid & ~holes(x, valid)
    out["clean"] = (eq(x, v), v)
    out["band"] = (eq(band(x, v), v), v)
    p25 = ndimage.percentile_filter(np.where(valid, img, np.median(img[valid])), 25, footprint=disk(4))
    out["pct25"] = (eq(band(fl(p25, valid), v), v), v)
    if other is not None:
        out["L4spec"] = (eq(band(zs(x, v) - other, v), v), v)
    out["septa"] = (eq(-ndimage.gaussian_filter(ndimage.grey_closing(x, footprint=disk(6)) - x, 1.5), v), v)
    return out


def stack(f):
    d = np.load(f)
    return d["offsets"].astype(int), d["stack_img"], d["stack_valid"].astype(bool)


def auto_slab(offs, S, Vd):
    """depth-adaptive slab: per region the depth (AUTO_RANGE) whose barrel-scale band energy is highest (soft-max
    over depths, energies normalised per depth), applied to the flattened slabs"""
    k = (offs >= AUTO_RANGE[0]) & (offs <= AUTO_RANGE[1])
    v = Vd[k].all(0)
    F, E = [], []
    for img in S[k]:
        x = fl(despeck(img, v), v)
        E.append(np.sqrt(ndimage.gaussian_filter(zs(band(x, v), v) ** 2, 15)))
        F.append(flatten(img, v))
    E = np.array(E)
    E /= E[:, v].mean(1)[:, None, None]
    w = np.exp((E - E.max(0)) / 0.15)
    w /= w.sum(0)
    return (w * np.array(F)).sum(0), v


def slabs_of(offs, S, Vd):
    """{slab name: (image, valid)} and the L2/3 + L5 reference for L4spec"""
    out = {}
    m = (offs >= MEAN_RANGE[0]) & (offs <= MEAN_RANGE[1])
    out["mean"] = (np.mean([flatten(S[i], Vd[m].all(0)) for i in np.where(m)[0]], 0), Vd[m].all(0))
    out["auto"] = auto_slab(offs, S, Vd)
    for o in SLABS:
        i = int(np.where(offs == o)[0][0])
        out[str(o)] = (S[i], Vd[i])
    oth = [i for i, o in enumerate(offs) if OTHER[0][0] <= o <= OTHER[0][1] or OTHER[1][0] <= o <= OTHER[1][1]]
    vo = Vd.all(0)
    other = np.mean([zs(fl(despeck(S[i], vo), vo), vo) for i in oth], 0) if oth else None
    return out, other


def unsharp(S, Vd, amount, sigma_px=6.0):
    """unsharp mask per depth slab, I + amount * (I - Gaussian(I, 60 um)), the 2D analogue of the fit's sharpening"""
    out = np.empty_like(S, dtype=np.float32)
    for i, (x, v) in enumerate(zip(S, Vd)):
        w = v.astype(np.float32)
        xx = np.where(v, x, 0).astype(np.float32)
        g = ndimage.gaussian_filter(xx, sigma_px) / np.maximum(ndimage.gaussian_filter(w, sigma_px), 1e-3)
        out[i] = np.where(v, np.maximum(x + amount * (x - g), 1e-3), x)
    return out


# ------------------------------------------------------------------ page data
def label(vid):
    """readable fit name from the candidate name, e.g. seeded_ch1_sharp1 -> seeded · ch1 · sharpened x1"""
    parts = ["seeded"] if vid.startswith("seeded_") else []
    m = re.search(r"ch(\d+)", vid)
    if m:
        parts.append(f"ch{m.group(1)}")
    m = re.search(r"sharp([\dp]+)", vid)
    if m:
        parts.append(f"sharpened x{m.group(1).replace('p', '.')}")
    if vid.endswith("_lesion"):
        parts.append("lesion mask")
    return " · ".join(parts) or vid


def kind(vid):
    return "seeded" if vid.startswith("seeded") else "auto"


def polys(lab):
    """{barrel name: [[r, c], ...]} outline polygons of a flat label image"""
    out = {}
    for k in range(1, SEPTA):
        m = lab == k
        if not m.any():
            continue
        c = max(measure.find_contours(np.pad(m, 1).astype(float), 0.5), key=len) - 1
        out[BARREL_NAMES[k - 1]] = np.round(measure.approximate_polygon(c, 0.6), 1).tolist()
    return out


def barrel_at(lab, r, c, win=40):
    """barrel name at (r, c) of a flat label image, else the nearest barrel and its distance (um)"""
    ri, ci = int(round(r)), int(round(c))
    if 0 <= ri < lab.shape[0] and 0 <= ci < lab.shape[1] and 0 < lab[ri, ci] < SEPTA:
        return dict(name=BARREL_NAMES[lab[ri, ci] - 1], d_um=0)
    y0, x0 = max(ri - win, 0), max(ci - win, 0)
    sub = lab[y0:ri + win + 1, x0:ci + win + 1]
    ys, xs = np.where((sub > 0) & (sub < SEPTA))
    if not len(ys):
        return dict(name=None, d_um=None)
    d = np.hypot(ys + y0 - r, xs + x0 - c)
    i = int(d.argmin())
    return dict(name=BARREL_NAMES[sub[ys[i], xs[i]] - 1], d_um=int(round(d[i] * PIX)))


def u8(g, v):
    lo, hi = np.percentile(g[v], (1, 99.5))
    return np.where(v, np.clip((g - lo) / max(hi - lo, 1e-9), 0, 1) * 255, 0).astype(np.uint8)


def base_fits(fits):
    """{channel: h dir} of the plain (unsharpened, unseeded) candidates: their depth stacks give the backgrounds and
    the seed images"""
    out = {}
    for vid, d in fits.items():
        m = re.fullmatch(r"ch(\d+)(_lesion)?", vid)
        if m:
            out.setdefault(int(m.group(1)), d)
    return out


def seed_sheets(b, base, out, sharpen):
    """seed images on one tile sheet per channel (and ch0+1) and sharpening amount"""
    slabs = ["mean", "auto"] + [str(o) for o in SLABS]
    images = []
    for a in sharpen:
        per = {}
        for ch, d in base.items():
            offs, S, Vd = stack(f"{d}/debug.npz")
            per[ch] = slabs_of(offs, unsharp(S, Vd, a) if a else S, Vd)
        if 0 in per and 1 in per:
            n = lambda x, v: np.log(np.maximum(x / np.median(x[v]), 1e-3))
            sl = {k: (np.exp(0.5 * (n(*per[0][0][k]) + n(*per[1][0][k]))), per[0][0][k][1] & per[1][0][k][1])
                  for k in per[0][0]}
            oth = None if per[0][1] is None or per[1][1] is None else 0.5 * (per[0][1] + per[1][1])
            per["0+1"] = (sl, oth)
        for ch, (sl, other) in per.items():
            H, W = next(iter(sl.values()))[0].shape
            cid = 99 if ch == "0+1" else ch
            src = f"img/{b}__seed_ch{ch}" + (f"_s{a:g}" if a else "") + ".jpg"
            sh = np.zeros((H * len(MODES), W * len(slabs)), np.uint8)
            for j, s in enumerate(slabs):
                r = render(*sl[s], other)
                for i, mode in enumerate(MODES):
                    if mode in r:
                        g, v = r[mode]
                        sh[i * H:(i + 1) * H, j * W:(j + 1) * W] = np.where(v, g * 255, 0).astype(np.uint8)
                        images.append(dict(src=src, channel=cid, slab=s, mode=mode, sharpen=a, tx=j * W, ty=i * H))
            Image.fromarray(sh).save(f"{out}/{src}", quality=90)
    names = {str(c): f"ch{c}" for c in base}
    names["99"] = "ch0+1"
    return dict(images=images, slabs=slabs, modes=MODES, sharpen=list(sharpen), channel_names=names)


def brain_page(args):
    """Write brains/<ID>.json and the image sheets of one brain; return its manifest entry."""
    b, cfg = args
    hv = cfg.hemispheres[0]
    out = cfg.review_dir
    fits = {vid: f"{d}/h{hv}" for vid, d in pipeline.existing(cfg, b).items()}
    fits = {vid: d for vid, d in fits.items() if os.path.exists(f"{d}/debug.npz")}
    if not fits:
        return None
    base = base_fits(fits)
    D0 = np.load(f"{next(iter(base.values())) if base else next(iter(fits.values()))}/debug.npz")
    cols = D0["cols"]
    H, W = cols.shape
    tiles, sheet = [], []

    def add(key, lab, g):
        tiles.append(dict(key=key, label=lab, tx=len(sheet) * W, ty=0))
        sheet.append(g)

    for ch, d in base.items():  # backgrounds: auto slab of each channel's depth stack, band + clean
        offs, S, Vd = stack(f"{d}/debug.npz")
        r = render(*auto_slab(offs, S, Vd))
        for mode in ("band", "clean"):
            g, v = r[mode]
            add(f"ch{ch}_{mode}", f"ch{ch} · auto slab · {mode}", np.where(v, g * 255, 0).astype(np.uint8))
    trk, F, rel = [], None, None
    tdir = next((d for d in list(base.values()) + list(fits.values()) if os.path.exists(f"{d}/debug3d.npz")), None)
    if tdir:
        try:
            V = np.load(f"{tdir}/debug3d.npz")
            trk = hemisphere_tracks(cfg, b, D0, V, insertions(cfg))
            F, rel = V["v_F"].astype(np.float32), V["v_rel"].astype(np.float32)
        except Exception as e:
            print(b, "tracks failed:", e, flush=True)
    foot = ndimage.binary_dilation(D0["foot"], iterations=20)
    T = {n: dict(name=n, target=t, at={}) for n, t, _, _ in trk}
    variants, outl, union = [], {}, cols > 0
    for vid, d in sorted(fits.items(), key=lambda kv: (kind(kv[0]) != "auto", kv[0])):
        D = np.load(f"{d}/debug.npz")
        m = json.load(open(f"{d}/metrics.json"))
        off = int(D["chosen_offset"])
        p = f"o{off}_"
        val = D[p + "valid"] & ~D[p + "art"] if p + "art" in D.files else D[p + "valid"]
        add(f"fit_{vid}", f"{label(vid)} · its own slab ({off:+d} um)", u8(flatten(D[p + "l4"], D[p + "valid"]), val))
        cn = D["cols_new"]
        union |= cn > 0
        outl[vid] = polys(cn)
        for n, _, _, q in trk:
            x = l4_crossing(q, F, rel, D0["flat_lo"], off, PIX)
            if x is not None and foot[int(np.clip(round(x[0]), 0, H - 1)), int(np.clip(round(x[1]), 0, W - 1))]:
                T[n]["at"][vid] = dict(rc=[round(x[0], 1), round(x[1], 1)], **barrel_at(cn, *x))
                T[n].setdefault("global", barrel_at(cols, *x))
                T[n].setdefault("rc", [round(x[0], 1), round(x[1], 1)])
        variants.append(dict(id=vid, label=label(vid), kind=kind(vid), channel=int(D["img_ch"]) if "img_ch" in D.files else 0,
                             matched=int(m["n_matched"]), contrast=round(float(m["contrast_after"]), 3),
                             loo_um=None if m.get("err_tps_loo_um") is None else round(float(m["err_tps_loo_um"])),
                             err_brainreg_um=None if m.get("err_initial_um") is None else round(float(m["err_initial_um"])),
                             slab_um=off, lesion_mask=bool(m.get("lesion_mask", False)),
                             seed_residual_um=None if m.get("seed_residual_um") is None else round(float(m["seed_residual_um"])),
                             sharpen=m.get("sharpen"), made=os.path.getmtime(f"{d}/metrics.json")))
    tracks = [t for t in T.values() if t["at"]]
    os.makedirs(f"{out}/img", exist_ok=True)
    Image.fromarray(np.concatenate(sheet, 1)).save(f"{out}/img/{b}.jpg", quality=85)
    ks, Ac = D0["ksA"], D0["Ac"]
    detail = dict(brain=b, shape=[H, W], box=[round(float(x), 1) for x in square_box(union)], sheet=f"img/{b}.jpg",
                  tiles=tiles, global_outlines=polys(cols), outlines=outl, tracks=tracks,
                  atlas_centroids={BARREL_NAMES[int(k) - 1]: np.round(Ac[i], 2).tolist() for i, k in enumerate(ks)
                                   if 0 < int(k) < SEPTA})
    if base:
        detail["seed"] = seed_sheets(b, base, out, cfg.sharpen)
    os.makedirs(f"{out}/brains", exist_ok=True)
    json.dump(detail, open(f"{out}/brains/{b}.json.tmp", "w"), separators=(",", ":"))
    os.replace(f"{out}/brains/{b}.json.tmp", f"{out}/brains/{b}.json")
    print(b, len(variants), "fits,", len(tracks), "tracks", flush=True)
    passing = any(v["contrast"] >= pipeline.PASS for v in variants)
    return dict(brain=b, variants=variants, wS1=any(t["target"] == cfg.track_target for t in tracks),
                tracks=[dict(name=t["name"], target=t["target"]) for t in tracks], seed=not passing)


def stale(cfg, b):
    f = f"{cfg.review_dir}/brains/{b}.json"
    if not os.path.exists(f):
        return True
    t = os.path.getmtime(f)
    return any(os.path.getmtime(f"{d}/h{cfg.hemispheres[0]}/metrics.json") > t
               for d in pipeline.existing(cfg, b).values())


def build(cfg, brains, jobs=4, force=False):
    """(Re)build the review page for the brains whose candidates changed."""
    out = cfg.review_dir
    os.makedirs(out, exist_ok=True)
    todo = [b for b in brains if force or stale(cfg, b)]
    if todo:
        with Pool(min(jobs, len(todo))) as p:
            res = [r for r in p.map(brain_page, [(b, cfg) for b in todo]) if r]
    else:
        res = []
    mf = f"{out}/manifest.json"
    old = {r["brain"]: r for r in json.load(open(mf))["brains"]} if os.path.exists(mf) else {}
    old.update({r["brain"]: r for r in res})
    json.dump(dict(barrels=BARREL_NAMES, pix_um=PIX, brains=sorted(old.values(), key=lambda r: r["brain"])),
              open(mf, "w"), indent=0)
    shutil.copyfile(PAGE, f"{out}/index.html")
    print(f"review page: {out} ({len(res)} brains rebuilt, {len(old)} in total)")


# ------------------------------------------------------------------ background worker
class Worker(threading.Thread):
    """Seeded fits requested on the page, and the final export, run while the page is served. Each step is a
    `python -m barrelreg` subprocess, so a failure is logged and leaves the server running."""

    def __init__(self, cfg):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.lock = threading.Lock()
        self.state = dict(busy=None, queue=[], final=None, final_at=None, final_dir=cfg.final_dir)
        self.want_final = threading.Event()
        # a fit left "fitting" by a server that was stopped: fit it again
        self.restart = sorted(b for b, x in pipeline.statuses(cfg).items() if x.get("state") == "fitting")

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def step(self, args, log):
        os.makedirs(os.path.dirname(log), exist_ok=True)
        with open(log, "a") as fh:
            fh.write(f"\n== {datetime.now().isoformat(timespec='seconds')} barrelreg {' '.join(args)}\n")
            fh.flush()
            return subprocess.run([sys.executable, "-m", "barrelreg", "-c", self.cfg.path] + args,
                                  stdout=fh, stderr=subprocess.STDOUT).returncode == 0

    def seeded(self, b):
        cfg, log = self.cfg, f"{self.cfg.review_dir}/logs/{b}_seeded.log"
        print(f"{pipeline.now()} {b}: seeded fit started (log {log})", flush=True)
        asked = pipeline.requests(cfg).get(b, {}).get("at")
        pipeline.set_status(cfg, b, "fitting")
        ok = all(self.step(a, log) for a in (["refit", b], ["report", b], ["review", b, "--no-serve"]))
        pipeline.set_status(cfg, b, "ready" if ok else "failed")
        if pipeline.requests(cfg).get(b, {}).get("at") != asked:  # asked again while fitting: fit the new seeds
            self.restart.append(b)
        print(f"{pipeline.now()} {b}: seeded fit {'ready' if ok else 'FAILED, see ' + log}", flush=True)

    def run(self):
        while True:
            todo = sorted(set(pipeline.pending_seeds(self.cfg)) | set(self.restart))
            self.restart = []
            with self.lock:
                self.state["queue"] = todo
            for b in todo:
                with self.lock:
                    self.state["busy"], self.state["queue"] = b, [x for x in self.state["queue"] if x != b]
                self.seeded(b)
            with self.lock:
                self.state["busy"] = None
            if self.want_final.is_set():
                self.want_final.clear()
                with self.lock:
                    self.state["final"], self.state["busy"] = "running", "final export"
                ok = self.step(["finalize"], f"{self.cfg.review_dir}/logs/final.log")
                with self.lock:
                    self.state.update(final="done" if ok else "failed", busy=None,
                                      final_at=datetime.now().isoformat(timespec="seconds"))
                print(f"{pipeline.now()} final export {'done: ' + self.cfg.final_dir if ok else 'FAILED'}", flush=True)
            time.sleep(3)


# ------------------------------------------------------------------ local server
COLLECTIONS = ("picks", "seeds", "requests", "status")
NAME = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class Handler(SimpleHTTPRequestHandler):
    """Static page + a JSON store: GET api/ping, GET api/<collection> -> {id: doc}, PUT api/<collection>/<id>;
    GET api/server -> the worker's state, POST api/finalize -> final export."""
    worker = None

    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _parts(self):
        p = self.path.split("?")[0].strip("/").split("/")
        return p[1:] if p and p[0] == "api" else None

    def do_GET(self):
        p = self._parts()
        if p is None:
            return super().do_GET()
        if p == ["ping"]:
            return self._json(200, {"ok": True, "worker": self.worker is not None})
        if p == ["server"]:
            return self._json(200, self.worker.snapshot() if self.worker else {})
        if len(p) == 1 and p[0] in COLLECTIONS:
            d = os.path.join(self.directory, "db", p[0])
            out = {}
            for f in sorted(glob.glob(os.path.join(d, "*.json"))):
                with open(f) as fh:
                    out[os.path.basename(f)[:-5]] = json.load(fh)
            return self._json(200, out)
        return self._json(404, {"error": "not found"})

    def do_PUT(self):
        p = self._parts()
        if not p or len(p) != 2 or p[0] not in COLLECTIONS or not NAME.match(p[1]):
            return self._json(400, {"error": "bad path"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            assert isinstance(body, dict)
        except Exception:
            return self._json(400, {"error": "bad JSON"})
        d = os.path.join(self.directory, "db", p[0])
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, p[1] + ".json")
        with open(f + ".tmp", "w") as fh:
            json.dump(body, fh, indent=1)
        os.replace(f + ".tmp", f)
        return self._json(200, {"ok": True})

    def do_POST(self):
        if self._parts() != ["finalize"] or not self.worker:
            return self._json(400, {"error": "bad path"})
        self.worker.want_final.set()
        return self._json(200, {"ok": True})

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve(cfg, port=8000, host="127.0.0.1"):
    worker = Worker(cfg)
    srv = ThreadingHTTPServer((host, port), partial(type("H", (Handler,), dict(worker=worker)),
                                                    directory=os.path.abspath(cfg.review_dir)))
    worker.start()
    host_name = os.uname().nodename if hasattr(os, "uname") else "<this machine>"
    print(f"\nreview page: http://localhost:{port}\n"
          f"  from another computer: ssh -N -L {port}:localhost:{port} {host_name}, then open http://localhost:{port}\n"
          f"decisions and seeds are saved as you click ({cfg.review_dir}/db/); seeded fits run in the background.\n"
          "Keep this running while you review. When every brain is decided, click 'Export final results' on the page.\n"
          "Ctrl+C stops the page (and any fit in progress; it restarts next time).", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
