# User verification and optional seeding

A web page for every brain: compare the candidate fits, decide which one to use, and click seeds for brains that
need a seeded fit. The decision is made by eye; the metrics only guide it ([metrics.md](metrics.md)).

![Compare fits](figures/review_compare.png)

## Opening the page

`python -m barrelreg -c config.toml` builds the page and serves it while brains are left to decide;
`python -m barrelreg -c config.toml review` only builds and serves it. Open http://localhost:8000 in a browser.
Stop the server with Ctrl+C.

If barrelreg runs on a remote machine, the page is served there. Forward the port from your own computer first, then
open the same address on your computer:

```bash
ssh -N -L 8000:localhost:8000 user@remote-machine
```

The command prints this line with the machine's name filled in. Another port: `review --port 8001` (and the same
number in the ssh line).

- The page lives in `<work_dir>/review/`; decisions, seeds and requests are saved in
  `<work_dir>/review/db/<collection>/<brain>.json`, so they survive a restart.
- Opened as a plain file (`file://…`) it cannot load its data; it must be opened through the server. The server needs
  only the Python standard library.

## Layout

**Header**: progress (brains decided / all) and four filters.

![Brain list](figures/verification/03_brain_list.png)

| Filter | Shows |
|---|---|
| **To decide** | brains without a decision, or with fits newer than their decision ("new fits" tag) |
| **wS1 probe** | brains with a probe track targeted to wS1 (red dot; needs `[tracks] insertions`) |
| **Seeding** | brains without a passing fit (candidates for seeding) |
| **All** | every brain |

Each brain in the list shows its decision (`local` / `global` / `redo`), "new fits", and "requested" / "fitting"
while a seeded fit is pending.

**Probe banner** (top of a brain): for each probe track crossing L4 in the barrel field, the barrel it lands in under
the whole-brain registration and under each fit; "The fits disagree" when they differ.

## Compare fits

![Fits table](figures/verification/11_fits_table_MH030.png)

**Image.** Fit A in cyan, fit B dashed orange, the whole-brain registration dashed white ("global" checkbox), barrel
names ("names"). Probe tracks are rings at their L4 crossing (red = wS1 target). Scroll to zoom, drag to pan, "Reset
view". The background is the fit's own L4 slab, or the slab per channel band-passed (`band`, barrels bright) or
background-flattened (`clean`).

**Two fits.** Choose A and B in the table (keys `1`–`9` for A, `shift`+number for B). "A + B" overlays them; "Flicker
A/B" (key `f`) alternates them, which shows small shifts better; hold `space` to show B.

**Table.** One row per fit: matched barrels, contrast, leave-one-out error, seed residual and the probe's barrel
([metrics.md](metrics.md)). Best value per column in green, failing contrast (< 0.30) in red; the small number after
Match is the gain over the best automatic fit. Tags: `seeded`, `sharpened`, `your pick`, `new` (made after your
decision). The last row is the whole-brain registration.

**Decision** (saved at once):

| Button | Key | Means |
|---|---|---|
| Use A: *fit* | `p` | this fit is right (`use_local`) |
| Global is better | `g` | keep the whole-brain registration (`use_global`) |
| Redo | `r` | no fit is right yet (`redo`) |

A note can be saved with the decision. A note written for an earlier decision is shown struck through and is not
carried over unless "Keep it" is clicked. "Seed this brain →" opens the Seed view.

**How to judge a fit**, in order of weight:

1. The outlines sit on the bright barrels of the slab image, including at the edge of the field.
2. Rows are in order (A dorsal … E ventral, arcs 1… posterior to anterior) and the straddlers (Alpha–Delta) are behind
   arc 1. A fit shifted by one row can still have good numbers.
3. Fits with different settings agree (same probe barrel).
4. The metrics, as a guide only: more matched barrels, contrast ≥ 0.3 (good fits ≥ 0.6), low leave-one-out error.
5. For seeded brains, the fit follows your clicks.

## Seed

![Seed](figures/review_seed.png)

**Image controls.** The image is on the template's flat grid, so a click is a flat-grid position.

| Control | Key | Options |
|---|---|---|
| Version | `1`–`6` | `band` (barrels bright), `L4spec` (L4 minus L2/3 and L5, for damaged brains), `pct25`, `septa` (dark septa lines), `clean`, `raw` |
| Channel | `c` | ch0, ch1, ch0+1 (geometric mean) |
| Slab | `[` `]` | `mean` of the L4 slabs, `auto` (per region the depth with the strongest barrel texture), fixed −150 … 0 µm |
| Sharpen | `h` | off, or the `sharpen` amounts of the config |

![Sharpened seed image](figures/verification/05_seed_sharpened.png)

**Clicking.** The panel names the next barrel to click (Alpha, Beta, Gamma, Delta, then A1, B1, C1, D1, E1, C2, D2,
E2, C3, E3). Click its centre. Any other barrel can be chosen from the list; `s` skips, `u` undoes, drag a ring to
move it, ✕ deletes it.

![Seed panel](figures/verification/06_seed_panel.png)

**Preview.** From 3 seeds, green outlines show the average atlas barrel map scaled, rotated and shifted as one piece
onto the clicks (the placement the seeded fit starts from). Each seed's number is how far that placement lands from
the click: how much this brain's shape differs from the average atlas, which the fit then corrects. The clicks are
taken as ground truth.

**Saving.** "Save seeds" (from 3 seeds) or "Save and request fit". Aim for 5–15 seeds spread over the whole field,
not all in one row; the straddlers and arc 1 constrain rotation and scale best.

**Seeded fit.** While the server runs, a requested fit starts in the background: one seeded candidate per channel and
sharpening amount (`seeded_ch0`, …), about 5 min each. The brain shows "fitting", then its new candidates appear under
Compare fits and it returns to **To decide**. Logs: `<work_dir>/review/logs/<brain>_seeded.log`. Requests made while
no server runs are fitted by the next run of the command.

![Seed view, plain images](figures/verification/07_seed_AB126.png)

## Export

When every brain is decided (use a fit, or global), *Export final results* appears in the header and writes
`<work_dir>/final/` ([outputs.md](outputs.md#final-export)). The command does the same when it is run with every
brain decided.

## Keys

| Key | Action |
|---|---|
| `1`–`9` / `shift`+number | fit A / fit B (Compare); image version (Seed) |
| `f`, hold `space` | flicker A/B, show B |
| `p`, `g`, `r` | use A, global is better, redo |
| `c`, `[` `]`, `h` | channel, slab, sharpen (Seed) |
| `s`, `u` (or Ctrl+Z) | skip, undo (Seed) |
| `t` | switch between Compare fits and Seed |
| `j` / `k` (or ↓ / ↑) | next / previous brain in the list |
