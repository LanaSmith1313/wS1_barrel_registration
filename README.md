# wS1 barrel registration

**Goal**: name the whisker barrel (A1 … E8, Alpha–Delta) of every voxel of the barrel field in cleared light-sheet
brains. A whole-brain registration (brainreg) misplaces barrels by 0.5–1.5 barrels; this fits the atlas barrel map
onto the barrels visible in each brain's own L4, with a human check of every fit.

## Steps

```mermaid
flowchart LR
    A[brainreg output] --> B[Fit<br/>4 candidates per brain]
    B --> C[Report]
    C --> D{Review page<br/>human}
    D -- use a fit / global --> F[Final export]
    D -- seed: click barrels --> E[Seeded fit]
    E --> D
```

## Run

```bash
pip install .
cp config.example.toml config.toml        # set the paths
python -m barrelreg -c config.toml convert-flatmap && python -m barrelreg -c config.toml build-template   # once
python -m barrelreg -c config.toml        # rerun after each review until every brain is decided
```

The command fits, writes the reports, then serves the review page at http://localhost:8000. Decide each brain or seed
it, Ctrl+C, rerun: seeded fits run, and once all brains are decided the final export is written.

## Input / output

- **In**: brainreg output per brain (registered atlas, deformation fields, downsampled channels); a brain table (csv);
  optional probe tracks (brainglobe segmentation).
- **Out**, in `<work_dir>/<brain>/`: `barrels_corrected_full.tif` (barrel per voxel, sample space),
  `ccf_field_{0,1,2}.tif` (corrected Allen CCF position), `h1/metrics.json`, `report/<brain>_report.pdf`;
  `<work_dir>/final/final_registration_table.csv`.

## Review page

Compare the fits on the brain's L4 image and decide:

![Compare fits](docs/figures/review_compare.png)

Or seed: click a few barrel centres, then request a seeded fit:

![Seed](docs/figures/review_seed.png)

Details: [wiki](https://github.com/abisi/wS1_barrel_registration/wiki). Changes from the source repository
([LanaSmith1313/wS1_barrel_registration](https://github.com/LanaSmith1313/wS1_barrel_registration), kept as
`profile = "aster"`): [releases](https://github.com/abisi/wS1_barrel_registration/releases).
