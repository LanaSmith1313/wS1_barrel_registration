# wS1 barrel registration

Fits the whisker barrel map onto the barrels visible in each cleared light-sheet brain, after a whole-brain brainreg
registration. A whole-brain registration places the cortex well but misplaces individual barrels by half a barrel to
1.5 barrels; this package finds the barrels in the brain's own L4 image and moves the atlas barrels onto them.

For every brain you get:

- **named barrel columns** (A1 … E8, Alpha–Delta) for every voxel of the barrel field, on brainreg's sample-space grid;
- **Allen CCF coordinates** for every voxel in and around the barrel field, stored like brainreg's deformation fields;
- a **report** per brain (all fits, metrics, one figure per probe track) and a **review page** to check and correct
  the fits by eye.

This is a fork of [LanaSmith1313/wS1_barrel_registration](https://github.com/LanaSmith1313/wS1_barrel_registration).
What changed and why: [CHANGELOG.md](CHANGELOG.md). Methods and metrics: the
[wiki](https://github.com/abisi/wS1_barrel_registration/wiki).

## Workflow

```
select brains → fit (automatic) → report → review on the page ⇄ seeded refit → final export
```

One command runs it end to end. Run it again after each review session; it picks up where it stopped.

```bash
python -m barrelreg -c config.toml                 # every brain in the brain table
python -m barrelreg -c config.toml AB147 AB151     # or some brains
```

Each run, per brain: fit the missing candidate fits → run the seeded fits requested on the review page → choose the
brain's fit → write the report → summary → if brains are left to decide, open the review page (until Ctrl+C);
once every brain is decided, write the final export.

## 1. Install and configure (once)

```bash
pip install .
cp config.example.toml config.toml     # edit the paths (comments in the file)
python -m barrelreg -c config.toml convert-flatmap    # ~5 min, ~10 GB RAM
python -m barrelreg -c config.toml build-template     # ~2 min
```

Inputs:

| What | Where |
|---|---|
| brainreg output per brain | `registered_atlas.tiff`, `registered_hemispheres.tiff`, `deformation_field_{0,1,2}.tiff`, downsampled image channels (ch0 = autofluorescence, plus any others such as ch1), at 10 or 20 µm, any atlas with Allen region IDs |
| brain table (`registration_params`) | csv, one row per brain: `brain` + the columns used in `dir_pattern` to find its brainreg folder |
| atlases | `allen_mouse_bluebrain_barrels_10um` (brainglobe), Blue Brain `flatmap_float.nrrd` |
| probe tracks (optional) | brainglobe segmentation below each brainreg folder (`segmentation/sample_space/tracks/*.points`); optional probe table (`mouse_name, probe_id, target_area`) to mark the wS1 tracks |

Settings that matter (`[fit]` in `config.toml`):

| Setting | Default | Meaning |
|---|---|---|
| `profile` | `"default"` | `"default"`: the workflow below. `"aster"`: the source repository's fit, unchanged (one fit per brain, no review) |
| `hemispheres` | `[1]` | 1 = left, 2 = right (brainglobe). The default profile fits one hemisphere |
| `sharpen` | `[0, 1]` | fits with and without sharpening (unsharp mask, 60 µm) |
| `lesion_mask` | `false` | mask large lesions; turn on for damaged brains |
| `jobs`, `threads` | 4, 4 | fits in parallel (15–30 GB RAM each) |

## 2. Fit

Every brain gets four **candidate fits**: each image channel (ch0, ch1), with and without sharpening. Each candidate:
wide search of the barrel pattern (rotation ±30°, scale 0.6–1.5, shift ±800 µm) with local refinement, L4 slab fitted
every 50 µm from −350 to +150 µm around the image's L4 bottom with the depth of best barrel contrast kept, point
matching, thin-plate-spline warp, contrast refinement. About 1 hour per candidate (one core, 15–30 GB RAM), so a
brain's four candidates take about an hour when they run in parallel; a seeded fit takes about 10 minutes.

The brain's fit is chosen automatically (the passing candidate with the highest barrel contrast over all channels)
until you decide on the review page.

## 3. Report

`<work_dir>/<brain>/report/<brain>_report.pdf`:

- **page 1**: every candidate on its own L4 slab next to the global (brainreg) barrels, with its metrics and the
  barrel each probe track lands in; the chosen fit is framed;
- **one page per probe track** in the barrel field: the paper figure (flat L4 global vs refined with the probe dye,
  coronal slice at the track, barrel along the probe by depth), also saved as
  `<brain>_h1_<track>_paper_figure.{png,pdf,svg}`.

## 4. Review (the key step)

The command ends by serving the review page: open **http://localhost:8000** (on a remote machine first
`ssh -L 8000:localhost:8000 <server>`). To open it without fitting: `python -m barrelreg -c config.toml review`.

For each brain, the **Compare** tab shows the candidate fits on the brain's own L4 image (overlay, or flicker with
`f`; both channels; global barrels dashed; probe tracks as rings, red = wS1) and a table of metrics. Judge by eye:
rows and arcs on the tissue barrels, straddlers in place, fits agreeing on the probe barrel. A fit shifted by a whole
row can still score well, so no metric decides alone. Then:

- **Use A**: this fit is right.
- **Global is better**: no fit beats the global registration; the brain keeps the brainreg labels.
- **Redo** + **Seed this brain**: no fit is right, or one could be better.

**Seeding** (Seed tab): click the centre of each barrel the page asks for (5–15, spread over the field; skip any you
cannot see). Change the image version, channel, depth and sharpening until the barrels are clear. Your clicks are
ground truth. With at least 3 clicks the page previews the atlas placed on them (green). **Save and request fit**
stores the clicks and the request. Then Ctrl+C and run the command again: it fits the seeded
brain (the clicks replace the automatic search, four candidates again) and reopens the page with the new fits under
**To decide**.

Decisions, seeds and requests are saved in `<work_dir>/review/db/`.

## 5. Final export

When every brain has a decision (use a fit or global), the command writes:

- `<work_dir>/<brain>/registration_info.json`: the decision, the fit and its metrics;
- `<work_dir>/final/final_registration_table.csv`: one row per brain;
- with `[export] anatomy_glob`: each mouse's fit, report and info copied to every session's Anatomy folder
  (`<session>/Anatomy/wS1_barrel_registration/`), listed in `final/anatomy_export.csv`.

## Outputs

```
<work_dir>/
  template.npz, barrel_index.csv        atlas template; barrel names (index -> A1 ... Delta)
  summary.csv, contact_sheet_D2.png     every brain's chosen fit
  <brain>/                              the chosen fit, same files as the source repository:
    barrels_corrected_full.tif            uint8 barrel index per voxel (sample space)
    ccf_field_{0,1,2}.tif                 corrected CCF position (mm, brainreg deformation-field convention); NaN outside
    <brain>_coronal.png
    h1/metrics.json, flatcoords.npz, l4_bottom_patches.csv, <brain>_h1_flat_fit.png
    chosen.json                           which candidate, chosen by review or automatically
    registration_info.json                after the final export
    candidates/<name>/                    every candidate fit (same layout, plus h1/debug*.npz), <name>.log
    report/                               report PDF, paper figures
  review/                               the review page and its decisions (db/)
  final/                                final table, Anatomy export table
```

Fit quality (`metrics.json`): `contrast_after` < 0.3 = failed fit (good fits ≥ 0.6); `n_matched` and
`err_tps_loo_um` (leave-one-out warp error) say how well the warp is constrained. All fields:
[Metrics](https://github.com/abisi/wS1_barrel_registration/wiki/Metrics).

## Single steps

`python -m barrelreg -c config.toml <step> [brains]`, in workflow order: `fit` (`--force` refits), `refit` (seeded fits
for pending requests), `report`, `review` (`--no-serve` builds only), `finalize`, `summarize`. From the source
repository: `convert-flatmap`, `build-template`, `run` (one fit with the settings in the environment), `export`
(overview figures, cells → CCF).

## Profile `aster`

`profile = "aster"` reproduces the source repository: one fit per brain with its settings (search ±20°, scale
0.7–1.4, shift ±600 µm; two L4 depths, most matched barrels wins; ch0; no sharpening, refinement or review), written
to `<work_dir>/<brain>/`, then summary and export. Use it to reproduce results made with the source repository.
