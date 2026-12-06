# STRUCTURED_A3 environmental latency evidence

## Historical methods and results

For grid cell $i$, environmental predictor $j$, and target $T+h$, let $X_{t,i,j}$ denote the archived weekly predictor value in its original units.

| Historical strategy | Input to all 12 environmental predictor slots |
| --- | --- |
| `REALIZED_ENV` | $X_{T+h,i,j}$ for each target, available only as a retrospective benchmark |
| `E0_LAST_AVAILABLE` | $X_{T-1,i,j}$ for horizons 1–3 |
| `E1_TRAILING3_MEAN` | $[X_{T-3,i,j}+X_{T-2,i,j}+X_{T-1,i,j}]/3$ for horizons 1–3 |
| `E2_SEASONAL_EXPECTATION` | Mean for the target ISO week across eligible prior years, subject to a minimum of two prior seasonal cycles |

P2 used realized target-week environment. P5 identified limits on environmental and detection-history availability. P5A preserved P2's fit and non-environmental predictors when comparing proxies. It rated E0 and E1 acceptable by the strict thresholds at $d=1$ and selected E0 under its simplicity rule. The P5A environmental archive supplied one prior seasonal cycle and E2 returned unavailable. The preserved implementations and accepted decisions contain no recency-weighted proxy. [P2 evaluation](../p2_operational_nowcast/p2_operational_nowcast_report.md) · [P5 contract](../p5_operational_contract/p5_operational_contract_report.md) · [P5A contract and decisions](../p5a_environmental_proxy/results/decision.json)

| P5A historical proxy | Brier, $h=1,2,3$ | Average precision, $h=1,2,3$ | Expected-count MAE, $h=1,2,3$ |
| --- | --- | --- | --- |
| Realized | 0.0281, 0.0284, 0.0288 | 0.4452, 0.4414, 0.4402 | 0.1433, 0.1474, 0.1522 |
| E0 | 0.0280, 0.0284, 0.0287 | 0.4457, 0.4427, 0.4408 | 0.1408, 0.1437, 0.1473 |
| E1 | 0.0280, 0.0284, 0.0288 | 0.4462, 0.4420, 0.4401 | 0.1397, 0.1425, 0.1461 |

W44 Q1 reused the P5A E0 and E1 implementations with 26 archived origin-specific fits. Both passed the six reported descriptive bounds for all three horizons at $d=1$. Its threshold table omitted the support-share bound, and outcome maturity and issue-time availability were uncertified. The W44 qualification decision was `NOT_ASSIGNED`. W44 held the first target's causal history features across horizons. The new latency analysis uses P7I target-relative history with an origin cutoff shared by the proxy and realized-environment arms. [P5A metrics](../p5a_environmental_proxy/results/occurrence_count_metrics.csv) · [W44 thresholds](https://github.com/geoepi/hominivorax-ml/blob/92caffc788452e6c336aa0ed81d44b2df52776cd/analysis/structured_a3_data_refresh_2026w44/qualification_execution/results/2026w44_q1_retrospective/environment_proxy_threshold_comparison.csv) · [W44 decision](https://github.com/geoepi/hominivorax-ml/blob/92caffc788452e6c336aa0ed81d44b2df52776cd/analysis/structured_a3_data_refresh_2026w44/qualification_execution/results/2026w44_q1_retrospective/qualification_decision.json)

Three distinct operations apply. The source workflow first constructs a weekly predictor from daily products using that predictor's specification, including the weekly minimum for ERA5 minimum temperature. An environmental trailing mean then averages three already-defined weekly grids cell by cell before applying fitted scaling. The versioned P6 runner emits separate horizons. Its tested three-week mean belongs to the E1 sensitivity helper. Where a downstream product averages prediction surfaces across three horizons, it averages model outputs after inference. The evaluation keeps that downstream operation separate from environmental gridding and proxy-input averaging. P6 checks a common complete environmental reference, canonical support, and a hash-bound issue receipt before constructing predictors. [P6 hardening](../p6_production_hardening/p6_production_hardening_report.md) · [P6 E1 helper](../p6_production_hardening/scripts/p6_issue.py) · [P6 fitted-instance contract](../../docs/current/p6_fitted_instances.md) · [Production runbook](../../docs/production_runbook.md) · [W46 activation evidence](../structured_a3_data_refresh_2026w46/p6_activation.md)

## Environmental availability audit

The Atlas product snapshot contained 46 complete common ISO weeks in 2026, through W46. All 12 W46 products passed the recorded weekly digest, processing-identity and seven daily-input checksum checks. Weekly digests were checked across W01–W46. Daily file coverage and digest records were inspected across the year, with byte-for-byte daily digest verification for the available W45 and W46 products. All 12 W46 raster and sidecar digests also match the W46 activation audit, which recorded compatible grid and CRS metadata with zero missing values on the canonical domain. These fingerprints verify the spatial evidence for the current W46 files. Historical availability of those exact bytes and the matched observation-history vintage remains unverified. [Per-predictor audit and hashes](results/environmental_audit.json) · [Prior W46 grid and CRS checks](../structured_a3_data_refresh_2026w46/environmental_audit.json)

| Environmental observation week | Daily files per predictor | Complete weekly products | Timing evidence |
| --- | ---: | ---: | --- |
| 2026-W46 | 7 of 7 | 12 of 12 | Latest surviving weekly sidecar dated 2026-12-04 18:19:18 UTC |
| 2026-W47 | 6 of 7 | 0 of 12 | December run stopped at the requested Saturday, November 21 |
| 2026-W48 | 0 of 7 | 0 of 12 | Outside the December run's requested endpoint |
| 2026-W49 | 0 of 7 | 0 of 12 | Outside the December run's requested endpoint |

Across the 46 common weeks, lag from ISO Monday UTC after the observation week to the last surviving weekly sidecar ranged from 10.10 to 237.92 days, with a median of 80.42 days. The W46 interval was 18.76 days. The sawtooth by vintage shows groups of grids written together. This distribution measures surviving product creation or recreation, and first historical provider release, acquisition and issue availability remain uncertified. Individual source-run timestamps that disagreed with the run IDs and scheduler UTC were excluded. No file modification timestamps were used. [Weekly timing distribution](results/environmental_audit.json)

The successful December 4 portfolio took 1 hour 54 minutes. Four source stages took about 5–6 minutes. The ERA5-Land source stage covering eight frozen predictors took 44 minutes. The longest weekly aggregation took 35 minutes and final validation took 35 minutes. These durations quantify local processing, including the scheduler's source stage. Provider first-release times and the relative contributions of acquisition cadence and provider latency remain unknown. The explicit request cutoff and seven-day weekly rule explain the missing W47 product in that run. [Per-stage scheduler times](results/portfolio_timing.json)

| Requested issue | Current fixed E0 requirement | Hypothetical W46 age and extrapolation | Readiness in the audited snapshot |
| --- | --- | --- | --- |
| W49, November 30 00:00 UTC | W48 | Age 3. Targets W50–W52, extrapolation 4–6 weeks. | W48 is absent. The receipt is missing. W46 sidecars postdate the issue. |
| W50, December 7 00:00 UTC | W49 | Age 4. Targets W51–W53, extrapolation 5–7 weeks. | W49 and the receipt are missing in the pre-issue snapshot. |

The audited snapshot had no retained production issue receipts joining the environmental and observation-history vintages to an issue timestamp. The W49 and W50 ages use current W46 holdings and are hypothetical. The frozen P6 contract still requires T−1 exactly. No acquisition, replay forecast, or production forecast was initiated by this study. [P6 issue-time requirements](../../docs/current/p6_fitted_instances.md)

## New retrospective evaluation and evidence categories

The [prespecification](prespecification.md) was committed before scoring at `3fc36c0`. It uses 21 archived P2 origin-specific fits covering W16–W36, three target horizons and the same 10,037 nodes per scenario. Twenty proxy and imposed-age combinations plus one realized-environment comparator share the same observed target rows. The W16–W25 development origins and W28–W36 assessment origins have disjoint target weeks. W26–W27 contribute to the descriptive full panel. Assessment intervals resample nine target weeks per horizon with the locked 199-replicate procedure.

The archival P7I design defines issue time at the boundary after completed origin week T. Counts through T inform target-relative causal history. The active P6 convention defines the as-of timestamp at the start of the labeled issue week. The two conventions have different information cutoffs for the same weekly label. The numerical panel compares environmental proxies under the P7I timing convention. Operational readiness still requires an observation-history receipt verifiably available at the active P6 issue timestamp. [P7I design](../p7i_issue_time_validation/p7i_prespecification.md) · [P6 contract](../../docs/current/p6_fitted_instances.md)

| Evidence category | Scope |
| --- | --- |
| Archived live issues | No production forecasts with authenticated issue receipts were recovered for this study |
| Verified as-issued historical replay | Complete historical environmental and observation-history receipt pairs were unavailable |
| `SIMULATED_ENVIRONMENTAL_LATENCY` | New paired comparisons using imposed ages 1–4 with revised-vintage grids and existing origin-specific fits |
| Revised-vintage retrospective comparisons | Earlier P5A and W44 results at the original age-1 reference, retained separately |
| Fitted-period sensitivity | No W46 historical perturbation result was added to this evaluation |

E2 was excluded because the validated evaluation feature archive did not offer two eligible prior same-ISO-week seasonal cycles. The realized comparator uses actual target environment and is ineligible for deployment. Outcome reporting maturity and historic source release times remain uncertified. The fit cutoff verifies that each archived primary fit used training data through its origin.

## Paired assessment

All 21 archived origins completed all 21 scenario states at horizons 1–3, for 13,278,951 paired node-horizon records. Each assessment cell contains 90,333 paired records across nine target weeks. The assessor used the locked thresholds against both legacy E0 and realized environment. The test retained all paired rows. The contiguous ages below require all three horizons to pass against both references at every included age.

| Candidate | Contiguous numerical age $d$ | Largest extrapolation $a$ in that envelope | Reason the numerical envelope ends |
| --- | ---: | ---: | --- |
| E0-DYNAMIC | 3 | 6 | At age 4, horizon 3 exceeded the global extrapolative-share limit |
| E1-DYNAMIC | 2 | 5 | At age 3, at least one horizon exceeded the extrapolative-share limit |
| E1W-A | 2 | 5 | At age 3, at least one horizon exceeded the extrapolative-share limit |
| E1W-B | 2 | 5 | At age 3, at least one horizon exceeded the extrapolative-share limit |
| E1W-C | 3 | 6 | At age 4, at least one horizon exceeded the extrapolative-share limit. It also missed the separate weighting improvement rule |

For E0-DYNAMIC at age 3, paired joint NLL changes against legacy E0 ranged from −0.000075 to +0.000006 per node-week across the three horizons. The largest 95% block-bootstrap upper bound was +0.000150, within the +0.005 tolerance. At age 4 and horizon 3, the extrapolative share increased from 5.10% to 10.21%, a 5.104 percentage-point increase against the 5-point limit. At age 3, the largest increase within Mexico was 5.60 percentage points despite lower joint NLL. In the U.S. stratum, NLL increased by 0.000026–0.000033. Previously unoccupied nodes had increases of 0.000064–0.000086 in joint NLL and up to 2.17 points in extrapolative share. The study prespecified a global threshold and inspection of geographic and frontier results. [Paired comparisons](results/paired.csv) · [Occurrence, count, geography, frontier and support metrics](results/performance.csv) · [Numerical screen](results/numerical_screen.json)

No weighted comparison achieved the prespecified improvement of 0.001 against the equal mean. The largest improvement was about 0.000261. The age-3 E0 count and occurrence residual Moran's I means were 0.1052 and 0.1407, close to the corresponding age-1 values of 0.1053 and 0.1409. Across horizons at age 3, predictive count interval coverage was 99.46%–99.72%. Width and calibration are reported with the same paired support. The intervals use the frozen hurdle predictive distribution. Parameter-bootstrap uncertainty remains unavailable for the W46 production instance. [Whole-domain origin metrics](results/by_origin_summary.csv) · [Spatial residuals by origin](results/residual_spatial.csv) · [W46 uncertainty contract](../../docs/current/p6_fitted_instances.md)

For example, E0 minimum-temperature proxy RMSE averaged 3.11 °C at two weeks of environmental extrapolation and 5.28 °C at six weeks. Predictor-specific panels use their original units and common scales across candidates within each predictor. The tables also record standardized environmental deviations. [Environmental error by predictor, age and horizon](results/environment_error.csv)

| Forecast diagnostics | Environmental and support diagnostics |
| --- | --- |
| [Loss by environmental age](figures/loss_by_environmental_age.svg) | [Loss by epidemiological horizon](figures/loss_by_forecast_horizon.svg) |
| [Paired proxy, age and horizon heatmap](figures/proxy_age_horizon_heatmap.svg) | [Calibration and support](figures/calibration_and_support.svg) |
| [Previously unoccupied frontier loss](figures/frontier_loss.svg) | [Environmental RMSE by extrapolation](figures/extrapolation_environment_error.svg) |

## Scientific decision and operational disposition

**`ENVIRONMENTAL_LATENCY_EVIDENCE_INSUFFICIENT`**. SAE supervisory review confirmed E0-DYNAMIC as the sole candidate for any future shadow evaluation. The numerical evidence spans ages 1–3 and extrapolation horizons through six weeks. No dynamic proxy, weights, maximum age or extrapolation limit was accepted for live issuance. The operational contract remains exact $T−1$, age 1 and extrapolation horizons 2–4.

Authenticated as-issued environmental and observation-history receipt pairs were unavailable. The historical evaluation and active P6 have different issue-time conventions, and historical outcome maturity remains uncertified. The geographical support shift also warrants review before any extension to age 3. The W49 surviving W46 products postdate the issue. W50's hypothetical age-4 input lies beyond the numerical envelope, and W49 environment required by the active contract was absent in the audited pre-issue snapshot. [Machine-readable decision](results/disposition.json)

| Operational item | Verified state |
| --- | --- |
| Scientific specification | The original frozen 34-predictor STRUCTURED_A3 definition and W16 qualification remain in force |
| Latest accepted and active fitted instance | `STRUCTURED_A3_2026W46`, SHA-256 `6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8` |
| Deployment | `v1.0.3-research` at `a5f1312b60b3c07347255a84193b504c2c3fa5f1` |
| Live selector | SHA-256 `bcaa0493d446d73ac774970f3545dd177e351b29619412e597f6c66887f20c4d` |
| Release and issue-receipt schema | Existing P6 contract and protected configuration remain active, with no software or selector switch |
| Rollback | Existing W29 archive at `/project/disease_ecology/STGNN-production-config/rollback/structured-a3-before-w46`. Verified preceding selector SHA-256 `f51038b5fe553f1281418d7ed2c9f1060ca8fe32957708c80bbc7332b89b1e3d` |

## Execution and verification

The Atlas evidence root is `/project/disease_ecology/STGNN-output/environmental_latency_20261205_v1`. Origin fitting cutoffs, archive checksums, prediction counts, P7I legacy parity checks and artifact hashes are recorded in the execution manifest. The full origin-by-stratum diagnostics and predictor error tables by origin are retained there. The GitHub bundle contains aggregate tables, manifests and vector figures. Node-week predictions, raster values and fitted coefficients remain on Atlas. [Execution and checksum manifest](results/evaluation_manifest.json)

The four new numerical fixture tests, five inherited P5A tests and nine released P6 fitted-instance tests passed on Atlas. The W16 aggregator smoke generated all six plots with base R after the first plotting attempt identified an unavailable optional library. The full aggregation also checked finite positive-count losses, joint-loss decomposition, expected-count identities and identical paired keys. The recorded Slurm jobs totaled 2.317 summed job-wall-hours, including the audit, origin array, report and plotting smokes. No jobs retrained coefficients, acquired environmental data or issued forecasts. [Prespecified execution plan](prespecification.md)

Validation classification D applies because the study evaluates a scientific and operational data-availability change. The validation scope was the archived no-refit calculation, source audit, causal-history and model checks, reporting pipeline, and released P6 regression fixtures. Comprehensive P0–P7 requalification and deployment-switch tests were outside this evidence-only change. The deployed selector and rollback digests were verified read-only.
