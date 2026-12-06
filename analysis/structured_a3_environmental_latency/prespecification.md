# STRUCTURED_A3 environmental latency evaluation

## Recovered methodology

For issue week T, target T+h, predictor j and cell i, let X(t,i,j) be the
weekly environmental grid. P2's realized-environment benchmark used
X(T+h,i,j). P5 identified the target grids and parts of the historical
history features as retrospective. P5A held E0 at X(T−1,i,j) for each
of h=1–3. Its E1 sensitivity held the arithmetic mean of X(T−3), X(T−2)
and X(T−1), each weighted one-third. E2 was defined as the same-ISO-week
mean over eligible prior years with at least two prior seasonal cycles.
The validated P5A feature archive supplied one cycle. Its E2 branch returned
unavailable and produced no predictions. W44 Q1 reused the P5A function for
E0 and E1 and did not adopt nonuniform weights.

P5A classified both proxies as operationally acceptable under its strict
degradation rules and chose E0 for simplicity. Its historical grid release
times were unavailable. W44 Q1's respective comparisons were descriptive;
maturity and historical source timing were uncertified. W44 Q1 held
the first target's causal history features constant across horizons. The
P7I design advanced target-relative history while censoring detections at
issue, and its V4 variant used E0. This evaluation uses that latter history
method throughout, including in the realized-environment comparator.

The study averages weekly environmental grids before model scaling. This is
separate from averaging prediction surfaces across horizons in a downstream
operational product, which this study leaves untouched. Weekly grids
already have predictor-specific aggregation inherited from cds-datagrab,
including a minimum for ERA5 minimum temperature and means for other
products under their sidecar specifications. No daily processing, map
aggregation, fitted coefficient or predictor is changed here.

Sources include the [P2 report](../p2_operational_nowcast/p2_operational_nowcast_report.md),
[P5 operational contract](../p5_operational_contract/p5_operational_contract_report.md),
[P5A methodology and results](../p5a_environmental_proxy/p5a_environmental_proxy_report.md),
[P6 hardening](../p6_production_hardening/p6_production_hardening_report.md),
[W46 fitted-instance contract](../../docs/current/p6_fitted_instances.md),
[routine refresh policy](../../docs/current/routine_model_refresh.md), and
[W46 activation](../structured_a3_data_refresh_2026w46/p6_activation.md).
The W44 Q1 implementation is retained on the W44 retrospective branch.

## Prospective availability contract under evaluation

L(T) is the most recent common complete week at or before T−1 demonstrably
available at the issue timestamp. Eligibility requires all 12 compatible
rasters, full daily coverage, canonical spatial support, exact hashes,
and verified input publication provenance. There is one L(T) across all
predictors. For forecast horizon h in {1, 2, 3}, environmental age is
d = T − L(T), measured in weeks, and environmental extrapolation is
a = T + h − L(T) = d + h. These age and horizon values are separate from
outcome maturity.

## Prespecified simulated design

Use the 21 archived P2 fits for 2026-W16 through W36 and their common 10,037
nodes. Require exact archived fit and numeric source hashes, training end
at or before the origin, and target coverage at all three horizons. Reuse the
fitted scaling and rebuild deterministic P4 range and nearest-neighbor support
from the exact origin training feature cache. Hold calendar, static covariates
and P7I origin-bounded history fixed across environmental candidates. Use
realized environment solely as a retrospective comparator. Exclude the
provenance-only source manifest if its current bytes differ, preserving the
archived hash and separately verifying each numerical input.

Impose d = 1, 2, 3, 4 on the archived revised-vintage grids. This estimates
sensitivity to imposed latency and is labeled
`SIMULATED_ENVIRONMENTAL_LATENCY`. Imposed lags do not authenticate historical
publication or acquisition times. The P2 outcomes have no independent
reporting-maturity certification for this study. No W46 training-period score
enters the comparison. W44 fits are inventoried separately because the
overlapping revised-vintage origin cohort and different history construction
cannot serve as independent confirmation.

| Strategy | Grids and weights from oldest to newest |
| --- | --- |
| E0-LEGACY | T−1 only; identical to E0-DYNAMIC at d=1 |
| E0-DYNAMIC | L(T) only |
| E1-DYNAMIC | L(T)−2 through L(T), weights 1/3, 1/3, 1/3 |
| E1W-A | L(T)−2 through L(T), weights 0.20, 0.30, 0.50 |
| E1W-B | L(T)−2 through L(T), weights 0.10, 0.30, 0.60 |
| E1W-C | L(T)−2 through L(T), weights 0.10, 0.20, 0.70 |
| REALIZED_ENV | T+h for each target; retrospective only |
| E2 | Existing optional comparator, unavailable on the P2 input archive |

Every trailing method requires all three complete consecutive environmental
weeks. The E0/E1 states persist across h=1–3. There are 21 distinct states per
origin including the realized comparator, or 13,278,951 possible node-horizon
predictions before any exclusion. Retain row-level output on Atlas.

## Decision rules

Development origins are W16–W25. W26–W27 are a gap so their outcomes cannot
overlap development and assessment. Reserve W28–W36 for assessment and keep
all 21 for descriptive estimates. Compare against matched exact E0 for the
incremental latency effect and REALIZED_ENV for continuity with P5A. For
each age and horizon require all three horizons, at least 99% paired coverage,
and the P5A strict bounds on Brier increase (0.002), relative AP loss (5%),
absolute calibration-intercept change (0.05), expected-count MAE increase
(0.02), conditional MAE increase (0.10), frontier Brier increase (0.002)
where estimable, and extrapolative-share increase (0.05). The primary joint
loss tolerance is a 0.005 increase in mean exact joint hurdle NLL per
node-week. Use a target-week block bootstrap, 199 replicates and seed
20261029, for paired joint NLL differences. Require the upper 95% bound
within the joint-loss tolerance for a numerical pass. Inspect Mexico,
United States and frontier strata for material contradictory changes.

Prefer simple E0 over similar candidates. A recency weighting needs an
improvement of at least 0.001 mean joint NLL over the equal mean with
paired upper 95% difference below zero in both development and assessment
on the same supported age envelope. Do not tune weights or pool away a
failed horizon or age. A cap would admit only consecutively supported
ages from one upward. The largest extrapolation within any selected cap
is max(d+h) across its supported combinations.

Numerical comparisons can screen out candidates and guide shadow testing.
Operational support also requires an authenticated common availability
record, compatible P6 inputs and evidence suited to the proposed envelope.
Keep an unfavorably or ambiguously assessed envelope out of production.
Insufficient availability and outcome evidence is reported separately
from a numerical failure. No refitting or further qualification is in
scope.

## Execution

Use one bounded task per archived origin, with concurrent jobs capped at
four. Use 8 CPUs and 16 GB per origin with a 2-hour limit, plus aggregate
and audit jobs capped at 2 hours each. This bounds aggregate scheduled
walltime at 46 hours even before accounting for concurrency. Atlas had
4.4 TB filesystem free at the planning check. The planning estimate for
compressed predictions is below 2 GB and the archive itself is reused
in place. Use versioned output paths, atomic per-origin products, a final
per-origin manifest, and checksum verification before reuse and aggregation.
