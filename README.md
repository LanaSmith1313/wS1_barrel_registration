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

**Requirements**: Python ≥ 3.11 and a [brainreg](https://brainglobe.info/documentation/brainreg/index.html) output
folder per brain (10 or 20 µm, any atlas with Allen region IDs); about 15–30 GB RAM and 1 hour per fit.

## Install

```bash
pip install .
```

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
(brains to include, fit options, probe tracks, copying results elsewhere) are listed in `config.example.toml`.

## Run

```bash
python -m barrelreg -c config.toml
```

This one command does everything and can be stopped and run again at any time; it continues where it stopped:

1. **Fit.** For each image channel, with and without sharpening, it finds the barrels in the brain, matches them to the
   atlas barrels and warps the barrel field volume onto them: one candidate fit each.
2. **Choose and report.** The best candidate is chosen automatically, and each brain gets a PDF report.
3. **Review.** The review page opens at http://localhost:8000 (on a server: `ssh -N -L 8000:localhost:8000 <server>`).
   For each brain, accept a fit, keep the whole-brain registration, or click a few barrel centres to request a seeded
   fit. Seeded fits run in the background and appear on the page when ready.
4. **Export.** When every brain is decided, click *Export final results* on the page.

## Output

For each brain, in `<work_dir>/<brain>/`, on the grid of the brainreg downsampled image (sample space):

- `barrels_corrected_full.tif`: atlas barrel of each voxel (the atlas annotation brought into the sample)
- `ccf_field_{0,1,2}.tif`: corrected Allen CCF coordinates of each voxel of the barrel field volume (sample to atlas,
  same convention as brainreg's `deformation_field_{0,1,2}.tiff`)
- `h1/metrics.json`: fit quality
- `report/<brain>_report.pdf`: report

`<work_dir>/final/final_registration_table.csv` lists the decision for every brain.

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
