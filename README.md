# wS1 Barrel Registration

Refinement of the barrel field registration in cleared light-sheet mouse brains.

## Overview

Whole-brain atlas registration (brainreg) places the primary whisker somatosensory cortex (wS1) correctly but
misplaces individual barrels by up to one or two barrel widths. This package refines the registration of the barrel
field: it detects the barrels in each brain's own layer 4 and warps the atlas barrel map onto them. Every fit is
checked by eye and, where needed, corrected from barrel centres placed by the user.

<p align="center"><img src="docs/figures/workflow.svg" width="520" alt="Workflow"></p>

## Installation

```bash
pip install .
cp config.example.toml config.toml        # then set inputs and outputs (see Configuration)
python -m barrelreg -c config.toml convert-flatmap
python -m barrelreg -c config.toml build-template
```

The last two commands prepare the atlas template and are run once.

## Configuration

All inputs and outputs are set in `config.toml` (copied from `config.example.toml`, which documents every entry).
Relative paths are relative to the configuration file.

**Inputs**

```toml
[paths]
atlas_dir = "/data/atlas/allen_mouse_bluebrain_barrels_10um_v1.0"  # barrel atlas (brainglobe)
flatmap_nrrd = "/data/atlas/flatmap_float.nrrd"                       # Blue Brain flatmap of the CCF
data_root = "/data/experiment"                     # experiment root, usable as {data_root} below
registration_params = "brains.csv"                 # table of brains: column "brain" + columns used in dir_pattern

[registration]
dir_pattern = "{data_root}/{brain}/registration"   # brainreg output folder of each brain
channel_glob = "downsampled_*C{ch}.tiff"           # downsampled image channels in that folder (0 = autofluorescence)
voxel_um = 20.0                                    # voxel size of the brainreg output (10 or 20)

[tracks]                                           # optional
glob = "segmentation/sample_space/tracks/**/*.points"   # probe tracks below each brainreg folder
insertions = "probe_insertions.csv"                # mouse_name, probe_id, target_area
```

The brain table lists one brain per row; any extra column can be used in `dir_pattern`:

```
brain,bending_energy_weight,grid_spacing
MS261,0.7,-40
```

**Outputs**

```toml
[paths]
work_dir = "/data/barrel_registration"             # all results

[export]                                           # optional: copy each mouse's final fit to its session folders
anatomy_glob = "{data_root}/{mouse}/{mouse}_*/Anatomy"
```

| Output | Content |
|---|---|
| `<work_dir>/<brain>/barrels_corrected_full.tif` | barrel identity per voxel, in brainreg sample space |
| `<work_dir>/<brain>/ccf_field_{0,1,2}.tif` | corrected Allen CCF coordinates per voxel |
| `<work_dir>/<brain>/h1/metrics.json` | fit quality |
| `<work_dir>/<brain>/report/<brain>_report.pdf` | candidate fits and one figure per probe track |
| `<work_dir>/final/final_registration_table.csv` | decision and fit quality per brain |

## Usage

```bash
python -m barrelreg -c config.toml
```

The command fits every brain, writes the reports, and serves the review interface at `http://localhost:8000`
(on a remote server, forward the port with `ssh -L 8000:localhost:8000 <server>`). After a review session, stop the
server (Ctrl+C) and run the command again: requested seeded fits are computed, and once every brain is decided the
final export is written. Set `profile = "aster"` in `config.toml` to run the original single-fit method instead.

## Review interface

**Compare fits.** The candidate fits are overlaid on the brain's layer 4 image, with their quality metrics. The user
selects a fit, keeps the global registration, or requests a seeded fit.

![Compare fits](docs/figures/review_compare.png)

**Seed.** The user clicks the centres of a few visible barrels; these replace the automatic search in a new fit.

![Seed](docs/figures/review_seed.png)

## Documentation

Methods, quality metrics, outputs and troubleshooting are described in the
[wiki](https://github.com/abisi/wS1_barrel_registration/wiki).
