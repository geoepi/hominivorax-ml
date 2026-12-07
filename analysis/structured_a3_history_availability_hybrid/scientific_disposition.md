# Detection-history availability and attenuated persistence

## SAE decisions

| Strategy or policy | Assessment cells passing | Disposition |
|---|---:|---|
| Latest authenticated records under H0 | 2 of 20 archived H0 cells | `LATEST_AUTHENTICATED_HISTORY_SUPPORTED` for causal input eligibility. `HISTORY_PROXY_EVIDENCE_INSUFFICIENT` for shadow use. |
| H1 full persistence | 0 of 20 | The previous `H1_PERSISTENT_HISTORY_NOT_SUPPORTED` decision stands. |
| H2 spatial persistence and advancing recency | 0 of 20 | `H2_NOT_SUPPORTED` |
| H3-A, two-week half-life | 0 of 20 | `H3_NOT_SUPPORTED` |
| H3-B, four-week half-life | 4 of 20, descriptive | `H3_NOT_SUPPORTED` |
| H3-C, six-week half-life | 0 of 20 | `H3_NOT_SUPPORTED` after development-only selection. |

No combination supplied the prespecified both-horizon contiguous envelope
at both environmental ages. There is no accepted new observation-history-age
envelope, history-state extrapolation limit, or prospective partial-week
authorization. H3 remains a research diagnostic with unqualified
predictor-space support. The production and shadow policies continue using
the existing behavior. [W50 evidence](stage_a_evidence.md) ·
[Assessment screen](results/archive/assessment-screen.csv)

## Fixed-fit archived findings

The available-model sensitivity contains 25,293,240 prediction rows over
21 frozen fits, both environmental ages, ages 1–5, P6 horizons 1–2 and all
six strategies. The formal assessment includes nine target-week blocks per
horizon. P6 horizons 1 and 2 follow archived targets O+2 and O+3. The revised
observation data were deliberately truncated. Exact training and support
identities were verified, while the main fits at ages 2–5 could include
information after the imposed cutoff. Neither authentic historical reporting
vintages nor mature outcomes were established. No W51 or W52 outcomes
entered the W50 diagnostic.

At history age one, H0 horizon one met the absolute screen at both
environmental ages. Horizon two intercepts were 0.351 and 0.347 against
the 0.20 limit. Texas and U.S. evidence was sparse. A partial W49 vintage
can therefore supply legitimate H0 history in the diagnostic, while the
paired archive fails to qualify the latest-history policy for both
forecast horizons.

At age four, H2 advanced the valid local recency term to its H0 value
while preserving the other five H1 features. It improved joint NLL by
0.1074–0.1083 compared with same-cutoff H0 across both environments and
horizons. It reduced global extrapolative share from 100% to 0–13.7%.
H2 observed-to-expected ratios of 0.940–0.974 were closer to one than
H1's 0.723–0.731 and degraded H0's 18.25–19.16. At this age the absolute
intercepts were 0.123–0.172 under H2. H2 still increased expected-count
MAE from 0.103–0.104 to 0.139–0.141, and conditional count MAE from
1.221–1.235 to 1.629–1.645. Across all ages, 18 H2 cells exceeded the
conditional MAE margin and ten exceeded the expected-count MAE margin.
Mexico, frontier and previously unoccupied node NLL improved. Texas
age-four changes were +0.00472 to +0.00486. They remained below the
+0.005 point-estimate margin, and all paired intervals excluded zero.
U.S. changes were likewise positive. The aggregate benefit does not
resolve the geographic review flags. [Absolute metrics](results/archive/assessment-metrics.csv)
· [Paired geographic and block intervals](results/archive/assessment-paired.csv)

The development lock selected H3-C based on four passing development
cells, compared with one for H3-B and zero for H3-A. H3-C passed no
assessment cells. H3-B's four assessment passes were confined to age
2/horizon 2 and age 3/horizon 1 under both environments, each with
credible-harm and sparse-evidence flags for Texas and the U.S.
Their global NLL differences of approximately −0.0037 to −0.0040
are descriptive. The locked procedure did not reselect an arm on the
assessment. All attenuation schedules retain endpoint-specific P4 status
and no separate H3 class. [Development lock](results/archive/development-lock.json)
· [H3 endpoint support](results/archive/assessment-endpoint-support.csv)

## Earlier-fit sensitivity

All nine exact earlier fits ending at the imposed cutoff were compatible.
The comparison added 2,167,992 rows for age four, two environments, two
horizons and all six arms. No arm passed a cell. H2 reduced joint NLL by
approximately 0.102, with both MAE margins still exceeded. This secondary
estimand ties the fit and predictor endpoints to C on the revised archive.
It supplies no evidence of when those observations actually became
available or mature. [Earlier-fit screens](results/archive/earlier-fit-screen.csv)
· [Origin identities](results/archive/origin-inventory.json)

## Validation, execution, and monitoring

Forty focused tests passed. The diagnostic verified the registered 20,074
W50 H0 outputs and exactly reproduced all 30,111 legacy replay records.
H0 and H1 archival predictions were reused after per-origin fit, target,
state and numerical checks. The W50 diagnostic used 8 CPUs and requested
24 GiB. The archived array used 8 CPUs and 24 GiB per worker at a cap of
four simultaneous workers. It finished in 34 minutes 5 seconds with
1.92 summed worker-hours, including the earlier-fit sensitivity.
The reducer ran for 6 minutes 10 seconds. Twelve W50 figures and five
archived assessment plots were verified.

Atlas retains per-cell forecasts and maps in the study namespace
`/project/disease_ecology/STGNN-output/structured_a3_history_availability_hybrid/`.
The repository contains only reviewed aggregate exports and identities.
The original W50 registration, W46 model, deployment selector, production
configuration, W16 qualification, W29/W44 fits, rollback files and
`v1.0.3-research` release retained their verified identities. [Execution and
protection manifest](results/archive/archive-evidence-manifest.json) ·
[Slurm records](results/archive/slurm-completion.csv)

The existing shadow monitoring cohort and environmental adoption criteria
remain in effect. If future independent tests are authorized, prespecified
hypotheses are that more recent authenticated H0 history reduces empty
target-relative windows, and that H2 improves aggregate count calibration
at long delays without satisfying the same count-error and regional
safeguards. Any later candidate comparison must record policy and strategy
separately, retain environmental and history ages, partial-week status,
subsequent revisions, forecast availability and overlap, geographic and
frontier support, and verified outcome maturity.
