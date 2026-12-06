#!/bin/bash
set -euo pipefail
repo=$1
stage=$2
phase=$3
cd "$repo"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python=/project/disease_ecology/STGNN-python-venv/bin/python
code=analysis/structured_a3_persistent_history
case "$phase" in
  prepare)
    "$python" -B "$code/stage_b.py" "$stage" --prepare "$4"
    export STGNN_R_LIBS_USER=/project/disease_ecology/STGNN-r-lib:/home/john.humphreys/R/x86_64-pc-linux-gnu-library/4.4
    source hpc/env_r.sh
    scratch=$(mktemp -d)
    "$python" -B -c 'import json, sys, pandas as pd
entry = json.load(open(sys.argv[1]))["numeric"]["nodes"]
pd.read_parquet(entry["path"], columns=["model_node_id", "lon", "lat"]).to_csv(sys.argv[2], index=False)'       "$stage/inputs.json" "$scratch/nodes.csv"
    Rscript "$code/texas_mask.R" analysis/p7c_figure_refinement/results/boundaries/study_states_wgs84.csv       "$scratch/nodes.csv" "$stage/texas.csv"
    sha256sum "$stage/texas.csv" > "$stage/texas.csv.sha256"
    rm -f "$scratch/nodes.csv"
    rmdir "$scratch"
    ;;
  origin)
    exec "$python" -B "$code/stage_b.py" "$stage" --origin-index "$SLURM_ARRAY_TASK_ID"
    ;;
  aggregate)
    "$python" -B "$code/aggregate_stage_b.py" "$stage"
    export STGNN_R_LIBS_USER=/project/disease_ecology/STGNN-r-lib:/home/john.humphreys/R/x86_64-pc-linux-gnu-library/4.4
    source hpc/env_r.sh
    Rscript "$code/render_stage_b.R" "$stage"
    ;;
  *)
    exit 2
    ;;
esac
