# P6 fitted instances and issue-time inputs

The supported scientific specification is the immutable
[STRUCTURED_A3 freeze](../production_model_freeze.md). Fit acceptance,
active selection, and readiness for a requested issue week are separate
records. An unsuccessful readiness check leaves the selected model in place.
The runner does not search earlier fitted instances.

## Versioned selection

The protected Atlas YAML contains a `p6_inference_config` path and SHA-256.
That P6 file identifies one fitted-instance manifest by checksum. The manifest
binds the accepted instance to its fitted artifact, architecture, training
horizon, source vintage, saved scaling, and support and uncertainty methods.
The artifact contains the coefficients and predictor schema. The loader
requires model-specific acceptance evidence and verifies the immutable
scientific specification, frozen feature order and transformations, fixed
theta, penalty, objective, fitted dimensions, convergence and finite
parameters. W16 retains the historical P6 interface and qualification record.

Use the versioned production checkout selected by the Atlas YAML and pass that
selector explicitly. Resolve the model without opening an issue or writing
outputs.

```bash
python analysis/p6_production_hardening/scripts/p6_production.py \
  --mode resolve --atlas-config /project/disease_ecology/STGNN-production-config/atlas-production.yaml
```

## Prediction bundle and readiness

For `preflight` or `production`, also pass `--issue-week`, `--run-id`, and a
new issue run directory as `--output-root`. The configured receipts directory
holds a JSON file named for each issue week. Publish each receipt as an
immutable record under the release-controlled directory.

- Set `schema_version` to `1` and set `issue_week` to the Monday-based ISO week.
- Under `environment`, identify every frozen environmental predictor by name.
  Each entry records `week`, `available_at_utc`, and `raster` and `sidecar`
  records. Each file record has a `path` and a `sha256`. Production requires
  all 12 T−1 weekly rasters, their complete daily coverage and processing
  identity, and evidence of availability by issue time. The runner checks
  geometry and canonical cell support. E0 copies that one legitimately
  available predictor state to all three horizons. The established E1
  sensitivity uses the separate three-week T−3 to T−1 mean. Age beyond one
  week remains outside the current operational contract. See the
  [environmental latency evaluation](../../analysis/structured_a3_environmental_latency/evidence.md)
  for the numerical results and the distinction between current holdings and
  verified issue-time availability.
- Under `observation_history`, record `cutoff_week`, `available_at_utc`,
  `canonical_nodes_sha256`, and a `classification` file record with path and
  hash. The classifier provides ISO weeks, assigned model node IDs and revised
  domain membership. Issue construction uses only detections through the
  declared cutoff, at or before issue, and advances recency and rolling
  history to each target without future detections.
- Set `replay_only` on historical reconstruction receipts. Replay writes
  separate, explicitly labeled products even when the input vintage was
  available only after the historical issue.

Inference uses canonical static features and extends the fitted seasonal
phase to the three future targets. Target outcome rows are unnecessary.
The run's `input_readiness.json` records selected identity, required and
available environmental products, receipt digest, blocking causes, history
cutoff, support and uncertainty status, and available horizons. A blocked
production request exits with status 2 and produces no forecast. A preflight
can return a blocking report without issuing predictions.

## Support and uncertainty

The P4 range and nearest-neighbor classification rules are specification
dependent. Train-only ranges, scaling and leave-one-out novelty thresholds
depend on the selected instance and its training matrix. Refresh these
references without refitting coefficients. Predictive count intervals depend
on the selected fit's occurrence and count predictions and are recomputed with
the existing exact hurdle distribution.

Temporal-bootstrap parameter uncertainty depends on additional model fits.
The current output contract permits null parameter-uncertainty fields with
`PARTIAL_UNCERTAINTY` and `NOT_COMPUTED_OPERATIONALLY`. These status fields
accompany each refreshed inference row. Archived W16 numeric references
remain tied to W16.
