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

<p align="center"><img src="docs/figures/example_AB149.png" width="760" alt="example"></p>

Example brain: barrels of the whole-brain registration (dashed) and after refinement (solid), in a flattened view of
the barrel field (white ellipses: barrels detected in the brain), and the refined barrel columns in a coronal section.

**Requirements**: Python ≥ 3.11, a brainreg registration per brain (10 or 20 µm voxels, any atlas with Allen region
IDs); about 15–30 GB RAM and 1 hour per fit.

## Install

```bash
pip install .
cp config.example.toml config.toml
```

## Configure

Set the paths in `config.toml`. The main ones:

```toml
[paths]
atlas_dir = "/data/atlas/allen_mouse_bluebrain_barrels_10um_v1.0"
flatmap_nrrd = "/data/atlas/flatmap_float.nrrd"
data_root = "/data/experiment"
registration_params = "brains.csv"
work_dir = "/data/barrel_registration"

[registration]
dir_pattern = "{data_root}/{brain}/registration"
channel_glob = "downsampled_*C{ch}.tiff"
voxel_um = 20.0
```

`brains.csv` lists the brains to process (column `brain`), `dir_pattern` gives the brainreg folder of each brain and
`work_dir` is where results are written. Probe tracks and the copy of results to other folders are optional
(`[tracks]`, `[export]`). See `config.example.toml` for all options.

## Run

```bash
# once: crop the Blue Brain flatmap to the barrel field, then build the atlas barrel template in that flat plane
python -m barrelreg -c config.toml convert-flatmap
python -m barrelreg -c config.toml build-template

# every brain, run as often as needed:
#  1. fit: for each image channel, with and without sharpening, find the barrels in the brain, match them to the
#     atlas barrels and warp the barrel field volume onto them (one candidate fit each)
#  2. choose the best candidate automatically (until you decide on the review page)
#  3. report: one PDF per brain with all candidates and, if available, one figure per probe track
#  4. review: serve the review page at http://localhost:8000 to accept a fit, keep the whole-brain registration,
#     or click barrel centres for a seeded fit; stop with Ctrl+C
#  5. on the next run: compute the requested seeded fits; once every brain is decided, export the final results
python -m barrelreg -c config.toml
```

## Output

For each brain, in `<work_dir>/<brain>/`, on the grid of the brainreg downsampled image (sample space):

- `barrels_corrected_full.tif`: atlas barrel of each voxel (the atlas annotation brought into the sample)
- `ccf_field_{0,1,2}.tif`: corrected Allen CCF coordinates of each voxel of the barrel field volume (sample to atlas,
  same convention as brainreg's `deformation_field_{0,1,2}.tiff`)
- `h1/metrics.json`: fit quality
- `report/<brain>_report.pdf`: report

`<work_dir>/final/final_registration_table.csv` summarises all brains.

## Review page

![compare](docs/figures/review_compare.png)

![seed](docs/figures/review_seed.png)

## Documentation

Methods, quality metrics, outputs, the review page and troubleshooting are described in the
[wiki](https://github.com/abisi/wS1_barrel_registration/wiki).

## Issues and contributions

Report problems or questions in the [issue tracker](https://github.com/abisi/wS1_barrel_registration/issues). Pull
requests are welcome.

## Citation

If you use *barrelreg*, please cite this repository and the tools and atlas it builds on:

> Bolaños-Puchet S., Teska A., Hernando J. B., et al. (2024). Enhancement of brain atlases with laminar coordinate
> systems: Flatmaps and barrel column annotations. *Imaging Neuroscience* 2. https://doi.org/10.1162/imag_a_00209

> Claudi F., Petrucco L., Tyson A. L., Branco T., Margrie T. W., Portugues R. (2020). BrainGlobe Atlas API: a common
> interface for neuroanatomical atlases. *Journal of Open Source Software* 5(54), 2668.
> https://doi.org/10.21105/joss.02668

> Tyson A. L., Vélez-Fort M., Rousseau C. V., et al. (2022). Accurate determination of marker location within
> whole-brain microscopy images. *Scientific Reports* 12, 867. https://doi.org/10.1038/s41598-021-04676-9
