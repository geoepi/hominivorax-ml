#!/usr/bin/env bash
#SBATCH --job-name=structured-a3-cartography
#SBATCH --account=disease_ecology
#SBATCH --partition=development
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=/project/disease_ecology/STGNN-output/logs/cartography_%j.out
#SBATCH --error=/project/disease_ecology/STGNN-output/logs/cartography_%j.err

set -euo pipefail
cd "${STGNN_REPOSITORY_ROOT:-${SLURM_SUBMIT_DIR:-$PWD}}"
module purge
module load udunits proj geos/3.12.1 gdal/3.8.5 intel-oneapi-mkl/2023.2.0 r/4.4.3
export R_LIBS_USER="${STGNN_R_LIBS_USER:-/project/disease_ecology/STGNN-r-lib:/home/john.humphreys/R/x86_64-pc-linux-gnu-library/4.4}"
Rscript --vanilla analysis/structured_a3_fullfit/scripts/render_cartography.R "$@"

