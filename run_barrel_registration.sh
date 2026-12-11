#!/bin/bash
# Run barrelreg end to end (same as `python -m barrelreg -c config.toml [BRAIN ...]`):
#   profile default: fit -> choose -> reports -> review page (seeded fits and the final export from the page)
#   profile aster:   fit both hemispheres -> summary.csv + contact sheet -> overview figures, and cells -> CCF for
#                    brains with detections in cells_dir
#
# Usage: bash run_barrel_registration.sh [settings.toml] [BRAIN ...]   (no brains: every brain of the settings)
#        bash run_barrel_registration.sh config.toml MS261 MS262
#        PYTHON=/path/to/python bash run_barrel_registration.sh ...     (a specific interpreter)
set -euo pipefail
C=config.toml
if [[ ${1:-} == *.toml ]]; then C=$1; shift; fi
[ -f "$C" ] || { echo "no settings file $C (copy config_example.toml to config.toml and edit it)"; exit 1; }
exec "${PYTHON:-python}" -m barrelreg -c "$C" "$@"
