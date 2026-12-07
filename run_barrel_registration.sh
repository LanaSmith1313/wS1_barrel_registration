#!/bin/bash
# Run the whole barrel registration for one or more brains:
#   flatmap crop + template (once per work_dir, skipped if present)
#   -> fit both hemispheres
#   -> summary.csv + contact sheet over every brain with results
#   -> overview figures, and cells -> CCF for brains with detections in cells_dir
#
# Usage: bash run_barrel_registration.sh [settings.toml] BRAIN [BRAIN ...]
#        bash run_barrel_registration.sh config.toml MS261 MS262
#        bash run_barrel_registration.sh MS261                       (no .toml: config.toml)
#        PYTHON=/path/to/python bash run_barrel_registration.sh ...  (a specific interpreter)
set -euo pipefail
C=config.toml
if [[ ${1:-} == *.toml ]]; then C=$1; shift; fi
[ $# -ge 1 ] || { echo "usage: bash run_barrel_registration.sh [settings.toml] BRAIN [BRAIN ...]"; exit 1; }
[ -f "$C" ] || { echo "no settings file $C (copy config_example.toml to config.toml and edit it)"; exit 1; }
P=${PYTHON:-python}
R() { "$P" -m barrelreg -c "$C" "$@"; }

WORK=$("$P" -c "from barrelreg.config import Config; print(Config('$C').work_dir)")
CELLS=$("$P" -c "from barrelreg.config import Config; print(Config('$C').cells_dir)")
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
    if [ -n "$CELLS" ] && { [ -f "$CELLS/$b/downsampled.points" ] || [ -f "$CELLS/$b/ch1.csv" ]; }; then
        WITH+=("$b")
    else
        WITHOUT+=("$b")
    fi
done
if [ ${#WITH[@]} -gt 0 ]; then echo "== export with cells: ${WITH[*]}"; R export "${WITH[@]}"; fi
if [ ${#WITHOUT[@]} -gt 0 ]; then echo "== export, no cells: ${WITHOUT[*]}"; R export --no-cells "${WITHOUT[@]}"; fi
