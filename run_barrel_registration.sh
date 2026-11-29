#!/bin/bash
# Full barrel registration for one or more brains, from the brainreg output:
# flatmap crop + template (once per work_dir, skipped if present) -> fit both hemispheres
# -> summary.csv + contact sheet over every brain with results -> overview figures + cells -> CCF.
# Usage: ./run_barrel_registration.sh MS261 MS262                                 (settings: config.toml)
#        CONFIG=config.allen_AB_MH.toml ./run_barrel_registration.sh AB156       (another settings file)
#        PYTHON=/path/to/python ./run_barrel_registration.sh MS261                (a specific interpreter)
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: $0 BRAIN [BRAIN ...]"; exit 1; }
P=${PYTHON:-python}
C=${CONFIG:-config.toml}
cd "$(dirname "$0")"
R() { $P -m barrelreg -c "$C" "$@"; }

WORK=$($P -c "from barrelreg.config import Config; c = Config('$C'); print(c.work_dir)")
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
echo "== export"
R export "$@"
