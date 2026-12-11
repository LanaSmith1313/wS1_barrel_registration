# Troubleshooting

## Fits

| Symptom | Likely cause | Try |
|---|---|---|
| contrast < 0.30 on every candidate | barrel field not found: rotated beyond ±30°, scale off, or hidden | seeded fit |
| fits disagree on the probe barrel by whole rows or arcs; outlines regular but shifted | naming slip of the search (the grid snaps onto the wrong blobs) | flicker the fits on the slab image; seeded fit |
| outlines loose, barrels soft in the slab image | blurred L4 | the `_sharp1` candidates; stronger: `sharpen = [0, 1, 2]`; seed on the sharpened images |
| a hole in the field, outlines pulled into it | lesion | `lesion_mask = true` |
| barrels clearer in one channel | autofluorescence vs another channel | compare the `ch<c>` fits and the per-channel backgrounds |
| `image channel N not available` | the brain has no downsampled file for that channel | none: only the channels a brain has are fitted |
| L4 slab shows fine L2/3 texture, not barrel-sized | slab too shallow | check `l4_offset_um` and `depth_fits`; the `L4spec` seed image shows L4 alone |
| `surface_bridged_frac` > 0.1 | notched or torn surface | check the coronal figure; columns under wide damage start lower |
| a seeded fit drifts off some clicks | matching pulled those barrels to other blobs | add seeds near the drifted ones |

## Verification page

| Symptom | Fix |
|---|---|
| page blank, "brain list did not load" | it was opened as `file://`: open it through the server |
| red message "can't be saved in this view" | open it with `python -m barrelreg -c config.toml review` |
| page unreachable from your computer | the ssh port forward is missing or uses another port ([verification.md](verification.md#opening-the-page)) |
| "new fits" stays after deciding | it compares fit times with the decision time: decide again after the refit |
| a seeded fit shows "fit failed" | read `<work_dir>/review/logs/<brain>_seeded.log` |

## Compute

| Symptom | Fix |
|---|---|
| a candidate failed (`<work_dir>/<brain>/candidates/<name>.log`) | usually out of memory (15–30 GB per fit): lower `jobs` and run the command again; it refits only what is missing |
| the page build runs out of memory | lower `jobs` (each worker loads a candidate's `debug3d.npz`) |
| disk fills up | each candidate keeps debug files (~0.3 GB per hemisphere) for the report and the page; put `work_dir` on a large disk |
