<p align="center"><img src="docs/figures/logo.svg" width="120" alt="logo"></p>

# *barrelreg*: local barrel field registration

Refines the registration of the barrel field in cleared light-sheet mouse brains. It starts from a whole-brain
registration to a reference atlas made with [brainglobe](https://brainglobe.info)
([brainreg](https://github.com/brainglobe/brainreg)), then registers a local volume centred on the barrel field to
the atlas barrel field annotations, using the barrels visible in the brain itself. The result is a barrel column
identity and a corrected atlas position for every voxel of that volume. The barrel annotations come from the Blue
Brain barrel atlas
([Bolaños-Puchet, Teska et al., 2024](https://doi.org/10.1162/imag_a_00209)). Fits are checked by eye in a
review page, and can be redone from a few barrel centres clicked by hand (seeded fit).

<p align="center"><img src="docs/figures/workflow_diagram.svg" width="330" alt="workflow"></p>

<p align="center"><img src="docs/figures/example_AB164.png" width="760" alt="example"></p>

Example brain: barrels of the whole-brain registration (dashed) and after refinement (solid), in a flattened view of
the barrel field (white ellipses: barrels detected in the brain), and the refined barrel columns in a coronal section.

**Requirements**: Python ≥ 3.11 on Linux or macOS, and a [brainreg](https://brainglobe.info/documentation/brainreg/index.html)
output folder per brain (10 or 20 µm, any atlas with Allen region IDs); about 15–30 GB RAM and 1 hour per fit.

## Install

```bash
git clone https://github.com/LanaSmith1313/wS1_barrel_registration.git
cd wS1_barrel_registration
conda create -n barrelreg python=3.11 -y && conda activate barrelreg
pip install .
```

For cell detections in raw image coordinates instead of brainreg's `downsampled.points`, use `pip install ".[rawpoints]"`.

## Input

For each brain, the output folder of a brainreg registration, in brainreg's downsampled sample space (read, never
changed):

```
<brainreg output folder>/
├── brainreg.json                     atlas and settings of the registration
├── downsampled*.tiff                 image channels; the barrels are visible in the autofluorescence channel
├── registered_atlas.tiff             atlas annotation warped onto the brain
├── registered_hemispheres.tiff       hemisphere labels warped onto the brain
└── deformation_field_{0,1,2}.tiff    brain voxel -> atlas position
```

Optional: detected cells (`<cells_dir>/<brain>/downsampled.points`) for the cell table, and probe tracks traced with
brainglobe-segmentation (`segmentation/sample_space/tracks/*.points`), shown in the reports and on the review page.

## Configure

A config file only needs where the brainreg outputs are and where to write results:

```toml
# config.toml
[paths]
brainreg = "/data/brains/{brain}/registration"   # one brainreg output folder per brain; {brain} = brain ID
work_dir = "/data/barrelreg"
```

Every folder matching the pattern is a brain. The rest is read from the brainreg folders (atlas, voxel size,
channels), the barrel atlas is downloaded with brainglobe on the first run, and the barrel template (the atlas barrel
field flattened to 2D, built from the Blue Brain flatmap) comes with the package. Optional settings
(brains to include, fit options, probe tracks, copying results elsewhere) are listed in `config_example.toml`; the
settings used in the paper are in `examples/`.

## Run

```bash
python -m barrelreg -c config.toml
```

This one command does everything and can be stopped and run again at any time; it continues where it stopped:

1. **Fit.** For each image channel, with and without sharpening, it finds the barrels in the brain, matches them to the
   atlas barrels and warps the barrel field volume onto them: one candidate fit each.
2. **Choose and report.** The best candidate is chosen automatically, and each brain gets a PDF report.
3. **Verify.** The command starts a small web server and prints its address; open http://localhost:8000 in your
   browser. If barrelreg runs on a remote machine, first forward the port from your own computer with
   `ssh -N -L 8000:localhost:8000 user@remote-machine` (the command prints this line with the machine's name filled
   in), then open the same address. For each brain, accept a fit, keep the whole-brain registration, or click a few
   barrel centres to request a seeded fit (see [below](#user-verification-and-optional-seeding)). Seeded fits run in
   the background and appear on the page when ready.
4. **Export.** When every brain is decided, click *Export final results* on the page.

With `profile = "aster"` in `[fit]`, the original method runs instead: one fit per hemisphere, both hemispheres, about
9 min each, no review; the command then writes `summary.csv`, a contact sheet, overview figures and the cell tables.
Single steps (`fit`, `report`, `review`, `summarize`, `export`, ...) are listed by `python -m barrelreg -h`.

## Output

For each brain, in `<work_dir>/<brain>/`, on the grid of the brainreg downsampled image (sample space):

- `barrels_corrected_full.tif`: atlas barrel of each voxel (the atlas annotation brought into the sample)
- `ccf_field_{0,1,2}.tif`: corrected Allen CCF coordinates of each voxel of the barrel field volume (sample to atlas,
  same convention as brainreg's `deformation_field_{0,1,2}.tiff`)
- `h1/metrics.json`: fit quality
- `report/<brain>_report.pdf`: report

`<work_dir>/final/final_registration_table.csv` lists the decision for every brain.

<details><summary>File formats</summary>

**`barrels_corrected_full.tif`** (uint8) is on the same voxel grid as brainreg's `registered_atlas.tiff`. Values 1–33
are the barrels in the order of `barrel_index.csv` (1–29 = A1 … E8, 30–33 = Alpha, Beta, Delta, Gamma); 0 is outside
the barrel columns (septa and the rest of the brain). A barrel column runs through all layers, so every layer of a
barrel carries the barrel's index.

**`ccf_field_{0,1,2}.tif`** (float32) give the CCF position of every voxel in mm, in brainreg's convention for the
10 µm Allen atlas (CCF voxel = value × 100). They are NaN outside the barrel field and can replace brainreg's
`deformation_field_*.tiff` there.

**`<brain>_wS1_cells_ccf.csv`** (with detected cells) has one row per cell in SSp-bfd: hemisphere, downsampled
position, CCF voxel and µm, CCF structure, `barrel` and `layer` (from the CCF position), `sample_space_barrel` (the
cell's voxel in `barrels_corrected_full.tif`), and `fit_ok`.

**`h1/`, `h2/`** (per hemisphere, 1 = left, 2 = right): `metrics.json`, `flatcoords.npz` (flat position of every voxel,
L4 bottom and white-matter depth), `l4_bottom_patches.csv` and a flat view of the fit.
</details>

<details><summary>Assigning probe tracks and other points to barrels</summary>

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
</details>

<details><summary>Quality control</summary>

The report and the review page show these metrics for every fit; with profile aster, check them in `summary.csv` and
`contact_sheet.png`.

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
</details>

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

The details are in [docs/how_it_works.md](docs/how_it_works.md).

The default profile fits several candidates per brain (each image channel, with and without sharpening, L4 slab
depth chosen by barrel contrast) and lets you choose between them on the review page.

## User verification and optional seeding

The page lists the brains on the left (with filters: to decide, brains with a probe in wS1, seeding, all) and has two
views per brain. A banner flags brains where the fits disagree on a probe's barrel or with the whole-brain
registration.

![compare](docs/figures/review_compare.png)

**Compare fits.** The flat view of L4 shows the barrel outlines of two fits at once: fit A in cyan, fit B dashed
orange, and optionally the whole-brain (brainreg) registration in white; probe tracks are drawn as rings where they
cross L4. The table lists every candidate with its quality measures (matched barrels, barrel contrast, leave-one-out
error, distance to your seeds) and the barrel each probe lands in, best values in green. Pick A and B from the table
(keys `1`–`9`, `shift`+number), flicker between them with `f`, change the background image, and zoom or pan. Then
decide: use a fit, keep the whole-brain registration, or redo the brain; a note can be saved with the decision.

![seed](docs/figures/review_seed.png)

**Seed.** If no fit is right, click the centres of a few barrels you can identify; the page asks for them in turn,
and any barrel can be chosen instead. After three clicks, a preview of the atlas map placed through your seeds is
drawn in green, and each seed shows how far the atlas barrel lands from your click. Several image versions, channels,
slab depths and sharpening help find the barrels. *Save and request fit* queues a seeded fit, which runs in the
background (about 5 min) and then appears as new candidates in *Compare fits*.

When every brain is decided, *Export final results* writes `<work_dir>/final/`.

## Documentation

Methods, quality metrics, outputs, the verification page and troubleshooting are described in the
[wiki](https://github.com/LanaSmith1313/wS1_barrel_registration/wiki).

## Issues and contributions

Report problems or questions in the [issue tracker](https://github.com/LanaSmith1313/wS1_barrel_registration/issues). Pull
requests are welcome.

## Citation

If you use *barrelreg*, please cite [ADD: paper reference], and the atlas and tools it builds on:

> Bolaños-Puchet S., Teska A., Hernando J. B., et al. (2024). Enhancement of brain atlases with laminar coordinate
> systems: Flatmaps and barrel column annotations. *Imaging Neuroscience* 2. https://doi.org/10.1162/imag_a_00209

> Claudi F., Petrucco L., Tyson A. L., Branco T., Margrie T. W., Portugues R. (2020). BrainGlobe Atlas API: a common
> interface for neuroanatomical atlases. *Journal of Open Source Software* 5(54), 2668.
> https://doi.org/10.21105/joss.02668

> Tyson A. L., Vélez-Fort M., Rousseau C. V., et al. (2022). Accurate determination of marker location within
> whole-brain microscopy images. *Scientific Reports* 12, 867. https://doi.org/10.1038/s41598-021-04676-9

> Wang Q., Ding S.-L., Li Y., et al. (2020). The Allen Mouse Brain Common Coordinate Framework: a 3D reference atlas.
> *Cell* 181(4), 936–953. https://doi.org/10.1016/j.cell.2020.04.007

## License

MIT, see [LICENSE](LICENSE).
