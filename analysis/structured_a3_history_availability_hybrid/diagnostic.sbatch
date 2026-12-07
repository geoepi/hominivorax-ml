#!/bin/bash
set -euo pipefail
umask 027
repo=$1
out=$2
cd "$repo"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export STGNN_R_LIBS_USER=/project/disease_ecology/STGNN-r-lib:/home/john.humphreys/R/x86_64-pc-linux-gnu-library/4.4
source hpc/env_r.sh
python=/project/disease_ecology/STGNN-python-venv/bin/python
code="$repo/analysis/structured_a3_history_availability_hybrid"
export PYTHONPATH="$repo/scripts:$repo/analysis/structured_a3_persistent_history:$code"
"$python" -B -m unittest discover -s "$repo/analysis/p6_production_hardening/scripts" -p 'test_p6*py' -v
"$python" -B -m unittest discover -s "$code" -p 'test_*.py' -v
"$python" -B "$code/w50.py" "$out"
