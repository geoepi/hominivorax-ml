# W50 development-informed diagnostic

H0 constructs the six existing history features separately at each target
from reports through C. H1 constructs them at C+1 and persists the entire
state. The frozen transforms, fitted W46 scaling, 28 non-history inputs,
target calendar, and P4 and uncertainty methods were identical across the
eight scenarios. These predictions use E0-DYNAMIC with environmental reference
W47 and target weeks W51 and W52.

The registered W50 forecast's predictor matrix matched SHA-256
`ef7e73ca34ba62f55ad38129dce92f5eea2cc1b1b35e7b839d89625bac713ef1`.
The forecast artifact matched
`bc7e30fee5cf6d0ee35cb427ae62d35c7e23dbc5bc138aaf620e78d051e0ffbe`.
The registered timestamp and checksum were verified separately from the
diagnostic. The corrected December source release at 2026-12-05 20:57:51 UTC
and receipt validation at 2026-12-06 17:23:47 UTC preceded original forecast
generation at 2026-12-06 21:25:27 UTC. The accepted causal cutoff was W46.
The later cutoffs use the same source and were selected for a development
diagnostic. Its partial W49 extends through December 3.

## Prediction magnitude and support

Values are summed across the 1,689-cell Mexico–Texas focal extent
(WGS84 −107.5 to −96 longitude, 24 to 33 latitude).

| Scenario | W51 expected positive cells | W52 expected positive cells | W51 expected detections | W52 expected detections | W51 extrapolative | W52 extrapolative |
|---|---:|---:|---:|---:|---:|---:|
| H0–W46 | 8.38 | 8.10 | 9.11 | 8.80 | 100.0% | 100.0% |
| H1–W46 | 98.72 | 99.28 | 176.38 | 177.81 | 32.0% | 44.9% |
| H0–W47 | 58.76 | 8.75 | 95.29 | 9.51 | 59.3% | 100.0% |
| H1–W47 | 102.84 | 103.42 | 184.13 | 185.62 | 38.8% | 52.0% |
| H0–W48 | 71.60 | 55.56 | 120.58 | 87.07 | 55.2% | 76.6% |
| H1–W48 | 103.23 | 103.81 | 184.97 | 186.47 | 44.8% | 57.6% |
| H0–W49, partial | 78.56 | 62.49 | 134.29 | 100.17 | 53.8% | 74.1% |
| H1–W49, partial | 96.59 | 97.14 | 171.39 | 172.79 | 48.7% | 62.3% |

W46 fitted-period estimates were 93.08 positive cells and 168.03 detections.
The revised December 3 vintage contained 85–124 positive cells and 129–200
reports per week over W43–W48. Those comparisons check scale and reporting
context. No W51 or W52 outcomes entered this analysis.

At W46, the two H0 recent-history windows had zero eligible weeks. H1 used
W43–W46 at reference W47 and removed both recent-history range flags. Global
extrapolative share fell from 100% at each horizon to 19.88% and 27.30%.
Remaining H1 W46 shares were 14.41% and 20.55% in Mexico, 22.35% and 30.35%
in the U.S., and 30.93% and 44.71% in Texas. P4 multivariate novelty accounts
for the remaining extrapolative share in those regions at this cutoff.
Occurrence ranks across focal cells correlated 0.971 and 0.969 between the
two strategies. The expected-count rank correlations were 0.970 and 0.968.

## Signed fitted contributions

The W46-to-H1 changes in mean focal occurrence log odds were +2.007 and
+2.037. The count log-link changes were +1.474 and +1.478. The fitted
coefficient and scaling decomposition reproduced both underlying links.

| History feature | Occurrence W51 | Occurrence W52 | Count W51 | Count W52 |
|---|---:|---:|---:|---:|
| Distance to any prior positive | 0 | 0 | 0 | 0 |
| Distance to a previous-four-week positive | +1.80112 | +1.80112 | +1.44861 | +1.44861 |
| Recency within 50 km | +0.20547 | +0.23601 | +0.02553 | +0.02933 |
| Any-prior availability | 0 | 0 | 0 | 0 |
| Previous-four-week availability | −0.00001 | −0.00001 | −0.00022 | −0.00022 |
| Within-50-km availability | 0 | 0 | 0 | 0 |

The frozen intercepts were −6.201 for occurrence and −2.162 for the count
link. The paired increase came mostly from recent-history distance replacing
the fitted fallback, with a smaller recency effect. The linked change is
an algebraic consequence of evaluating the frozen additive predictors at a
different history state. It does not identify an epidemiological causal effect.

## Atlas evidence

Study root `/project/disease_ecology/STGNN-output/structured_a3_persistent_history/w50-stage-a-v2`.
The aggregate tables include magnitudes, link contributions, predictor range
flags, support transitions, and historical comparison totals. The figure
directory contains the paired probability and count maps, contrasts for both
targets, P4 support and novelty panels, regional totals and link contributions,
and supplemental maps for all cutoffs and both targets. Cartography uses the
original extent, state boundaries, tile-spacing rule, scale and north arrow.
Texas uses centroids intersecting the prior map's Texas polygon. Spatial masks
and the occupancy and prior-distance strata are fixed across all scenarios.

Only aggregate summaries and artifact identities are eligible for disclosure.
The row-level forecasts, predictor matrices, and maps encoding individual
model-cell values remain on Atlas.


## Timing and protected inputs

Nominal W50 begins December 7 at 00:00 UTC. Actual W50 generation started
2 hours 34 minutes earlier. W51 and W52 were future target weeks at generation
and registration. The committed W47 environment was available December 6 at
18:26:03 UTC, giving approximately 173.57 and 341.57 hours to the two target
starts. The authenticated history receipt was available about 174.60 and
342.60 hours before target start. Registration preceded them by 170.53 and
338.53 hours. Environmental age was 3 weeks and environmental extrapolation
was 4 and 5 weeks. With accepted C=W46 the observation-history age was 4 weeks,
and the H1 reference lag was 4 and 5 weeks. The later diagnostic cutoffs
W47–W49 represent history ages 3, 2 and 1 weeks.

The selector checksum remained
`bcaa0493d446d73ac774970f3545dd177e351b29619412e597f6c66887f20c4d`,
the P6 configuration checksum was
`5e8928dcd629a31e89285f253313e7d76ae5afd35b54c87fc0cfbb6e1409ca2b`
and the active fitted model was `STRUCTURED_A3_2026W46` with digest
`6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8`.
The separately deployed `v1.0.3-research` checkout resolved to
`a5f1312b60b3c07347255a84193b504c2c3fa5f1`. The W16 qualification and W29/W44
historical fitted artifact hashes and the W29 rollback selector matched the
recorded activation checksums. The old W50 registration was preserved.
