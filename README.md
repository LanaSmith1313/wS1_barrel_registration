# wS1 barrel registration

Fits the whisker barrel map onto the barrels visible in each cleared light-sheet brain, after a whole-brain brainreg
registration (which misplaces barrels by 0.5–1.5 barrels). Per brain: named barrel columns (A1 … E8, Alpha–Delta)
and corrected Allen CCF coordinates in and around the barrel field, a report, and a review page to check and correct
the fits by eye.

Fork of [LanaSmith1313/wS1_barrel_registration](https://github.com/LanaSmith1313/wS1_barrel_registration); changes
in the [releases](https://github.com/abisi/wS1_barrel_registration/releases). Documentation:
[wiki](https://github.com/abisi/wS1_barrel_registration/wiki).

## Install

```bash
pip install .
cp config.example.toml config.toml     # set the paths: brainreg folders, brain table, atlases, work_dir
python -m barrelreg -c config.toml convert-flatmap    # once
python -m barrelreg -c config.toml build-template     # once
```

## Run

```bash
python -m barrelreg -c config.toml
```

Run it, review, run it again, until every brain is decided:

1. **Fit**: four candidate fits per brain (image channels × sharpening), about 1 hour each; one is chosen
   automatically.
2. **Report**: `<work_dir>/<brain>/report/<brain>_report.pdf`, all fits and one figure per probe track.
3. **Review**: the command ends by serving the review page at http://localhost:8000 (remote machine:
   `ssh -L 8000:localhost:8000 <server>`). Per brain: **Use** a fit, **Global is better**, or **Seed** it (click
   barrel centres, **Save and request fit**). Then Ctrl+C.
4. **Rerun**: seeded fits run, the page reopens with them. When every brain is decided, the final export is written
   (`<work_dir>/final/`, optionally each mouse's Anatomy folders).

The chosen fit of each brain is in `<work_dir>/<brain>/`, with the file names of the source repository
(`barrels_corrected_full.tif`, `ccf_field_{0,1,2}.tif`, `h1/metrics.json`).

`profile = "aster"` in `config.toml` reproduces the source repository's fit.

[Workflow](https://github.com/abisi/wS1_barrel_registration/wiki/Workflow) ·
[Review page](https://github.com/abisi/wS1_barrel_registration/wiki/Review-page) ·
[Outputs](https://github.com/abisi/wS1_barrel_registration/wiki/Outputs-and-export) ·
[Metrics](https://github.com/abisi/wS1_barrel_registration/wiki/Metrics) ·
[Methods](https://github.com/abisi/wS1_barrel_registration/wiki/Methods) ·
[Troubleshooting](https://github.com/abisi/wS1_barrel_registration/wiki/Troubleshooting)
