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
cp config.example.toml config.toml        # edit the input and output paths
python -m barrelreg -c config.toml convert-flatmap
python -m barrelreg -c config.toml build-template
```

The last two commands prepare the atlas template and are run once.

## Usage

```bash
python -m barrelreg -c config.toml
```

The command fits every brain, writes the reports, and serves the review interface at `http://localhost:8000`
(on a remote server, forward the port with `ssh -L 8000:localhost:8000 <server>`). After a review session, stop the
server (Ctrl+C) and run the command again: requested seeded fits are computed, and once every brain is decided the
final export is written. Set `profile = "aster"` in `config.toml` to run the original single-fit method instead.

## Inputs and outputs

| | |
|---|---|
| **Inputs** | brainreg output per brain (registered atlas, deformation fields, downsampled image channels); a table of brains (csv); optionally, probe tracks (brainglobe segmentation) |
| **Outputs** (`<work_dir>/<brain>/`) | `barrels_corrected_full.tif`: barrel identity per voxel, in sample space<br>`ccf_field_{0,1,2}.tif`: corrected Allen CCF coordinates<br>`h1/metrics.json`: fit quality<br>`report/<brain>_report.pdf`: fits and probe-track figures |
| **Summary** | `<work_dir>/final/final_registration_table.csv`: decision and fit quality per brain |

## Review interface

**Compare fits.** The candidate fits are overlaid on the brain's layer 4 image, with their quality metrics. The user
selects a fit, keeps the global registration, or requests a seeded fit.

![Compare fits](docs/figures/review_compare.png)

**Seed.** The user clicks the centres of a few visible barrels; these replace the automatic search in a new fit.

![Seed](docs/figures/review_seed.png)

## Documentation

Methods, quality metrics, outputs and troubleshooting are described in the
[wiki](https://github.com/abisi/wS1_barrel_registration/wiki).
