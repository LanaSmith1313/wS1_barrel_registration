# Changelog

Changes in this fork ([abisi/wS1_barrel_registration](https://github.com/abisi/wS1_barrel_registration)) relative to
the source repository [LanaSmith1313/wS1_barrel_registration](https://github.com/LanaSmith1313/wS1_barrel_registration)
(fork point `9f5cbc4`, 2026-11-05). Each change has its reason. The commit history has the details.

## Profiles

`[fit] profile` in `config.toml` chooses how brains are fitted. The core method is the same in both: own flatmap,
L4 slab, barrel search, point matching, thin-plate spline, barrel columns, CCF.

| | `aster` | `default` |
|---|---|---|
| Purpose | reproduce results of the source repository | the reviewed workflow developed on the AB / MH brains (2026-11) |
| Fits per brain | 1 | 1 per image channel × sharpening amount (4 with ch0, ch1 and `sharpen = [0, 1]`) |
| Search | ±20°, scale 0.7–1.4, shift ±600 µm, 5 candidates | ±30°, scale 0.6–1.5, shift ±800 µm, 8 candidates, each refined on a fine local grid |
| L4 depth | contrast and pattern picks, most matched barrels wins | −350…+150 µm every 50 µm, highest barrel contrast wins |
| Image channel | ch0 | every channel present, one fit each |
| Sharpening | no | with and without (unsharp mask, σ 60 µm) |
| Contrast refinement | no | yes |
| Lesion mask | no | optional (`lesion_mask`, off by default) |
| Hemispheres | both | one (`hemispheres = [1]`) |
| After fitting | summary, export | report, review page, seeded refits, final export |
| Output folder | `<work_dir>/<brain>/` | `<work_dir>/<brain>/` = the chosen fit (same files), plus `candidates/`, `report/` |

`aster` gives the source repository's fit. Differences that do not change the fit:

- every fit is also scored on every other image channel (extra fields in `metrics.json`);
- input volumes are opened read-only (the source opened brainreg files writable);
- a degenerate point match at an extreme depth skips that depth instead of stopping the hemisphere;
- a brain without the requested channel stops with a clear error.

## Method changes (profile `default`)

Why: Lana's settings fitted 39 of 62 left hemispheres of the AB / MH brains. With the changes below, 85 of 101
brains ended up with a local fit accepted by eye (2026-11-22).

| Change | Why |
|---|---|
| Wide search with local refinement | Many failed fits had their best placement at the edge of the source's search grid (rotation −20°, scale 0.9): the right placement lay outside it. |
| L4 slab fitted at 11 depths, chosen by barrel contrast | The slab was sometimes taken where the barrels are faint (MH032, MH036, MH037). Choosing by most matched barrels instead broke AB119; contrast did not. |
| Every image channel, one fit each, scored on all | In some brains the barrels are clearer in ch1 (AB093, AB124). |
| Sharpening as a candidate | Blurred L4 images: on MH015, 29 vs 24 matched barrels, lower warp error, better by eye. |
| Contrast refinement | Moves the matched fit onto the brightest barrel pattern; kept only when contrast gains > 0.02. |
| Lesion mask (option) | Stops damaged tissue from being taken for barrels. Off by default: it changes nothing in intact brains and lowers contrast comparability. |
| Seeded fit | When the automatic search fails (AB145 and MH008 needed about −42° rotation), clicked barrel centres replace the search: the similarity transform through the clicks starts the matching. Seeded fits beat the automatic ones on all 7 seeded brains. |
| Debug dump of every step | Needed by the report and the review page (about 0.3 GB per candidate). |

## Workflow and outputs

| Change | Why |
|---|---|
| One command, end to end (`python -m barrelreg -c config.toml`), rerun until done | Replaces about 12 script calls over 5 folders (BASE, RUN, REDO, PAGE, FINAL). Each run does what is due: fit, seeded refits, choice, reports, review page, final export. |
| Single steps as subcommands: `fit`, `refit`, `report`, `review`, `finalize` | Rerun one step without the rest. |
| Layout `<work_dir>/<brain>/` with the source's file names; candidates in `candidates/<name>/` | Code written for the source repository reads the chosen fit unchanged. (The fork's earlier `<brain>/results/` layout is gone.) |
| `chosen.json` per brain | Says which candidate is the brain's fit and whether it was chosen by review or automatically. |
| Automatic choice: passing candidate with the highest contrast over all channels | A sensible fit before review. The review always overrides it. |
| Report: one PDF per brain, candidates page + one paper figure per probe track | Replaces the 11-page step-by-step report and separate figure scripts. |
| Review page in the package (`review`), served locally | Compare fits, decide, seed any brain. Saves to `<work_dir>/review/db/`. No claude.ai or agent needed. |
| Seed requests read straight from the review page | Replaces `db_to_files.py` + seed JSON batches + `run_variants.sh seeded`. |
| Final export (`finalize`): `registration_info.json` per brain, final table, Anatomy folders | Replaces `db_to_files.py` + `export_user_picks.py` + `export_pick_figures.py`. Anatomy paths and the mouse id are set in `[export]`. |
| Settings in `config.toml` (`[fit]`, `[tracks]`, `[export]`) | Replaces the `BARRELREG_*` environment variables for normal use (they remain, set by the pipeline per candidate). |

## Removed

The `scripts/` folder (about 25 scripts and `run_variants.sh`). Kept parts moved into the package; the rest was for
developing and comparing settings and is in the git history (last version: commit `f0a8de4`).

| Removed | Now |
|---|---|
| `run_variants.sh`, `build_final.py`, `lesion_fraction.py`, `accept_fit.py` | `fit` (candidates, automatic choice), review page decisions |
| `review_gui.py`, `review_gui.html`, `review_server.py`, `seed_images.py`, `db_to_files.py` | `review` (`barrelreg/review.py`, `barrelreg/data/review.html`) |
| `brain_report.py`, `paper_figure.py`, `export_pick_figures.py` | `report` (`barrelreg/report.py`; drawing helpers in `viz.py`, tracks in `tracks.py`) |
| `export_user_picks.py` | `finalize` (`barrelreg/final.py`) |
| `click_agreement.py` | the review page shows each fit next to the clicks; seed residual in `metrics.json` |
| `compare_runs.py`, `compare_figures.py`, `compare_outputs.py`, `rescue_report.py`, `edge_check.py`, `slab_gallery.py`, `variant_gallery.py`, `explain_d2.py`, `migrate_layout.sh`, `make_wiki_screenshots.py` | development and documentation tools, not part of the workflow |
| `map_units_compare.py`, `map_channels_example.py` | analyses of the SSL project, moved there |

## Documentation

README: the workflow, from installation to final export. Wiki: methods, metrics, review page.

## AB / MH dataset (2026-11)

101 brains, left hemisphere, fitted with the settings of profile `default` before it existed (`run_variants.sh`,
then sharpened and seeded refits), the final fit chosen per brain by eye on the review page: 85 local fits, 16 global.
Results in `combined_results_ks4/ws1-barrel-registration/D2_final_user_picked/` (earlier layout).
