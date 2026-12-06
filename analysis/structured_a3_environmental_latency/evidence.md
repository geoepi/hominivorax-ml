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

Three distinct operations apply. The source workflow first constructs a weekly predictor from daily products using that predictor's specification, including the weekly minimum for ERA5 minimum temperature. An environmental trailing mean then averages three already-defined weekly grids cell by cell before applying fitted scaling. Any downstream averaging of forecast prediction surfaces operates on model outputs across horizons and remains as specified by the production product. P6 checks a common complete environmental reference, canonical support, and a hash-bound issue receipt before constructing predictors. [P6 hardening](../p6_production_hardening/p6_production_hardening_report.md) · [P6 fitted-instance contract](../../docs/current/p6_fitted_instances.md) · [Production runbook](../../docs/production_runbook.md) · [W46 activation evidence](../structured_a3_data_refresh_2026w46/p6_activation.md)

## Environmental availability audit

The Atlas product snapshot contained 46 complete common ISO weeks in 2026, through W46. All 12 W46 products passed the recorded weekly digest, processing-identity and seven daily-input checksum checks. Weekly digests were checked across W01–W46. Daily file coverage and digest records were inspected across the year, with byte-for-byte daily digest verification for the available W45 and W46 products. The check establishes present holdings and the compatible recorded processing specification. It does not establish that a historical P6 issue bundle passed canonical geometry, source availability and observation-history checks. [Per-predictor audit and hashes](results/environmental_audit.json)

| Environmental observation week | Daily files per predictor | Complete weekly products | Timing evidence |
| --- | ---: | ---: | --- |
| 2026-W46 | 7 of 7 | 12 of 12 | Latest surviving weekly sidecar dated 2026-12-04 18:19:18 UTC |
| 2026-W47 | 6 of 7 | 0 of 12 | December run stopped at the requested Saturday, November 21 |
| 2026-W48 | 0 of 7 | 0 of 12 | Outside the December run's requested endpoint |
| 2026-W49 | 0 of 7 | 0 of 12 | Outside the December run's requested endpoint |

Across the 46 common weeks, lag from ISO Monday UTC after the observation week to the last surviving weekly sidecar ranged from 10.10 to 237.92 days, with a median of 80.42 days. The W46 interval was 18.76 days. The sawtooth by vintage shows groups of grids written together. This distribution measures surviving product creation or recreation, and first historical provider release, acquisition and issue availability remain uncertified. Individual source-run timestamps that disagreed with the run IDs and scheduler UTC were excluded. No file modification timestamps were used. [Weekly timing distribution](results/environmental_audit.json)

The successful December 4 portfolio took 1 hour 54 minutes. Four source stages took about 5–6 minutes. The ERA5-Land source stage covering eight frozen predictors took 44 minutes. The longest weekly aggregation took 35 minutes and final validation took 35 minutes. These durations quantify local processing, including the scheduler's source stage. They do not identify the provider's first release or partition the multiweek gap into acquisition cadence and provider latency. The explicit request cutoff and seven-day weekly rule explain the missing W47 product in that run. [Per-stage scheduler times](results/portfolio_timing.json)

| Requested issue | Current fixed E0 requirement | Hypothetical W46 age and extrapolation | Readiness in the audited snapshot |
| --- | --- | --- | --- |
| W49, November 30 00:00 UTC | W48 | Age 3; targets W50–W52, extrapolation 4–6 weeks | W48 absent; no receipt; W46 sidecars postdate the issue |
| W50, December 7 00:00 UTC | W49 | Age 4; targets W51–W53, extrapolation 5–7 weeks | W49 absent and no receipt as of the audit; this is a pre-issue diagnostic |

The audited snapshot had no retained production issue receipts joining the environmental and observation-history vintages to an issue timestamp. The W49 and W50 ages use current W46 holdings and are hypothetical. The frozen P6 contract still requires T−1 exactly. No acquisition, replay forecast, or production forecast was initiated by this study. [P6 issue-time requirements](../../docs/current/p6_fitted_instances.md)
