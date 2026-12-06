# Routine STRUCTURED_A3 refresh policy

The project owner adopted this policy on 2026-12-05. The frozen 34-predictor
STRUCTURED_A3 specification is the reference for routine refitting. The
original W16 fit and its scientific qualification record are immutable. Routine
refits that preserve that specification do not repeat the P0–P7 program. The
newest fitted instance that passes routine acceptance and operational
compatibility takes precedence for production use.

## Initial scientific qualification

The [production qualification plan](../production_qualification_plan.md)
governs initial qualification and substantive changes to the scientific
specification. Its findings belong to the declared reference and evaluation
period. An accepted routine refresh inherits the authorized specification
and its operating limits. Each fitted instance has its own acceptance,
operational activation, and prospective evidence records.

## Routine fit acceptance

1. Identify the latest acceptable observation and environmental vintage.
   Verify hashes, schema, coordinates, duplicate and revision handling,
   temporal coverage, grid and node order. Document an accepted provisional
   cutoff and its reporting limitations when applicable.
2. Refit the unchanged specification in an isolated run root. Preserve the
   response, all 34 predictors and their transforms and order, the scaling
   rules, 25 × 25 km domain, ISO weeks, strict history cutoffs, theta, penalty,
   objective, and optimizer settings. The fitted scaling parameters are
   specific to that instance.
3. Require convergence and finite parameters and predictions. Validate
   causal-history cutoffs, predicted occurrence, conditional count and
   unconditional count products, GeoTIFFs, and complete source and product
   manifests. Record a reproducible source, code, and software identity.
4. Compare the candidate against the preceding fitted instance on common
   support. Review calibration, occurrence and count performance, spatial
   residuals, geographic and frontier behavior, and material differences.
   Fitted-period comparisons are descriptive. A material failure requires
   investigation before operational acceptance.
5. Record routine fit acceptance and any limitations. Verify operational
   compatibility and stage activation under the
   [production runbook](../production_runbook.md). Preserve the previous
   production identities and rollback procedure before changing the selector.

## Operational activation

Run focused end-to-end checks for the candidate model and its own training
scaling, issue-time inputs, support and uncertainty provenance, all three
forecast horizons, output schema, and product integrity. Preserve E0
`L(T)=T-1`, causal history, and the established three-week averaging where
the operational product defines it. Model-dependent references must be
applicable to the selected fit. A new P0–P7 campaign is unnecessary for a
refit that meets these requirements.

Routine execution and bounded technical decisions use approved execution
governance. Escalate material validation failures, unresolved input semantics,
substantive scientific changes, and mandatory security requirements. An
activation blocker leaves the existing production selection in place. Retain
prior fitted instances with provenance and rollback evidence.

## Independent scientific monitoring

Register issue-time forecasts before outcomes are available, track target
maturity, and evaluate eligible forecasts against prespecified baselines.
Monitor calibration, occurrence and count performance, residual spatial
autocorrelation, geographic transfer, frontier behavior, uncertainty and
extrapolation. Keep the fit acceptance and monitoring records separate.
Material deterioration can trigger a separately governed investigation
or architecture reassessment. Monitoring alone does not change a model,
threshold, deployment, or acceptance rule.

### Fitted-period cartography

The full-fit product workflow publishes the three
[canonical figure extents](../../analysis/structured_a3_fullfit/README.md#canonical-fitted-period-maps)
to a versioned figure directory with a source-bound manifest. The same
Atlas launcher can render a completed refresh from its archived predictions
and GeoTIFFs. Observation-context products remain on Atlas.
