"""Final export (default profile): the reviewed decision of every brain.

<work_dir>/<brain>/registration_info.json   decision (use_local + the fit, or use_global), metrics, review note
<work_dir>/final/final_registration_table.csv   one row per brain
<work_dir>/final/anatomy_export.csv          where each mouse's fit was copied ([export] anatomy_glob)

Anatomy folders (optional, [export] anatomy_glob, e.g. "{data_root}/{mouse}/{mouse}_*/Anatomy"): one brain per mouse
(several brains of one mouse: a use_local brain, then the one with the most probe tracks, then the highest contrast)
is copied to <anatomy folder>/<anatomy_subdir>/ of every session: the barrel volume, the CCF fields, barrel_index.csv,
metrics.json, the report and paper figures, registration_info.json and a README.
"""
import glob
import json
import os
import re
import shutil
from datetime import date

import pandas as pd

from . import pipeline

README = """wS1 barrel registration (barrelreg, profile default), reviewed fit.

registration_info.json: brain, decision, chosen fit (candidate), fit metrics, review note.
decision use_local:
  barrels_corrected_full.tif  uint8 barrel index per voxel, brainreg downsampled sample space (same grid as the
                              brainreg downsampled channels); names in barrel_index.csv
  ccf_field_{0,1,2}.tif       corrected Allen CCF position (mm) of each sample voxel, brainreg deformation-field
                              convention (10 um CCF voxel = value * 100); NaN outside the barrel-field columns
  metrics.json                fit quality (contrast_after >= 0.3 pass; err_tps_loo_um; n_matched; l4_offset_um)
  *_report.pdf, *_paper_figure.*  the brain's report and one figure per probe track
decision use_global: the local fit was rejected by eye; use the global brainreg registration for this mouse.
"""


def mouse_of(cfg, brain):
    m = re.match(cfg.mouse_regex, brain)
    return m.group(1) if m else brain


def info(cfg, bid):
    """registration_info of a decided brain, None if it has no decision yet."""
    p = pipeline.pick_doc(cfg, bid)
    dec = pipeline.decision_of(p)
    if dec not in ("use_local", "use_global"):
        return None
    ch = pipeline.choose(cfg, bid) or {}
    hv = cfg.hemispheres[0]
    out = dict(brain=bid, mouse_id=mouse_of(cfg, bid), hemisphere=hv, decision=dec, candidate=ch.get("candidate") if dec == "use_local" else None,
               note=(p or {}).get("note", ""), decided_at=(p or {}).get("at", ""), exported=date.today().isoformat())
    if dec == "use_local":
        m = json.load(open(f"{cfg.home_dir(bid)}/h{hv}/metrics.json"))
        out.update({k: m.get(k) for k in ("contrast_after", "contrast_both", "n_matched", "err_tps_loo_um",
                                          "err_initial_um", "l4_offset_um", "naming_ambiguous", "ccf_label_agreement",
                                          "image_channel", "sharpen", "seeded", "lesion_mask")})
    return out


def n_tracks(cfg, bid):
    return len(glob.glob(f"{cfg.reg_dir(bid)}/{cfg.tracks_glob}", recursive=True))


def finalize(cfg, brains):
    """Write registration_info.json per decided brain, the final table and the Anatomy copies."""
    os.makedirs(cfg.final_dir, exist_ok=True)
    infos, undecided = {}, []
    for b in brains:
        i = info(cfg, b)
        if i is None:
            undecided.append(b)
            continue
        json.dump(i, open(f"{cfg.home_dir(b)}/registration_info.json", "w"), indent=1, default=str)
        infos[b] = i
    pd.DataFrame(infos.values()).to_csv(f"{cfg.final_dir}/final_registration_table.csv", index=False)
    open(f"{cfg.final_dir}/README.txt", "w").write(README)
    print(f"final: {len(infos)} brains decided" + (f", {len(undecided)} undecided: {' '.join(undecided)}"
                                                   if undecided else ""))
    if not cfg.anatomy_glob:
        return infos
    rows = []
    by_mouse = {}
    for b, i in infos.items():
        by_mouse.setdefault(i["mouse_id"], []).append(i)
    for mouse, cand in sorted(by_mouse.items()):
        loc = [c for c in cand if c["decision"] == "use_local"]
        chosen = max(loc, key=lambda c: (n_tracks(cfg, c["brain"]), c["contrast_after"])) if loc else cand[0]
        others = ";".join(c["brain"] for c in cand if c is not chosen)
        home = cfg.home_dir(chosen["brain"])
        hv = cfg.hemispheres[0]
        files = []
        if chosen["decision"] == "use_local":
            files = [f"{home}/{f}" for f in pipeline.FIT_FILES] + [f"{cfg.work_dir}/barrel_index.csv"] + \
                    [f"{home}/h{hv}/{f}" for f in ("metrics.json", "l4_bottom_patches.csv")] + \
                    sorted(glob.glob(f"{cfg.report_dir(chosen['brain'])}/*"))
        targets = sorted(glob.glob(cfg.anatomy_glob.format(data_root=cfg.data_root, mouse=mouse)))
        for an in targets:
            td = f"{an}/{cfg.anatomy_subdir}"
            os.makedirs(td, exist_ok=True)
            for f in os.listdir(td):  # an earlier export of this mouse
                if os.path.isfile(f"{td}/{f}"):
                    os.remove(f"{td}/{f}")
            for f in files:
                if os.path.exists(f):
                    shutil.copyfile(f, f"{td}/{os.path.basename(f)}")
            json.dump(dict(chosen, other_brains=others, project_dir=home), open(f"{td}/registration_info.json", "w"),
                      indent=1, default=str)
            open(f"{td}/README.txt", "w").write(README)
            rows.append(dict(mouse_id=mouse, brain=chosen["brain"], decision=chosen["decision"], other_brains=others,
                             target=td))
        if not targets:
            rows.append(dict(mouse_id=mouse, brain=chosen["brain"], decision=chosen["decision"], other_brains=others,
                             target="NO ANATOMY FOLDER"))
    t = pd.DataFrame(rows)
    t.to_csv(f"{cfg.final_dir}/anatomy_export.csv", index=False)
    print(f"anatomy: {t.mouse_id.nunique()} mice, {(t.target != 'NO ANATOMY FOLDER').sum()} session folders"
          + (f"; no Anatomy folder: {' '.join(t.mouse_id[t.target == 'NO ANATOMY FOLDER'])}"
             if (t.target == "NO ANATOMY FOLDER").any() else ""))
    return infos
