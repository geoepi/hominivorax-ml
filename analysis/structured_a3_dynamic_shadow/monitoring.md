# Prospective monitoring protocol

Before outcome access, freeze the primary cohort to registered prospective E0-DYNAMIC issues under the [P6 issue-time contract](README.md). Retain every attempted issue in the coverage assessment. Report how many were blocked by environment, history, model or provenance, the delays from week end to acquisition and validation, and the overlap in eligibility with exact T−1 E0. Keep historical replays out of the prospective performance cohort.

Retain the nominal issue and target weeks alongside generation and registration times, the actual input information cutoff, and lead to each target at registration. Track observation-history and environmental ages separately. Identify issues generated before their nominal timestamp and report their coverage and actual leads explicitly. Review actual lead and information-cutoff comparability before pooling these issues for any adoption assessment.

Score exact joint Bernoulli and zero-truncated negative-binomial NLL as the primary loss on mature node-week outcomes. Use the frozen theta and fitted conditional distribution. Report Brier score and average precision, occurrence calibration intercept and slope, conditional count MAE, RMSE and bias on positives, unconditional count MAE, observed-to-expected count ratios, predictive interval coverage and width, and queen-graph Moran's I for occurrence and count residuals. The intervals reflect the fitted predictive distribution. The parameter-bootstrap fields remain unavailable. Stratify by environmental age, epidemiological horizon and environmental extrapolation. Track all three support classes overall and within Mexico and the United States. Use issue-time occupied status and the existing distance-to-prior-detection bins for frontier diagnostics. Report sample sizes and sparse-positive strata.

Use the [prior numerical tolerances](../structured_a3_environmental_latency/prespecification.md) in matched comparisons. Require paired coverage of at least 99%, a 95% upper paired NLL bound of at most +0.005 per node-week, Brier increase of at most 0.002, relative average-precision loss of at most 5%, absolute calibration-intercept change of at most 0.05, expected-count MAE increase of at most 0.02, conditional MAE increase of at most 0.10, previously unoccupied Brier increase of at most 0.002 where estimable, and global extrapolative-share increase of at most 0.05. Inspect geographic, frontier and unoccupied summaries for contradictory degradation even when the global screen passes. Analyze a realized-environment benchmark only as a delayed research comparison with the same registered fit, history, target and canonical rows. It cannot be backfilled as a missing as-issued legacy comparator.

Retain origin and target-week clustering. For prospective inference use contiguous blocks of at least four issue weeks, keeping paired arms and all node and horizon rows together. Report sensitivity to longer blocks if reporting revisions, seasonality or residual dependence persist beyond four weeks. The minimum floor for a separately reviewed adoption analysis is 24 mature eligible origins spanning at least 26 calendar weeks, with at least six eligible mature origins at each primary environmental age of 2 and 3. Publish matched counts by horizon and age. If comparison coverage or interval precision remains inadequate, extend monitoring and retain the pending status. Forecast row counts and a few successful operational issues do not establish scientific validation.

Archive every authenticated outcome release with its source checksum, declared reporting scope, node assignment hash, age at release, and changes from prior vintages. Examine weekly net and absolute revisions, newly occupied locations, and count-change rates as functions of reporting age and geography. Use an agreed maturity threshold only after sufficient successive vintages show stable revision behavior at comparable reporting ages and a supervisory review authenticates the threshold and its validation window. A completed calendar week alone conveys no maturity. Until that review, report descriptive vintage stability and retain `DYNAMIC_SHADOW_MONITORING_PENDING_OUTCOMES`.

## Archived age-4 examination

The locked assessment compares archived age 4 with legacy exact E0 and realized environment. Each horizon and comparator retained 90,333 paired records across nine target weeks. All pointwise bounds and the paired uncertainty bound passed for horizons 1 and 2. Horizon 3 failed the global extrapolative-share tolerance against legacy E0. The contrast against realized environment passed.

| Archived horizon | Benchmark | Joint NLL difference | 95% target-week bootstrap interval | Extrapolative share difference |
| --- | --- | ---: | ---: | ---: |
| 1 | Legacy E0 | +0.000009 | [−0.000119, +0.000182] | +1.89 points |
| 1 | Realized | −0.000259 | [−0.000433, −0.000102] | −4.58 points |
| 2 | Legacy E0 | −0.000076 | [−0.000243, +0.000117] | +2.70 points |
| 2 | Realized | −0.000288 | [−0.000442, −0.000104] | −8.16 points |
| 3 | Legacy E0 | −0.000123 | [−0.000298, +0.000078] | +5.104 points |

Mexico's extrapolative share increased against legacy E0 by 5.05 and 6.82 points at archived horizons 1 and 2. The corresponding U.S. increases were 0.45 and 0.84 points. U.S. NLL increased against both benchmarks at both shorter horizons. Only 15 U.S. positives contributed to horizon 1. At horizon 2 the overall supported, caution and extrapolative shares were 39.86%, 54.56% and 5.58%, compared with 69.42%, 27.70% and 2.88% for legacy E0. The original locked global support limit and the geographic review serve distinct purposes.

| Archived horizon | Strategy | Brier | Average precision | Conditional MAE | Expected-count MAE | Calibration intercept | Calibration slope | Observed/expected |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Dynamic age 4 | 0.03041 | 0.42542 | 1.6553 | 0.1540 | −0.0196 | 1.1634 | 0.7057 |
| 1 | Legacy E0 | 0.03039 | 0.42689 | 1.6727 | 0.1542 | −0.0006 | 1.1674 | 0.7049 |
| 1 | Realized | 0.03041 | 0.42536 | 1.6895 | 0.1550 | −0.0024 | 1.1679 | 0.6980 |
| 2 | Dynamic age 4 | 0.03081 | 0.43338 | 1.6290 | 0.1442 | 0.1692 | 1.1126 | 0.8227 |
| 2 | Legacy E0 | 0.03082 | 0.43266 | 1.6471 | 0.1444 | 0.1897 | 1.1174 | 0.8218 |
| 2 | Realized | 0.03085 | 0.43081 | 1.6663 | 0.1452 | 0.1866 | 1.1170 | 0.8121 |

The [filtered paired screen](age4_paired_screen.csv) contains all seven pointwise bounds and the block-bootstrap interval. The [filtered performance table](age4_benchmark_performance.csv) contains occurrence, count, calibration, intervals and support shares for both comparators and each geography, prior occupancy stratum and frontier distance band. The archived `frontier=False` row represents previously unoccupied nodes. Distance bands report proximity separately. These tables are direct selections from the [locked paired results](../structured_a3_environmental_latency/results/paired.csv) and [locked performance results](../structured_a3_environmental_latency/results/performance.csv).

Archived age 4 maps to P6 age 5 at the same UTC timestamp, and archived horizons 1 and 2 map to P6 horizons 0 and 1. The archive result does not justify issuing at age 4 or 5 in P6. The shorter archived cells retain their development-informed designation. P6 age 4 and horizons 1–2 separately correspond to archived age 3 and horizons 2–3. These combinations can inform a separately authorized, development-informed experimental arm. The current command leaves it disabled and the original thresholds and decision remain in force.
