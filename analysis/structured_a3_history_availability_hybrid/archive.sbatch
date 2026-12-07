#!/bin/bash
set -euo pipefail
umask 027
repo=$1
out=$2
phase=$3
cd "$repo"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python=/project/disease_ecology/STGNN-python-venv/bin/python
code="$repo/analysis/structured_a3_history_availability_hybrid"
export PYTHONPATH="$repo/scripts:$repo/analysis/structured_a3_persistent_history:$code"
case "$phase" in
    prepare) exec "$python" -B "$code/archived.py" "$out" --prepare "$4" ;;
    origin) exec "$python" -B "$code/archived.py" "$out" --index "$SLURM_ARRAY_TASK_ID" ;;
    aggregate)
        "$python" -B "$code/review.py" "$out"
        export STGNN_R_LIBS_USER=/project/disease_ecology/STGNN-r-lib:/home/john.humphreys/R/x86_64-pc-linux-gnu-library/4.4
        source hpc/env_r.sh
        exec Rscript "$code/assessment_figures.R" "$out"
        ;;
    *) exit 2 ;;
esac
