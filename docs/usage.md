# Usage

## Terms

| Term | Meaning |
|---|---|
| **brain** | one cleared brain, named by its brainreg folder (e.g. `AB164`). A mouse can have several brains (re-imaged). |
| **hemisphere** | brainglobe value 1 = left, 2 = right |
| **whole-brain registration** | brainreg to an atlas with Allen region IDs. Places barrels to within about 0.5–1.5 barrels. |
| **fit** | the atlas barrel map fitted onto the barrels seen in the brain's own L4 |
| **candidate** | one fit of a brain with given settings (`ch0`, `ch1_sharp1`, `seeded_ch0`, …), in `<work_dir>/<brain>/candidates/<name>/` |
| **decision** | per brain: `use_local` (a chosen candidate), `use_global` (keep the whole-brain registration) or `redo` |
| **seeds** | barrel centres clicked on the flat L4 image; they replace the automatic search. Taken as ground truth. |
| **slab** | the thin layer of tissue at L4 depth flattened into the 2D L4 image. Its depth is given relative to the detected L4 bottom (µm, negative = above). |
| **flat grid** | the 2D template plane (10 µm pixels, `[row, col]`) of the barrel map, the L4 images and the seeds |

## Settings

Every setting is explained in the comments of [`config_example.toml`](https://github.com/LanaSmith1313/wS1_barrel_registration/blob/main/config_example.toml); only `[paths] brainreg`
and `work_dir` are required. The settings of the paper are in [`examples/`](https://github.com/LanaSmith1313/wS1_barrel_registration/tree/main/examples). Command-line options
override two of them: `-j/--jobs` and `--threads`.

## What one run does

```bash
python -m barrelreg -c config.toml                 # every brain found
python -m barrelreg -c config.toml AB164 MH030     # or some brains
```

The command can be stopped and run again at any time; it does only what is missing.

**Profile `default`**, per brain:

1. **Fit** the missing candidates: one per image channel × `sharpen` amount (`ch0`, `ch0_sharp1`, `ch1`,
   `ch1_sharp1`), each about 1 hour on one core per hemisphere; `jobs` run in parallel (15–30 GB RAM each).
2. **Choose** a fit automatically: the passing candidate (contrast ≥ 0.30 on every hemisphere) with the highest
   contrast averaged over the channels. A decision made on the page overrides it. `chosen.json` says which and why.
3. **Report** (PDF per brain, [outputs.md](outputs.md#report)) and `summary.csv`.
4. **Verification page**, served while brains are left to decide; seeded fits requested there run in the background
   ([verification.md](verification.md)).
5. **Final export** once every brain is decided ([outputs.md](outputs.md#final-export)).

**Profile `aster`** (the original method): one fit per brain and hemisphere, about 9 min each, then `summary.csv`,
the contact sheet, overview figures and, for brains with detected cells, the cell tables. No candidates, report or
page. How the two differ: [how_it_works.md](how_it_works.md#profile-default).

## Single steps

`python -m barrelreg -c config.toml <step> [brains]`:

| Step | Does |
|---|---|
| `fit` | missing fits: candidates (default) or one fit per brain (aster); `--force` refits |
| `refit` | seeded fits for pending requests from the page |
| `report` | reports (`--force`: all) |
| `review` | build and serve the page (`--no-serve`: build only; `--port`) |
| `finalize` | final export of the decided brains |
| `summarize` | `summary.csv`, contact sheet |
| `export` | overview figures, cells → CCF |
| `run B [--hemisphere h]` | one fit with the settings in the environment (`BARRELREG_*`; used by the pipeline per candidate) |
| `convert-flatmap`, `build-template` | rebuild the shipped template from the Blue Brain flatmap (`[paths] flatmap_nrrd`); the new one is written to `work_dir/template.npz` and used instead |

`run_barrel_registration.sh [config.toml]` runs the command with the given config.
