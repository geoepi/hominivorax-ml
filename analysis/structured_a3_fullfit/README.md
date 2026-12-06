# Structured A3 interpretation visual revisions

This directory contains visualization-only revisions for the persisted Structured A3 full-fit products. The scripts read existing coefficient, permutation-importance, effect-response, seasonality, and weekly GeoTIFF artifacts; they do not refit the model or alter numerical products.

Run on Atlas with:

```bash
sbatch analysis/structured_a3_fullfit/scripts/run_interpretation_revised.sbatch
```

The renderer writes revised figures, compact tables, animation QA, and GIFs under `/project/disease_ecology/STGNN-output/structured_a3_fullfit/interpretation_revised/`. `animate_prediction_geotiffs.R` is reusable for occurrence, conditional-count, and expected-count GeoTIFF directories. GIFs use the local dependency-free PNG-to-GIF helper; MP4 is generated only when `ffmpeg` is available.

## Full-fit production products

# STRUCTURED A3 full-fit products

This workflow fits the frozen 34-predictor STRUCTURED A3 hurdle model to all
complete predictor-supported response weeks beginning at 2025-W01, then writes
descriptive node predictions, canonical-grid GeoTIFFs, interpretation tables
and figures, nowcast PDFs, and a compact report.

The scientific specification is not changed by this workflow. The fit uses
fixed `theta = 0.7018903965556372`, penalty `0.01`, and objective
`exact_joint_hurdle_nll`. Detection-history features are checked for strictly
prior response use before fitting.

## Execution

On Atlas, submit:

```bash
cd /project/disease_ecology/STGNN
sbatch analysis/structured_a3_fullfit/scripts/run_fullfit_products.sbatch
```

The stages are restartable. The Python `fit` stage produces the model,
weekly Parquet archive, summaries, and interpretation-ready tables. The R
renderer skips existing weekly GeoTIFFs, regenerates missing/failed spatial
products, and produces the map/PDF/plot outputs. The Python `finalize` stage
updates checksums, the master artifact manifest, and the Markdown report.

The output root is:

```text
/project/disease_ecology/STGNN-output/structured_a3_fullfit/
```

Weekly rasters use the exact canonical mask and persisted node-to-cell mapping;
cells outside the 10,037-node domain are explicit NoData. The nowcast period is
the latest six complete supported weeks. Its layout is the established Task
3E exact-cell continuous map design documented in `docs/V2A_MAP_FIGURES.md`
and `scripts/task3e_raster_outputs.R`, adapted to Structured A3 full-fit
predictions. Every PDF is labeled descriptive and non-validation.

## Canonical fitted-period maps

Successful full-fit refreshes publish a separate `<fullfit_root>_cartography_v2`
figure directory. On Atlas, regenerate figures from a completed fit with the
visualization-only launcher. The output parent must already exist.

```bash
sbatch analysis/structured_a3_fullfit/scripts/run_cartography.sbatch \
  --input-root /path/to/completed/fullfit_products \
  --output-root /path/to/a/new/cartography_v2
```

The shared [cartographic specification](scripts/cartographic_style.R) uses the
W44 six-stop blue palette from near-white to deep blue. White areas are
outside modeled cells. Gray marks missing modeled values. Original projected
cell footprints are transformed for display and clipped to each frame.
Focal membership uses geographic cell centroids and inclusive bounds.

| Extent | Frame | Weekly dimensions | Six-week arrangement |
| --- | --- | --- | --- |
| Full domain | Complete GeoTIFF bounds in its native CRS | 8 × 7 in | 3 columns × 2 rows |
| Mexico–Texas border corridor | EPSG:4326, −107.5 to −96° longitude, 24 to 33° latitude | 8.5 × 6.5 in | 3 columns × 2 rows |
| U.S.–Mexico border corridor | EPSG:4326, −118 to −96° longitude, 24 to 35° latitude | 10 × 6 in | 2 columns × 3 rows |

Country and coastal outlines come from the Atlas Natural Earth shapefiles.
The full-domain view uses Natural Earth state outlines. Focal maps use the
P7C WGS84 state boundary derivative referenced by the W50 maps. Focal maps use true north arrows and
distance scale bars. The international boundary is checked against the
expanded frame. The Mexico–Texas frame retains the historical 1,689 node IDs.

Occurrence maps use a linear 0–1 probability scale. Conditional and
unconditional count maps use linear scales from zero to each metric's
full-domain maximum across the fitted archive. The enhanced six-week
occurrence and expected-count companions apply `log1p(value / median_positive_value)`
with labels in the original probability or recorded-count units. Identical metric scales apply
across weeks, extent, and animation frames within a fitted instance.

The output includes weekly surfaces for the latest six complete weeks,
six-week summaries, fitted-period progression snapshots, animated GIFs,
separate recorded-count context maps, and eight revised interpretation
figures. Full-domain animations also cover the fitted period. Static figures are PDF and PNG. Keep observation-context figures
on Atlas. The figure manifests store source and output checksums, grid
membership, geographic frames, scales, week selections, and figure
inventory. `grid_value_qa.csv` records comparison against the original
float32 GeoTIFFs. The existing full-fit files and master manifest remain
in the input directory.
