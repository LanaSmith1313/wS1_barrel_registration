# barrelreg: barrel registration for cleared mouse brains

barrelreg registers the whisker barrel field of the mouse primary somatosensory cortex (wS1, SSp-bfd) in cleared,
light-sheet-imaged brains. It finds the individual barrels in the brain's own autofluorescence and fits the barrel
map of the Allen CCF barrel annotation (Bolaños-Puchet et al., 2024) onto them.

It runs on the output of a whole-brain [brainreg](https://github.com/brainglobe/brainreg) registration. A
whole-brain registration has no barrel information, so it can place the cortex well and still put the atlas barrels
in the wrong place. barrelreg uses it only to locate the barrel field and the pial and white-matter surfaces, and
names the barrels from the image.

For every brain you get:

- **Named barrel columns** (A1 … E8, α, β, γ, δ) for every voxel of the barrel field, from the pia to the white
  matter, on the same voxel grid as the brainreg output.
- **Allen CCF coordinates** for every voxel in and around the barrel field, stored like brainreg's deformation fields.
  They come from the barrel matches, not from the whole-brain registration.
- **Optionally, a table of detected cells** in the barrel field with their barrel, layer and CCF position.

![Example result](docs/figures/example_overview.png)

## Installation

barrelreg needs Python ≥ 3.11 and runs on Linux and macOS.

```bash
git clone https://github.com/LanaSmith1313/wS1_barrel_registration.git
cd wS1_barrel_registration
conda create -n barrelreg python=3.11 -y
conda activate barrelreg
pip install -e .
```

This installs numpy, scipy, scikit-image, pandas, tifffile, matplotlib, pillow and h5py. If some of your cell
detections are in raw image coordinates instead of brainreg's `downsampled.points`, also run
`pip install -e ".[rawpoints]"` (adds brainglobe-space).

### Reference data (once)

1. **The barrel atlas** `allen_mouse_bluebrain_barrels_10um`, through BrainGlobe:

   ```bash
   pip install brainglobe-atlasapi
   brainglobe install -a allen_mouse_bluebrain_barrels_10um
   ```

   It is saved in `~/.brainglobe/allen_mouse_bluebrain_barrels_10um_v1.0/`.

2. **The Blue Brain flatmap of the CCF**, `flatmap_float.nrrd` (10 µm), from [ADD: download link].

## Input

barrelreg reads, for each brain, the output folder of a brainreg registration to any atlas with Allen region IDs (for
example `allen_mouse_bluebrain_barrels_10um` at 10 µm, or `perens_lsfm_mouse_20um` at 20 µm):

```
<brainreg output folder>/
├── downsampled_<...>ch0<...>.tiff    the autofluorescence (anatomy) channel, in which the barrels are visible
├── registered_atlas.tiff             atlas annotation warped onto the brain
├── registered_hemispheres.tiff       hemisphere labels warped onto the brain
└── deformation_field_{0,1,2}.tiff    brain voxel -> atlas position
```

All four are in brainreg's downsampled sample space (orientation asr, at the atlas resolution). barrelreg reads them
and does not change them.

Optional: detected cells, as `<cells_dir>/<brain>/downsampled.points` (cellfinder / brainreg points in the same
downsampled space). They are only used to make the cell table.

## Configuration

Copy the template and fill in the paths:

```bash
cp config_example.toml config.toml
```

| Entry | What it is |
|---|---|
| `atlas_dir` | the `allen_mouse_bluebrain_barrels_10um` folder |
| `flatmap_nrrd` | `flatmap_float.nrrd` |
| `registration_annotation` | the annotation of the atlas brainreg registered to (`annotation.tiff` in its BrainGlobe folder) |
| `registration_params` | a CSV with one row per brain (see below) |
| `work_dir` | where all results are written |
| `cells_dir` | optional: folder with one subfolder of detected cells per brain |
| `dir_pattern` | path to one brain's brainreg folder; `{data_root}`, `{brain}` and any CSV column are filled in |
| `channel_glob` | file name pattern of the downsampled anatomy channel; `{ch}` is 0 |
| `voxel_um` | voxel size of the brainreg output (10 or 20 µm) |
| `registration_atlas_um` | voxel size of the atlas brainreg registered to |

The brain table needs a `brain` column. Any other column can be used in `dir_pattern`, so brains registered with
different settings can be run together:

```
brain,atlas
MS261,allen_mouse_bluebrain_barrels_10um
MS262,allen_mouse_bluebrain_barrels_10um
```

```toml
dir_pattern = "{data_root}/{brain}/brainreg_{atlas}"
```

The settings used in the paper are in `examples/`.

## Usage

Run everything for some brains:

```bash
bash run_barrel_registration.sh config.toml MS261 MS262
```

This builds the template if `work_dir` has none, registers both hemispheres of every brain, writes the summary
table and figures, and maps the cells of the brains that have detections. The single steps are:

```bash
barrelreg -c config.toml convert-flatmap    # once per work_dir: crop the flatmap (~5 min, ~10 GB RAM)
barrelreg -c config.toml build-template     # once per work_dir: the barrel template (~2 min)
barrelreg -c config.toml run MS261 MS262    # register; no brain IDs = every brain in the table
barrelreg -c config.toml run -j 8           # every brain, 8 at a time (logs in work_dir/logs/)
barrelreg -c config.toml summarize          # summary.csv and contact_sheet.png
barrelreg -c config.toml export             # overview figures; cells -> barrels and CCF
barrelreg -c config.toml export --no-cells  # overview figures only
```

One hemisphere takes about 9 min (median of 42 hemispheres), so 15–20 min per brain. The template does not depend on
the brains, so `template.npz` and the two `flatmap_atlas_crop*.npy` files can be copied between work folders.
`run --hemisphere 1` refits a single hemisphere, but the brain's volumes are then rewritten with that hemisphere only.

## Output

Everything is written to `work_dir`:

```
work_dir/
├── template.npz, flatmap_atlas_crop*.npy   the template (shared by all brains)
├── barrel_index.csv                        barrel index -> name
├── summary.csv, contact_sheet.png          one row / tile per hemisphere: fit quality
├── all_mice_wS1_cells_ccf.csv              cells of all brains (export with cells)
├── wS1_cell_counts.csv                     cell counts per brain
└── <brain>/
    ├── barrels_corrected_full.tif          barrel column of every voxel
    ├── ccf_field_{0,1,2}.tif               CCF position of every voxel
    ├── <brain>_wS1_cells_ccf.csv           cells in the barrel field
    ├── <brain>_overview.png, <brain>_coronal.png
    └── h1/, h2/                            per hemisphere (1 = left, 2 = right)
        ├── metrics.json                    fit quality and parameters
        ├── flatcoords.npz                  flat position of every voxel; L4 bottom and white-matter depth
        ├── l4_bottom_patches.csv           L4/L5 boundary per 100 µm patch
        └── <brain>_h<1|2>_flat_fit.png     flat L4 view: initial placement, matches, registered barrels
```

**`barrels_corrected_full.tif`** (uint8) is on the same voxel grid as brainreg's `registered_atlas.tiff`. Values 1–33
are the barrels in the order of `barrel_index.csv` (1–29 = A1 … E8, 30–33 = Alpha, Beta, Delta, Gamma); 0 is outside
the barrel columns (septa and the rest of the brain). A barrel column runs through all layers, so every layer of a
barrel carries the barrel's index.

**`ccf_field_{0,1,2}.tif`** (float32) give the CCF position of every voxel in mm, in brainreg's convention for the
10 µm Allen atlas (CCF voxel = value × 100). They are NaN outside the barrel field. They can replace brainreg's
`deformation_field_*.tiff` inside the barrel field.

**`<brain>_wS1_cells_ccf.csv`** has one row per detected cell in SSp-bfd: hemisphere, downsampled position, CCF voxel
and µm, CCF structure, `barrel` and `layer` (from the CCF position), `sample_space_barrel` (the cell's voxel in
`barrels_corrected_full.tif`), and `fit_ok`.

## Assigning probe tracks and other points to barrels

Anything with a position in brainreg's downsampled space can be assigned to a barrel by looking up its voxel in
`barrels_corrected_full.tif`. This is how we assigned Neuropixels probe tracks:

1. Trace the probe track (DiI) in sample space with
   [brainglobe-segmentation](https://github.com/brainglobe/brainglobe-segmentation). The traced points are saved in
   `<brainreg folder>/segmentation/sample_space/tracks/<track>.points`, as voxels of the downsampled grid.
2. Fit a straight line through the points and sample it at regular steps from the brain surface down.
3. Read the barrel of each sample from `barrels_corrected_full.tif` (nearest voxel). For layers or CCF coordinates,
   read `ccf_field_{0,1,2}.tif` at the same voxel and look the CCF voxel up in the atlas annotation.

```python
import h5py
import numpy as np
import tifffile
from barrelreg.atlas import BARREL_NAMES

barrels = tifffile.imread("work_dir/AB164/barrels_corrected_full.tif")
pts = h5py.File("brainreg/AB164/segmentation/sample_space/tracks/imec2.points", "r")["df/block0_values"][()]

# straight line through the traced points, surface first, one sample per voxel
centre = pts.mean(0)
direction = np.linalg.svd(pts - centre)[2][0]
direction = direction if direction[1] > 0 else -direction   # axis 1 points down (asr)
t = (pts - centre) @ direction
line = centre + np.arange(t.min(), t.max())[:, None] * direction

voxels = np.rint(line).astype(int)
index = barrels[tuple(voxels.T)]
names = [BARREL_NAMES[k - 1] if k else "-" for k in index]   # "-" = septum or outside the barrel field
```

Recording sites are assigned by their distance along the track (from the probe tip or the brain surface).

## Quality control

Look at every hemisphere in `summary.csv` and `contact_sheet.png`:

| Column | Meaning |
|---|---|
| `contrast_after` | **< 0.3: the fit failed** and the hemisphere must not be used (export sets `fit_ok = False`). Good fits are typically ≥ 0.6. |
| `naming_ambiguous` | **True: check by eye.** Another placement with different barrel names scored almost as well (margin < 0.02). |
| `n_matched` | number of the 33 barrels matched to an image barrel |
| `err_tps_loo_um` | leave-one-out error of the matched barrel centres (µm) |
| `jac_min` | > 0: the warp does not fold |
| `ccf_label_agreement` | fraction of labelled voxels whose CCF position falls in the same barrel; tests the inverse lookup (typically 0.92–0.94) |
| `l4_bottom_found_frac` | fraction of the barrel field where the L4/L5 boundary was found in the image; the rest is filled from neighbours |
| `surface_bridged_frac` | surface damage: fraction of the L4 band moved > 30 µm by bridging notches and tears. Intact: 0.02–0.06; > 0.1: look at the coronal figure |
| `field_check` | should be 1.000: the brainreg deformation fields and registered atlas agree |

## How it works

Per hemisphere:

1. The cortex between the registered pia and white matter is flattened along its own streamlines into a flat view of
   L4.
2. The L4/L5 boundary is found in the autofluorescence, and a slab just above it is taken as the image of the barrels.
3. The barrels in that image are segmented, and the atlas barrel map is matched to them (exhaustive search, then
   coherent point drift and one-to-one matching).
4. A thin-plate spline through the matched barrels warps the atlas map onto the brain.
5. Every voxel takes the barrel column it lies in, and its depth is mapped onto the atlas column at three anchors (pia,
   L4/L5 boundary, white matter), which gives its CCF position.

The details, with figures, are in [docs/how_it_works.md](docs/how_it_works.md), and the matching mathematics in
[docs/methods_explained.md](docs/methods_explained.md).

**Limits.** Barrel names come from the fit; there is no independent ground truth except physiology (for example
whisker responses on a probe track). CCF coordinates are given only in and around the barrel field. A fit can fail
with large lesions or a whole-brain registration more than ~600 µm off; these fits are flagged by `contrast_after`.

## Citation

If you use barrelreg, please cite: [ADD: paper reference].

The barrel annotation and the flatmap are from: Bolaños-Puchet S, et al. (2024). [ADD: full reference].
