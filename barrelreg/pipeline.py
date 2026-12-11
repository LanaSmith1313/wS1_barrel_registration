"""The end-to-end workflow: candidate fits per brain, automatic choice, seeded refits, and the state of every brain.

Profile "default" (see README):
  candidates  every image channel x every sharpening amount in [fit] sharpen (0 = none), each with the wide search
              + local refinement, L4 slab fitted at -350..+150 um and chosen by barrel contrast, contrast refinement,
              debug dump (needed by the report and the review page); lesion mask if [fit] lesion_mask = true.
              Each candidate is a normal `run` of this package in its own folder,
              <work_dir>/<brain>/candidates/<name>/, with the source repository's layout.
  choice      the reviewer's decision (review page) if there is one, else the passing candidate (contrast_after
              >= 0.3) with the highest contrast over all channels; the chosen fit is copied to <work_dir>/<brain>/
              (the source repository's files and names), and <work_dir>/<brain>/chosen.json says what it is.
  seeded      a seed request from the review page fits the same candidate set again, with the clicked barrels
              replacing the search (seeded_<name>).
Profile "aster": the source repository's fit, one per brain, written directly to <work_dir>/<brain>/.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

PASS = 0.3  # contrast_after below this = failed fit
# settings of every default-profile candidate (the AB / MH settings of 2026-11)
DEFAULT_ENV = dict(BARRELREG_SEARCH="wide", BARRELREG_PICK="contrast", BARRELREG_CONTRAST_REFINE="1", BARRELREG_DEBUG="1",
                   BARRELREG_OFFSETS_RANGE="-400,150",
                   BARRELREG_FIT_OFFSETS=",".join(str(o) for o in range(-350, 151, 50)))
FIT_FILES = ("barrels_corrected_full.tif", "ccf_field_0.tif", "ccf_field_1.tif", "ccf_field_2.tif")
HEMI_FILES = ("metrics.json", "flatcoords.npz", "l4_bottom_patches.csv")


def now():
    return datetime.now().isoformat(timespec="seconds")


def amount_tag(a):
    return f"{a:g}".replace(".", "p")


# ------------------------------------------------------------------ candidates
def candidates(cfg, bid, seeded=False):
    """[(name, env)] of the candidate fits of a brain (default profile)."""
    chans = cfg.channels(cfg.reg_dir(bid))
    if cfg.channels_fit is not None:
        chans = [c for c in chans if c in cfg.channels_fit]
    out = []
    for c in chans:
        for a in cfg.sharpen:
            name = f"ch{c}" + (f"_sharp{amount_tag(a)}" if a else "") + ("_lesion" if cfg.lesion_mask else "")
            env = dict(DEFAULT_ENV, BARRELREG_CH=str(c))
            if a:
                env["BARRELREG_SHARPEN"] = f"{a:g},60"
            if cfg.lesion_mask:
                env["BARRELREG_LESION"] = "1"
            if seeded:
                name = "seeded_" + name
                env["BARRELREG_SEEDS"] = seeds_file(cfg, bid)
            out.append((name, env))
    return out


def cand_dir(cfg, bid, name):
    return f"{cfg.candidates_dir(bid)}/{name}"


def is_done(d, hemispheres):
    return all(os.path.exists(f"{d}/h{h}/metrics.json") for h in hemispheres) and \
        os.path.exists(f"{d}/barrels_corrected_full.tif")


def existing(cfg, bid):
    """{name: dir} of the finished candidate fits of a brain."""
    return {os.path.basename(d): d for d in sorted(glob.glob(f"{cfg.candidates_dir(bid)}/*"))
            if os.path.isdir(d) and is_done(d, cfg.hemispheres)}


def metrics(d, hemispheres):
    return {h: json.load(open(f"{d}/h{h}/metrics.json")) for h in hemispheres
            if os.path.exists(f"{d}/h{h}/metrics.json")}


def score(m):
    """(passes, contrast over every channel) of a fit, averaged over its hemispheres."""
    if not m:
        return (False, -1.0)
    ok = all(x["contrast_after"] >= PASS for x in m.values())
    return (ok, sum(x.get("contrast_both", x["contrast_after"]) for x in m.values()) / len(m))


# ------------------------------------------------------------------ fitting
def run_jobs(cfg, jobs):
    """jobs = [(brain, out_dir or None, env, log)]: `python -m barrelreg run` per job, cfg.jobs at a time."""
    procs = []
    hemi = [] if set(cfg.hemispheres) == {1, 2} else ["--hemisphere", str(cfg.hemispheres[0])]
    for bid, od, env, log in jobs:
        while sum(p.poll() is None for p in procs) >= cfg.jobs:
            time.sleep(5)
        os.makedirs(os.path.dirname(log), exist_ok=True)
        e = dict(os.environ, OMP_NUM_THREADS=str(cfg.threads), **env)
        if od:
            e["BARRELREG_OUT_DIR"] = od
        print(f"{now()} fit {bid} {os.path.basename(od) if od else ''}", flush=True)
        procs.append(subprocess.Popen([sys.executable, "-m", "barrelreg", "-c", cfg.path, "run", bid] + hemi,
                                      stdout=open(log, "w"), stderr=subprocess.STDOUT, env=e))
    for p in procs:
        p.wait()


def fit(cfg, brains, seeded=(), force=False):
    """Fit every missing candidate of the brains (default profile), or the brains themselves (aster). seeded = brains
    to fit again from their seeds."""
    if len(cfg.hemispheres) != 1 and cfg.profile == "default":
        raise SystemExit("profile default: set [fit] hemispheres to one hemisphere, e.g. [1] (left)")
    jobs = []
    for b in brains:
        if cfg.profile == "aster":
            if force or not is_done(cfg.home_dir(b), cfg.hemispheres):
                jobs.append((b, None, {}, f"{cfg.work_dir}/logs/{b}.log"))
            continue
        for name, env in candidates(cfg, b, seeded=b in seeded):
            d = cand_dir(cfg, b, name)
            if force or b in seeded or not is_done(d, cfg.hemispheres):
                jobs.append((b, d, env, f"{d}.log"))
    if jobs:
        run_jobs(cfg, jobs)
    return len(jobs)


# ------------------------------------------------------------------ decisions and the chosen fit
def pick_doc(cfg, bid):
    f = f"{cfg.review_dir}/db/picks/{bid}.json"
    return json.load(open(f)) if os.path.exists(f) else None


def decision_of(p):
    """use_local / use_global / redo of a review-page pick (older docs have no `decision`)."""
    if not p or not p.get("variant"):
        return None
    if p.get("decision"):
        return p["decision"]
    return "use_local" if p["variant"] != "none" else "use_global"


def choose(cfg, bid):
    """Decide which fit is the brain's fit and copy it to <work_dir>/<brain>/. Returns the chosen.json content."""
    home = cfg.home_dir(bid)
    cands = existing(cfg, bid)
    if not cands:
        return None
    p = pick_doc(cfg, bid)
    dec = decision_of(p)
    if dec == "use_local" and p["variant"] in cands:
        name, source = p["variant"], "review"
    else:
        name = max(cands, key=lambda n: score(metrics(cands[n], cfg.hemispheres)))
        source = "auto"
    ch = dict(brain=bid, candidate=name, source=source, decision=dec or "undecided",
              note=(p or {}).get("note", ""), decided_at=(p or {}).get("at", ""), chosen_at=now(),
              passes=score(metrics(cands[name], cfg.hemispheres))[0], candidates=sorted(cands))
    cf = f"{home}/chosen.json"
    if os.path.exists(cf):  # unchanged choice of an unchanged fit: nothing to copy
        old = json.load(open(cf))
        if (old.get("candidate"), old.get("decision")) == (name, ch["decision"]) and \
                os.path.getmtime(f"{cands[name]}/barrels_corrected_full.tif") <= os.path.getmtime(cf):
            return old
    promote(cfg, bid, cands[name] if ch["decision"] != "use_global" else None)
    json.dump(ch, open(f"{home}/chosen.json", "w"), indent=1)
    return ch


def promote(cfg, bid, src):
    """Copy a candidate's fit to <work_dir>/<brain>/ (src None: remove it, the brain keeps the global registration)."""
    home = cfg.home_dir(bid)
    for f in FIT_FILES + (f"{bid}_coronal.png",):
        if os.path.exists(f"{home}/{f}"):
            os.remove(f"{home}/{f}")
    for h in cfg.hemispheres:
        if os.path.isdir(f"{home}/h{h}"):
            shutil.rmtree(f"{home}/h{h}")
    if src is None:
        return
    for f in FIT_FILES + (f"{bid}_coronal.png",):
        if os.path.exists(f"{src}/{f}"):
            shutil.copyfile(f"{src}/{f}", f"{home}/{f}")
    for h in cfg.hemispheres:
        os.makedirs(f"{home}/h{h}", exist_ok=True)
        for f in HEMI_FILES + (f"{bid}_h{h}_flat_fit.png",):
            if os.path.exists(f"{src}/h{h}/{f}"):
                shutil.copyfile(f"{src}/h{h}/{f}", f"{home}/h{h}/{f}")


# ------------------------------------------------------------------ seed requests
def seeds_file(cfg, bid):
    return f"{cfg.home_dir(bid)}/seeds.json"


def _docs(col):
    def read(cfg):
        out = {}
        for f in glob.glob(f"{cfg.review_dir}/db/{col}/*.json"):
            out[os.path.basename(f)[:-5]] = json.load(open(f))
        return out
    return read


requests, seeds, statuses = _docs("requests"), _docs("seeds"), _docs("status")


def pending_seeds(cfg):
    """Brains with a seed request from the review page that is newer than its last refit."""
    rq, sd, st = requests(cfg), seeds(cfg), statuses(cfg)
    return sorted(b for b, r in rq.items() if r.get("kind", "seeded") == "seeded" and b in sd
                  and (b not in st or st[b].get("at", "") < r.get("at", "")))


def set_status(cfg, bid, state):
    d = f"{cfg.review_dir}/db/status"
    os.makedirs(d, exist_ok=True)
    json.dump(dict(brain=bid, state=state, at=datetime.utcnow().isoformat() + "Z"), open(f"{d}/{bid}.json", "w"))


def refit(cfg, brains=None):
    """Seeded fits for every pending seed request (or the given brains that have seeds)."""
    todo = pending_seeds(cfg) if brains is None else [b for b in brains if b in seeds(cfg)]
    if not todo:
        print("no seed requests")
        return []
    sd = seeds(cfg)
    for b in todo:
        keep = ("points_flat_rc", "image_channel", "image_slab", "image_mode", "image_sharpen", "at")
        json.dump({b: {k: sd[b][k] for k in keep if k in sd[b]}}, open(seeds_file(cfg, b), "w"), indent=1)
        set_status(cfg, b, "fitting")
    fit(cfg, todo, seeded=set(todo))
    for b in todo:
        set_status(cfg, b, "ready")
    return todo


# ------------------------------------------------------------------ state
def state(cfg, bid):
    """fit / review / done for one brain (default profile)."""
    cands = existing(cfg, bid)
    want = [n for n, _ in candidates(cfg, bid)]
    if any(n not in cands for n in want):
        return "fit"
    return "done" if decision_of(pick_doc(cfg, bid)) in ("use_local", "use_global") else "review"
