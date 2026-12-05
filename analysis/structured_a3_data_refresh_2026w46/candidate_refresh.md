# STRUCTURED_A3 W46 candidate refresh

`STRUCTURED_A3_2026W46` completed on 2026-12-05 with disposition
`CANDIDATE_READY_FOR_REVIEW_NOT_PRODUCTION_QUALIFIED`. The fitted window runs
from 2025-W01 through 2026-W46 and covers 983,626 node-weeks on 10,037 canonical
25 × 25 km nodes. W46 is project-owner authorized and provisional. Reporting
completeness remains uncertified. See the [input resolution](input_resolution.md)
and the preserved [original input audit](README.md).

## Fit and product validation

The candidate retains all 34 predictors and frozen transformations and scaling
rules. Both the Bernoulli occurrence and zero-truncated negative-binomial count
optimizers converged in 26 and 112 iterations, respectively. The fit used the
fixed theta `0.7018903965556372`, penalty `0.01`, and
`exact_joint_hurdle_nll`. The causal audit checked all 983,626 rows and found
zero missing cutoffs, duplicate node-weeks, nonfinite feature values, or uses
of same-week or future detections. The response includes 22,526 positive
node-weeks and 60,755 recorded detections.

Independent checks confirmed finite coefficients and predictions, the frozen
predictor and node order, the product ranges, and the unconditional expected
count identity. All 294 weekly GeoTIFFs matched the corresponding occurrence,
conditional count, and expected count tables at all modeled cells. The complete
inventory contains 349 artifacts, including 300 GeoTIFFs. All inventory
checksums, source hashes, and both master-manifest sidecars verified.

The model SHA-256 is
`6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8`.
The validated products remain on Atlas at
`/project/disease_ecology/STGNN-output/structured_a3_refresh_2026w46_20261203/fullfit_products`.

## Comparison with W44

The comparison uses 963,552 common node-weeks and scores both fits against
the corrected W46 response restricted to that support.

| Descriptive metric | W44 fit | W46 fit |
| --- | ---: | ---: |
| Occurrence Brier score | 0.014547 | 0.014555 |
| Occurrence average precision | 0.464495 | 0.465368 |
| Occurrence calibration slope | 1.2776 | 1.2876 |
| Conditional positive-count MAE | 1.7107 | 1.7033 |
| Conditional positive-count NLL | 1.696323 | 1.696513 |
| Mean joint hurdle NLL | 0.084900 | 0.084953 |
| Observed-to-predicted count ratio | 1.0687 | 1.0861 |
| Mean weekly occurrence residual Moran’s I | 0.1201 | 0.1211 |
| Mean weekly expected-count residual Moran’s I | 0.1449 | 0.1456 |

On common support, the December vintage changed 93 cell-week counts and 14
binary responses, with 41 fewer detections overall. W45–W46 added 1,616
detections. Cross-scoring against both vintages isolates changes in the scored
outcomes from changes in predictions. The fit combines the updated vintage
and the two-week extension, so their separate effects on coefficients remain
unidentified. The coefficient comparison expresses both fits under W44
centering and scaling.

The mean absolute occurrence probability change was 0.000242. The 95th
percentile was 0.001215 and the maximum was 0.3788. Within 25 km of a strictly
prior recorded detection, mean absolute changes were 0.00209 for occurrence
probability and 0.01250 for expected count. More than 500 km away, the
corresponding changes were 0.000039 and 0.000038. The W44 comparison records
results by geography and distance band.

These are fitted-period diagnostics. No independent prospective evaluation,
P1–P7 scientific qualification, or production deployment was performed.

## Atlas execution and isolation

| Stage | Slurm job | Outcome | Elapsed |
| --- | --- | --- | --- |
| Input, canonical grid, and wrapper checks | 21429949 | Completed | 00:00:55 |
| First Task 2A attempt | 21429950 | Stopped before model data were written | 00:00:03 |
| Task 2A environmental bundle | 21429952 | Completed | 00:03:20 |
| Task 2E response | 21429954 | Completed | 00:01:03 |
| Causal features, single full fit, and rendering | 21429956 | Completed | 00:09:12 |
| First independent audit | 21429957 | Graph path error after raster and manifest checks | 00:00:41 |
| Independent product and W44 comparison audit | 21429960 | Completed | 00:00:46 |

The W44 safeguards were ported without W44 research artifacts. The Task 2A
file guard needed its existing R helper loaded, and the R path checks needed
to distinguish absent paths from symlinks. The independent audit initially
looked for the Task 2E graph under the historical Task 2D graph path. The
retry used the Task 2E manifest-verified graph. The completed fit and products
were reused without refitting or regeneration. Atlas reported an MKL module
version switch, correlation warnings during fitted summaries, and missing
PROJ authority data. The raster audit verified CRS parameters and geometry.
Authority-code normalization remained unavailable.

Before and after the run, protected checksums matched for the W16 freeze,
the W29 model, the W44 candidate and master manifests, the production
configuration and deployment manifest, the original observation sources,
and the environmental and static inputs checked. The production checkout
commit matched its recorded identity. The E0 operational availability
contract was preserved. No production inference or deployment was triggered.

The final diff is category D because it ports Atlas safeguards and
exercises the controlled response and candidate fitting workflow. Focused
unittest checks, shell syntax checks, Python compilation, R parsing and path
guard checks, stage manifest checks, and an independent product audit were
performed. Broad package checks and independent scientific qualification
were outside the candidate execution scope.

## Evidence

- [Candidate disposition, optimizer, leakage, and artifact hashes](candidate_validation.json)
- [Task 2A and Task 2E verification, preflights, and job records](execution_manifest.json)
- [Common-support comparison, coefficients, and prediction changes](w44_comparison.json)
- [Weekly residual Moran’s I](weekly_residual_morans_i.csv)
