#!/bin/bash
# Full barrel registration for one or more brains, from the brainreg output:
# flatmap crop + template (once per work_dir, skipped if present) -> fit both hemispheres
# -> summary.csv + contact sheet over every brain with results -> overview figures, and cells -> CCF for brains
# with detections. barrelreg only reads the anatomy channel (ch0) to fit, so the fit is the same for every brain;
# what differs is the export: brains with a detection folder (<cells_dir>/<ID>/downsampled.points or ch1.csv) get
# their cells mapped, brains without (e.g. the Neuropixels brains, whose tracks are read by the figure code from
# barrels_corrected_full.tif) get the barrel volumes and figures only.
# Usage: bash run_barrel_registration.sh cell_distribution.toml MS261 MS262     (settings file, then brains)
#        bash run_barrel_registration.sh neuropixels.toml AB156
#        bash run_barrel_registration.sh MS261                                     (no .toml: cell_distribution.toml)
#        PYTHON=/path/to/python bash run_barrel_registration.sh ...                (a specific interpreter)
set -euo pipefail
cd "$(dirname "$0")"
C=cell_distribution.toml
if [[ ${1:-} == *.toml ]]; then C=$1; shift; fi
[ $# -ge 1 ] || { echo "usage: bash run_barrel_registration.sh [settings.toml] BRAIN [BRAIN ...]"; exit 1; }
[ -f "$C" ] || { echo "no settings file $C"; exit 1; }
P=${PYTHON:-python}
R() { $P -m barrelreg -c "$C" "$@"; }

read -r WORK CELLS <<< "$($P -c "from barrelreg.config import Config; c = Config('$C'); print(c.work_dir, c.cells_dir)")"
echo "== settings $C, results in $WORK"
if [ ! -f "$WORK/flatmap_atlas_crop.npy" ] || [ ! -f "$WORK/flatmap_atlas_crop_lo.npy" ]; then
    echo "== flatmap crop (once, ~5 min)"; R convert-flatmap
fi
if [ ! -f "$WORK/template.npz" ]; then
    echo "== template (once, ~2 min)"; R build-template
fi
echo "== fit"
R run "$@"
echo "== summary (every brain with results)"
R summarize
WITH=(); WITHOUT=()
for b in "$@"; do
    if [ -f "$CELLS/$b/downsampled.points" ] || [ -f "$CELLS/$b/ch1.csv" ]; then WITH+=("$b"); else WITHOUT+=("$b"); fi
done
if [ ${#WITH[@]} -gt 0 ]; then echo "== export with cells: ${WITH[*]}"; R export "${WITH[@]}"; fi
if [ ${#WITHOUT[@]} -gt 0 ]; then echo "== export, no detections in $CELLS: ${WITHOUT[*]}"; R export --no-cells "${WITHOUT[@]}"; fi
