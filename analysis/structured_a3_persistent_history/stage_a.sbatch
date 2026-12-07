#!/bin/bash
set -euo pipefail
repo=$1
out=$2
shift 2
cd "$repo"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export STGNN_R_LIBS_USER=/project/disease_ecology/STGNN-r-lib:/home/john.humphreys/R/x86_64-pc-linux-gnu-library/4.4
source hpc/env_r.sh
python=/project/disease_ecology/STGNN-python-venv/bin/python
export PYTHONPATH="$repo/scripts"
if [[ "$*" != "--render-only" ]]; then
    "$python" -B -m unittest discover -s analysis/p6_production_hardening/scripts -p 'test_p6*py' -v
    "$python" -B analysis/structured_a3_persistent_history/stage_a.py "$out" "$@"
fi
Rscript analysis/structured_a3_persistent_history/render_stage_a.R "$out" \
    analysis/p7c_figure_refinement/results/boundaries/study_states_wgs84.csv "$out/figures"
"$python" -B analysis/structured_a3_persistent_history/finalize_stage_a.py "$out"
