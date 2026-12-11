<p align="center"><img src="docs/figures/logo.svg" width="120" alt="logo"></p>

# *barrelreg*: local barrel field registration

**Documentation: [lanasmith1313.github.io/wS1_barrel_registration](https://lanasmith1313.github.io/wS1_barrel_registration/)**

Refines the registration of the barrel field in cleared light-sheet mouse brains. It starts from a whole-brain
registration to a reference atlas made with [brainglobe](https://brainglobe.info)
([brainreg](https://github.com/brainglobe/brainreg)), then registers a local volume centred on the barrel field to
the atlas barrel field annotations, using the barrels visible in the brain itself. The result is a barrel column
identity and a corrected atlas position for every voxel of that volume. The barrel annotations come from the Blue
Brain barrel atlas
([Bolaños-Puchet, Teska et al., 2024](https://doi.org/10.1162/imag_a_00209)). Fits are checked by eye in a
web page, and can be redone from a few barrel centres clicked by hand (seeded fit).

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
brainglobe-segmentation (`segmentation/sample_space/tracks/*.points`), shown in the reports and on the verification
page.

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
3. **Verify.** The command serves a web page: open http://localhost:8000 in your browser. If barrelreg runs on a
   remote machine, first run `ssh -N -L 8000:localhost:8000 user@remote-machine` on your own computer (the command
   prints this line with the machine's name filled in). For each brain, accept a fit, keep the whole-brain
   registration, or click a few barrel centres to request a seeded fit, which runs in the background
   ([below](#user-verification-and-optional-seeding)).
4. **Export.** When every brain is decided, click *Export final results* on the page.

With `profile = "aster"` in `[fit]`, the original method runs instead: one fit per hemisphere, both hemispheres, about
9 min each, no review; the command then writes `summary.csv`, a contact sheet, overview figures and the cell tables.
Single steps (`fit`, `report`, `review`, `summarize`, `export`, ...): [docs/usage.md](docs/usage.md) or
`python -m barrelreg -h`.

## Output

For each brain, in `<work_dir>/<brain>/`, on the grid of the brainreg downsampled image (sample space):

- `barrels_corrected_full.tif`: atlas barrel of each voxel (the atlas annotation brought into the sample)
- `ccf_field_{0,1,2}.tif`: corrected Allen CCF coordinates of each voxel of the barrel field volume (sample to atlas,
  same convention as brainreg's `deformation_field_{0,1,2}.tiff`)
- `h1/metrics.json`: fit quality
- `report/<brain>_report.pdf`: report

`<work_dir>/final/final_registration_table.csv` lists the decision for every brain. File formats, the report, the
final export and how to use the results: [docs/outputs.md](docs/outputs.md).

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

The report and the verification page show these metrics for every fit; with profile aster, look at every hemisphere
in `summary.csv` and `contact_sheet.png`. All metrics: [docs/metrics.md](docs/metrics.md).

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

Per hemisphere, the cortex is flattened along its own columns into a flat view of L4, the barrels are found in the
autofluorescence just above the L4/L5 boundary, the atlas barrel map is matched to them and warped onto the brain, and
every voxel takes the barrel column it lies in and a corrected CCF position. Profile `default` fits several candidates
per brain (image channels, sharpening, wider search, slab depth by barrel contrast) for you to choose from; profile
`aster` is the original single fit. Details and the differences between the two:
[docs/how_it_works.md](docs/how_it_works.md).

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

When every brain is decided, *Export final results* writes `<work_dir>/final/`. All controls, keys and how to judge
a fit: [docs/verification.md](docs/verification.md).

## Documentation

The full documentation is online at [lanasmith1313.github.io/wS1_barrel_registration](https://lanasmith1313.github.io/wS1_barrel_registration/); the same pages are in
`docs/`:

| | |
|---|---|
| [docs/usage.md](docs/usage.md) | terms, settings, what a run does, single steps |
| [docs/how_it_works.md](docs/how_it_works.md) | the method, and how profile `default` differs from `aster` |
| [docs/verification.md](docs/verification.md) | the verification page and seeded fits |
| [docs/metrics.md](docs/metrics.md) | every quality number and its thresholds |
| [docs/outputs.md](docs/outputs.md) | output files, report, final export, using the results |
| [docs/troubleshooting.md](docs/troubleshooting.md) | known problems and what to try |
| [`config_example.toml`](config_example.toml) | every setting, with comments |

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
