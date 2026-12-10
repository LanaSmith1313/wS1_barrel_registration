<p align="center"><img src="docs/figures/logo.svg" width="120" alt="logo"></p>

# *barrelreg*: local barrel field registration

Refines the registration of the barrel field in cleared light-sheet mouse brains. It starts from a whole-brain
registration to a reference atlas made with [brainglobe](https://brainglobe.info)
([brainreg](https://github.com/brainglobe/brainreg)), then registers a local volume centred on the barrel field to
the atlas barrel field annotations, using the barrels visible in the brain itself. The result is a barrel column
identity and a corrected atlas position for every voxel of that volume. The barrel annotations come from the Blue
Brain barrel atlas
([Bolaños-Puchet, Teska et al., 2024](https://doi.org/10.1101/2023.08.24.554204)). Fits are checked by eye in a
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
python -m barrelreg -c config.toml convert-flatmap   # once
python -m barrelreg -c config.toml build-template    # once
python -m barrelreg -c config.toml
```

The last command fits all brains, writes a report per brain and opens the review page at http://localhost:8000.
Decide each brain there or ask for a seeded fit, then stop with Ctrl+C and run the command again. Once every brain is
decided, the final results are exported.

## Output

For each brain, in `<work_dir>/<brain>/`:

- `barrels_corrected_full.tif`: barrel of each voxel (sample space)
- `ccf_field_{0,1,2}.tif`: corrected Allen CCF coordinates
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

## Credits

Method by Lana Smith ([LanaSmith1313/wS1_barrel_registration](https://github.com/LanaSmith1313/wS1_barrel_registration)),
extended by Axel Bisi (review page, seeded fits, end-to-end workflow). Built on
[brainglobe](https://brainglobe.info) and the Blue Brain barrel atlas and flatmap.

## Citation

If you use *barrelreg*, please cite this repository and the barrel atlas it relies on:

> Bolaños-Puchet S., Teska A., et al. (2024). Enhancement of brain atlases with laminar coordinate systems: Flatmaps
> and barrel column annotations. bioRxiv. https://doi.org/10.1101/2023.08.24.554204

and brainreg for the whole-brain registration:

> Tyson A. L., Vélez-Fort M., et al. (2022). Accurate determination of marker location within whole-brain microscopy
> images. *Scientific Reports* 12, 867. https://doi.org/10.1038/s41598-021-04676-9
