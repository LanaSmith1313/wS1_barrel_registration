# Outputs

## Work folder

```
<work_dir>/
  summary.csv, contact_sheet.png        every brain's chosen fit, one row per hemisphere
  <brain>/                              the chosen fit
    barrels_corrected_full.tif, ccf_field_{0,1,2}.tif, <brain>_coronal.png
    h1/metrics.json, flatcoords.npz, l4_bottom_patches.csv, <brain>_h1_flat_fit.png
    chosen.json                         which candidate, chosen on the page or automatically
    seeds.json                          the clicked seeds of a seeded brain
    registration_info.json              after the final export
    candidates/<name>/, <name>.log      every candidate fit (same layout, plus h1/debug*.npz)
    report/<brain>_report.pdf           report and probe-track figures
  review/                               verification page; decisions in review/db/, seeded-fit logs in review/logs/
  final/                                final table, Anatomy export table, README.txt
```

With profile `aster` there are no candidates, report, page or final folder: the fit is written directly to
`<work_dir>/<brain>/`, plus `summary.csv`, `contact_sheet.png`, an overview figure per brain
(`<brain>_overview.png`) and the cell tables.

## Files of one fit

All volumes are on the grid of the brainreg downsampled image (sample space), the same grid as brainreg's
`registered_atlas.tiff`.

**`barrels_corrected_full.tif`** (uint8): the atlas barrel of each voxel. Values 1–33 are the barrels in the order of
`barrel_index.csv` (1–29 = A1 … E8, 30–33 = Alpha, Beta, Delta, Gamma); 0 is outside the barrel columns (septa and the
rest of the brain). A barrel column runs through all layers, so every layer of a barrel carries the barrel's index.

**`ccf_field_{0,1,2}.tif`** (float32): the corrected Allen CCF position of every voxel in mm, in brainreg's convention
for the 10 µm atlas (CCF voxel = value × 100). NaN outside the barrel field; there they can replace brainreg's
`deformation_field_*.tiff`.

**`h1/`, `h2/`** (per hemisphere, 1 = left, 2 = right):

| File | Content |
|---|---|
| `metrics.json` | fit quality and settings ([metrics.md](metrics.md)) |
| `flatcoords.npz` | flat position of every working voxel (raw and corrected), L4 bottom and white-matter depth per flat pixel |
| `l4_bottom_patches.csv` | L4 bottom per 100 µm flat patch |
| `debug.npz`, `debug3d.npz` | every intermediate step, candidates only (used by the report and the page; ~0.3 GB) |

`chosen.json`: `{brain, candidate, source: auto / review, decision, note, decided_at, chosen_at, passes, candidates}`.
A brain decided `use_global` has no fit files at its top level.

## Report

`<work_dir>/<brain>/report/<brain>_report.pdf`:

- page 1: every candidate on its own L4 slab next to the whole-brain registration's barrels, with its metrics and the
  barrel each probe track lands in; the chosen fit framed;
- one page per probe track in the barrel field (targeted to wS1 when `[tracks] insertions` is given): flat L4 before
  and after the fit with the probe dye, a coronal slice at the track, and the barrel along the probe by depth; also
  saved as `<brain>_h1_<track>_paper_figure.{png,pdf,svg}`.

## Final export

Written by *Export final results* on the page, by the command once every brain is decided, or by `finalize` for the
decided brains.

- `<brain>/registration_info.json`:

```json
{
 "brain": "AB077", "mouse_id": "AB077", "hemisphere": 1, "decision": "use_local", "candidate": "ch1",
 "note": "", "decided_at": "2026-11-20T11:37:15.498Z", "exported": "2026-11-20",
 "contrast_after": 0.83, "contrast_both": 0.83, "n_matched": 24, "err_tps_loo_um": 45.5, "err_initial_um": 105.7,
 "l4_offset_um": -100, "naming_ambiguous": false, "ccf_label_agreement": 0.90, "image_channel": 1,
 "sharpen": null, "seeded": false, "lesion_mask": false
}
```

- `final/final_registration_table.csv`: one row per brain, the same fields.

### Copy to session folders (`[export] anatomy_glob`)

One brain per **mouse** (mouse id from `mouse_regex` on the brain name) is copied into every session folder matching
`anatomy_glob`, in `anatomy_subdir` (default `wS1_barrel_registration/`):

- files: `barrels_corrected_full.tif`, `ccf_field_{0,1,2}.tif`, `barrel_index.csv`, `metrics.json`,
  `l4_bottom_patches.csv`, the report, `registration_info.json`, `README.txt`;
- several brains of one mouse (e.g. re-imaged): a `use_local` brain, then the one with most probe tracks, then the
  highest contrast; with none, `registration_info.json` says `use_global`;
- every folder written, and mice without a session folder, are listed in `final/anatomy_export.csv`;
- running it again replaces `anatomy_subdir` in every listed session.

## Using the results

![ccf_field explained](figures/ccf_field_explained.png)

**a** `deformation_field_{0,1,2}` (brainreg) and `ccf_field_{0,1,2}` (barrelreg) have the same format: for every voxel
of the brain's downsampled grid, a position in the Allen CCF. The first is the whole-brain registration's position,
the second the barrel fit's corrected one, defined only in the barrel field. `barrels_corrected_full.tif` gives the
barrel of each voxel. **b** A unit with a CCF position from an ephys alignment (built on the whole-brain registration)
is taken back to its brain voxel through the deformation field, and its barrel and corrected position are read there.

**Points in sample space** (probe tracks, recording sites, cells): look up their voxel in `barrels_corrected_full.tif`
for the barrel, and in `ccf_field_{0,1,2}.tif` for the corrected CCF position; the layer is the atlas structure at
that CCF voxel. The
[README](https://github.com/LanaSmith1313/wS1_barrel_registration#assigning-probe-tracks-and-neuropixels-channels-to-barrels)
has the code for a traced probe track and its Neuropixels channels.

**Points in atlas space** (channels or units with a whole-brain CCF position, e.g. from an ephys alignment): the
correction is stored on the sample grid, so each point is first taken back to its sample voxel: the barrel-field voxel
whose whole-brain CCF position (brainreg's `deformation_field_{0,1,2}`) is nearest. There read the barrel and the
corrected position as above. This needs brainreg to have registered to the Allen CCF (e.g.
`allen_mouse_bluebrain_barrels_10um`); with another atlas the deformation fields are in that atlas's space.

```python
import numpy as np
import tifffile
from scipy.spatial import cKDTree
from barrelreg.atlas import BARREL_NAMES

work, reg = "work_dir/AB164", "brainreg/AB164"   # barrelreg output, brainreg folder
units_ccf_um = np.array([[7480.0, 1990.0, 8830.0]])  # (n x 3) CCF position in um, axes (ap, dv, ml) as brainreg

barrels = tifffile.imread(f"{work}/barrels_corrected_full.tif")       # uint8, the size of one downsampled channel
field = barrels > 0
box = tuple(slice(a.min(), a.max() + 1) for a in np.nonzero(field))   # bounding box of the barrel columns
vox = np.argwhere(field[box]) + [s.start for s in box]
whole_brain_um = np.stack([np.asarray(tifffile.memmap(f"{reg}/deformation_field_{i}.tiff", mode="r")[box])[field[box]]
                           for i in range(3)], 1) * 1000

dist, k = cKDTree(whole_brain_um).query(units_ccf_um)
v = vox[k]
inside = dist < 10                                # within one voxel of a barrel-column voxel
barrel = np.where(inside, barrels[tuple(v.T)], 0)
names = [BARREL_NAMES[b - 1] if b else "-" for b in barrel]           # "-" = septum or outside the barrel field
# corrected CCF position: read ccf_field_{0,1,2}.tif at the voxels v (README: read_at)
```

Units outside the barrel columns keep their whole-brain position. On a test brain (AB164, imec2), this lookup from
atlas space gives the same barrel as the sample-space route for all 384 channels.

**Detected cells** (profile `aster`, `[paths] cells_dir`): `export` writes `<brain>_wS1_cells_ccf.csv` per brain (one
row per cell in SSp-bfd: hemisphere, downsampled position, CCF voxel and µm, CCF structure, `barrel` and `layer` from
the CCF position, `sample_space_barrel` from the cell's voxel in `barrels_corrected_full.tif`, `fit_ok`) and
`all_mice_wS1_cells_ccf.csv`.
