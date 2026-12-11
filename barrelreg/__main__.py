"""Command line:  python -m barrelreg -c config.toml [step] [brains ...]

No step: the whole workflow, end to end; it picks up where it stopped.
  profile default   fit the missing candidates -> choose each brain's fit -> reports -> summary -> review page, served
                    until Ctrl+C: seeded fits requested there run in the background, and the page's "Export final
                    results" button writes the final table (also done here when every brain is already decided)
  profile aster     the source repository's workflow: fit -> summary -> overview figures (+ cells -> CCF)

Single steps (same order):
  convert-flatmap   flatmap_float.nrrd -> cropped .npy in work_dir   (only to rebuild the template shipped in
  build-template    2D barrel template -> work_dir/template.npz       barrelreg/data/; the work_dir one is then used)
  fit               fit the brains: candidates (default) or one fit per brain (aster); --force refits
  refit             default: seeded fits for the seed requests saved on the review page (or the given brains)
  report            default: per-brain report PDF and paper figures
  review            default: build the review page and serve it (http://localhost:8000)
  finalize          default: registration_info.json per decided brain, final table, Anatomy folders
  summarize         summary.csv + contact sheet over the brains' (chosen) fits
  export            overview figure, cells -> CCF, optional copy (--copy)
  run               one fit of one brain with the settings in the environment (BARRELREG_*); used by fit
"""
import argparse
import os
import sys

from .config import Config

STEPS = ["auto", "convert-flatmap", "build-template", "fit", "refit", "report", "review", "finalize", "summarize",
         "export", "run"]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog="barrelreg", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--config", default="config.toml")
    ap.add_argument("step", nargs="?", default="auto", help=" | ".join(STEPS))
    ap.add_argument("brains", nargs="*", help="brain IDs (default: all in registration_params)")
    ap.add_argument("-j", "--jobs", type=int, help="fit / run: fits in parallel, one process each (default: [fit] jobs)")
    ap.add_argument("--threads", type=int, help="OMP threads per fit (default: [fit] threads)")
    ap.add_argument("--hemisphere", type=int, choices=[1, 2], help="run: only this hemisphere (1 left, 2 right)")
    ap.add_argument("--force", action="store_true", help="fit / report / review: redo what already exists")
    ap.add_argument("--port", type=int, default=8000, help="review: port of the local server")
    ap.add_argument("--no-serve", action="store_true", help="auto / review: build the page without serving it")
    ap.add_argument("--no-cells", action="store_true", help="export: figures only, no cell table")
    ap.add_argument("--copy", action="store_true", help="export: also copy results to paths.export_dir")
    a = ap.parse_args(argv)
    if a.step not in STEPS:  # `python -m barrelreg -c config.toml AB147 AB151`: brains only, workflow end to end
        a.brains, a.step = [a.step] + a.brains, "auto"
    cfg = Config(a.config)
    cfg.jobs, cfg.threads = a.jobs or cfg.jobs, a.threads or cfg.threads
    os.makedirs(cfg.work_dir, exist_ok=True)
    ids = a.brains or list(cfg.params.index)
    if a.step in ("auto", "fit", "refit", "run"):
        cfg.ensure_template()
    default = cfg.profile == "default"

    if a.step == "convert-flatmap":
        from .flatmap import convert_flatmap
        convert_flatmap(cfg.flatmap_nrrd, cfg.annotation, cfg.flatmap_crop, cfg.flatmap_crop_lo)
    elif a.step == "build-template":
        from .template import build
        build(cfg)
    elif a.step == "run" and a.jobs and a.jobs > 1:  # one process per brain, a.jobs at a time
        from .pipeline import run_jobs
        run_jobs(cfg, [(b, None, {}, f"{cfg.work_dir}/logs/{b}.log") for b in ids])
        print(f"done; logs in {cfg.work_dir}/logs/")
    elif a.step == "run":
        from .register import run
        for b in ids:
            try:
                run(cfg, b, (a.hemisphere,) if a.hemisphere else cfg.hemispheres)
            except Exception as e:  # keep going over brains
                import traceback
                traceback.print_exc()
                print(f"{b}: FAILED {e}", flush=True)
    elif a.step == "fit":
        from .pipeline import choose, fit
        n = fit(cfg, ids, force=a.force)
        print(f"{n} fits run")
        if default:
            for b in ids:
                choose(cfg, b)
    elif a.step == "refit":
        need_default(cfg, a.step)
        from .pipeline import choose, refit
        for b in refit(cfg, a.brains or None):
            choose(cfg, b)
    elif a.step == "report":
        need_default(cfg, a.step)
        from .report import report, stale
        for b in ids:
            if a.force or stale(cfg, b):
                report(cfg, b)
    elif a.step == "review":
        need_default(cfg, a.step)
        from .review import build, serve
        build(cfg, ids, jobs=cfg.jobs, force=a.force)
        if not a.no_serve:
            serve(cfg, a.port)
    elif a.step == "finalize":
        need_default(cfg, a.step)
        from .final import finalize
        finalize(cfg, ids)
    elif a.step == "summarize":
        from .summarize import summarize
        summarize(cfg, ids)
    elif a.step == "export":
        export(cfg, ids, a)
    elif a.step == "auto":
        auto(cfg, ids, a)


def need_default(cfg, step):
    if cfg.profile != "default":
        raise SystemExit(f"{step}: only with profile = \"default\" (this config: {cfg.profile})")


def export(cfg, ids, a):
    from .export import combine, export as export_brain
    summs = []
    for b in ids:
        try:
            summs.append(export_brain(cfg, b, do_cells=not a.no_cells, copy_to=cfg.export_dir if a.copy else None))
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"{b}: FAILED {e}", flush=True)
    if not a.no_cells:
        combine(cfg, ids, summs)


def auto(cfg, ids, a):
    """The workflow end to end; each run picks up where the last one stopped."""
    from .pipeline import choose, fit, refit, state
    from .summarize import summarize
    cfg.ensure_template()
    print(f"== profile {cfg.profile}, {len(ids)} brains, work_dir {cfg.work_dir}", flush=True)
    if cfg.profile == "aster":
        print("== fit", flush=True)
        fit(cfg, ids)
        print("== summary", flush=True)
        summarize(cfg, ids)
        done = [b for b in ids if os.path.exists(f"{cfg.home_dir(b)}/barrels_corrected_full.tif")]
        has = lambda b: bool(cfg.cells_dir) and any(os.path.exists(f"{cfg.cells_dir}/{b}/{f}")
                                                    for f in ("downsampled.points", "ch1.csv"))
        cells = [] if a.no_cells else [b for b in done if has(b)]
        no_cells = [b for b in done if b not in cells]
        for todo, nc, what in ((cells, False, "with cells"), (no_cells, True, "no cells")):
            if todo:
                print(f"== export, {what}: {' '.join(todo)}", flush=True)
                a.no_cells = nc
                export(cfg, todo, a)
        return
    from .final import finalize
    from .report import report, stale
    from .review import build, serve
    print("== fit (missing candidates)", flush=True)
    print(f"{fit(cfg, ids)} fits run", flush=True)
    print("== seeded refits (requests from the review page)", flush=True)
    refit(cfg)
    print("== choose", flush=True)
    for b in ids:
        choose(cfg, b)
    print("== reports", flush=True)
    for b in ids:
        if stale(cfg, b):
            try:
                report(cfg, b)
            except Exception as e:
                print(f"{b}: report FAILED {e}", flush=True)
    print("== summary", flush=True)
    summarize(cfg, [b for b in ids if os.path.exists(f"{cfg.home_dir(b)}/barrels_corrected_full.tif")])
    st = {b: state(cfg, b) for b in ids}
    left = [b for b, s in st.items() if s != "done"]
    if not left:
        print("== every brain is decided: final export", flush=True)
        finalize(cfg, ids)
        print("done.")
        return
    print(f"== review: {len(left)} of {len(ids)} brains to decide", flush=True)
    build(cfg, ids, jobs=cfg.jobs)
    if not a.no_serve:
        serve(cfg, a.port)


if __name__ == "__main__":
    main()
