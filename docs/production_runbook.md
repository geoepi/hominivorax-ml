# STRUCTURED_A3 P6 operational runbook

This runbook governs issue-time inference and versioned activation of
accepted `STRUCTURED_A3` fits under the
[routine refresh policy](current/routine_model_refresh.md). The
[versioned P6 contract](current/p6_fitted_instances.md) separates the immutable
scientific specification, the selected fitted instance, and the readiness of
each issue week. Atlas currently selects W46 for P6 and no-refit scoring.
Confirm code, configuration, selector, and model identities before inference.

## Routine refresh activation

1. Start from an accepted fit and independently verify its model digest,
   input vintage, scaling parameters, source and product manifests, and
   output schema. Preserve the immutable W16 scientific reference.
2. Stage a versioned operational release, configuration, and model-dependent
   references in a separate location. Test the actual production entrypoint
   with that release. Verify model, support and uncertainty provenance;
   document any uncertainty fields explicitly unavailable under the existing
   output contract. Verify one complete run for h=1–3 with the accepted
   issue-time environment, causal history, and applicable aggregation. A
   readiness report alone does not exercise the support and output stages.
3. Record the active selector and consumer, previous code version, configuration
   and deployment manifest checksums, previous model identity, and rollback
   location. Make the switch only after stage verification passes and the
   existing selector can be updated reversibly as one coherent release.
4. Verify the resolved model and configuration from the invoking environment
   after the switch and record activation time, model SHA-256, and verification
   outcome. Retain the previous release, fitted artifacts, and manifest.
   Restore the saved selector on a failed switch verification.

## Routine preflight

From the checkout selected by Atlas, run
`analysis/p6_production_hardening/scripts/p6_production.py --mode preflight`
with `--atlas-config`, a new run ID and output root, and the requested issue
week. Supply issue receipts through the registered production directory.
Review `input_readiness.json` for the selected instance, E0 reference,
required products, actual history cutoff, support and uncertainty provenance,
and all three targets. A blocked issue keeps its selected model and produces
no forecasts. The active E0 contract still requires the common T−1 week.
Older complete holdings can inform a readiness diagnosis. The
[environmental latency evidence](../analysis/structured_a3_environmental_latency/evidence.md)
records the simulated proxy results and availability limitations.
Historical replay uses an explicitly separate configuration or receipt and
output directory.

## Normal inference run

Use `--mode production` with the same declared inputs after successful
preflight. The command verifies the frozen artifact and contracts, builds E0,
validates spatial/temporal inputs, runs inference, recomputes P4 support,
validates the stable output schema, and writes an immutable run directory. It
does not update the model or the active deployment pointer. The terminal state
is `RUN_COMPLETE`; the embedded status may indicate warnings. Do not copy or
rename a completed run into the canonical root.

## Verification and historical replay

Use `--mode verify --output-root <completed-run> --config <config>` to check the
manifest/config hash, output checksum, schema, row count, support classes, and
completion markers. Verification is read-only.

Use `--mode replay` with a separate output root for reproducibility or
operational testing. Replay is labeled `HISTORICAL_REPLAY`, preserves source
timestamp/history-cutoff limitations, and is not prospective evidence. Never
use a replay root as the production root.

## Warnings, blockers, and recovery

`CAUTION_SUPPORT`, `EXTRAPOLATIVE_SUPPORT`, `PARTIAL_UNCERTAINTY`, and
`REVIEW_REQUIRED` remain visible in output and monitoring records. Missing
inputs, future-dated or unknown-vintage environmental inputs, an E0 reference
other than `T-1`, invalid grids, schema changes, model/support hash mismatch,
and history cutoffs after the issue week block prospective operation. No stale
or newer environmental state may be silently substituted.

Inspect `status.json`, `failure.json`, and stage directories after an
interrupted run. Preserve the original logs and increment `--attempt`. Resume
only when run ID, configuration, model, and input identity match. A completed
root is immutable. A duplicate completed identity returns
`DUPLICATE_COMPLETED_RUN`; checksum failures require a separate review, not an
in-place repair.

## Delayed outcomes and rollback

When outcomes mature, populate the separate delayed-outcome evaluation
template keyed by run ID, issue week, target week, horizon, and canonical cell.
Write a new evaluation artifact; do not edit prediction files or the original
run manifest. A revised environmental product may be used only in an explicit
replay. Rollback verifies the current and archived selector hashes before restoring
the previous Atlas selector with `p6_release.py rollback`. Use the archived
manifest and previous checkout associated with that selector. Re-run the
no-refit resolver and the applicable inference preflight before use. The
[W46 activation record](../analysis/structured_a3_data_refresh_2026w46/p6_activation.md) records the archive
location and hashes. A warning never triggers automatic rollback or retraining.
