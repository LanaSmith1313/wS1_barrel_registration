# barrelreg

Refines the registration of the barrel field in cleared light-sheet mouse brains. It starts from a whole-brain
[brainreg](https://github.com/brainglobe/brainreg) registration, fits the atlas barrel map onto the barrels visible in
the brain's own layer 4, and gives every voxel of the barrel field a barrel column and a corrected Allen CCF position.
Fits are checked by eye on a web page and can be redone from a few clicked barrel centres.

![example](figures/example_AB164.png)

Barrels of the whole-brain registration (dashed) and after refinement (solid), in a flattened view of the barrel field
(white ellipses: barrels detected in the brain), and the refined barrel columns in a coronal section.

## Quick start

```bash
git clone https://github.com/LanaSmith1313/wS1_barrel_registration.git
cd wS1_barrel_registration
pip install .
```

```toml
# config.toml
[paths]
brainreg = "/data/brains/{brain}/registration"   # one brainreg output folder per brain
work_dir = "/data/barrelreg"
```

```bash
python -m barrelreg -c config.toml
```

The command fits every brain, writes a report per brain, and serves the verification page at
http://localhost:8000. Installation, input and the full walkthrough are in the
[README](https://github.com/LanaSmith1313/wS1_barrel_registration#readme).

## Pages

| | |
|---|---|
| [Usage](usage.md) | terms, settings, what a run does, single steps |
| [How it works](how_it_works.md) | the method, and how profile `default` differs from `aster` |
| [Verification and seeding](verification.md) | the verification page and seeded fits |
| [Metrics](metrics.md) | every quality number and its thresholds |
| [Outputs](outputs.md) | output files, report, final export, using the results |
| [Troubleshooting](troubleshooting.md) | known problems and what to try |
