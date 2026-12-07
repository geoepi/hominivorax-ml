# Detection-history availability and persistence protocol

This specification governs the new outcome scoring. The prior H1 rejection
and all W50 registrations remain historical evidence. Stage A uses no W51 or
W52 outcomes. H0, H1, H2 and H3 are separately identified, with the history
input policy distinct from the projection strategy.

## Design and pairing

Main estimand: available-model predictor-latency sensitivity under frozen
origin fits. Use all 21 origins, P6 horizons 1–2, environmental ages 2–3 and
history ages 1–5. The 60 strategy×age×environment cells per origin, with both
horizons stacked, yield 25,293,240 prediction rows including 8,431,080
reused H0/H1 rows. Hold target keys, environmental references, non-history
covariates, model, scaling and observed responses fixed. The P6 issue is
archived O+1 and target weeks O+2 and O+3. Use (C=T-d_Y), (s=C+1),
and (a_H=t-s). Weeks with evidence of detection and weeks with independently
authenticated reporting coverage are distinct.

Secondary estimand: use exact earlier archived fits ending at C for W28–W36
and history age 4, both environmental ages and horizons. This adds up to
2,167,992 rows including H0/H1/H2 and all fixed H3 schedules. This bounded
comparison preserves both age and key matching and uses the earlier fit's
scaling and rebuilt P4 training reference. Require at least 6 of 9 origins
per horizon for interpretation. Draw no new candidate preference from the
secondary comparison. Authentic historical reporting snapshots and mature
outcomes are unavailable. At ages 2–5 the main fits or training-derived
artifacts can include information after C.

Use W16–W25 for development selection and W28–W36 for assessment. Their prior
aggregate results informed design, so this is a
`DEVELOPMENT_INFORMED_ARCHIVED_COMPARISON` and
`SIMULATED_OBSERVATION_HISTORY_LATENCY`. Require identical keys and at
least 99% coverage, using target-week blocks. Use 199 paired bootstrap
replicates with seed 20261029. Report a circular two-week-block sensitivity.

## Frozen screen

Joint hurdle NLL is primary. Require mean difference and upper 95% paired
bound at most +0.005 relative to same-cutoff H0. Retain Brier +0.002,
relative AP loss 5%, expected-count MAE +0.02, conditional MAE +0.10,
unoccupied and frontier Brier +0.002, and global, Mexico and U.S. excessive
extrapolation share change +0.05 for strategies with valid P4 inputs. In
regions with at least 20 positives on at least four assessment weeks, test
regional mean NLL deterioration at +0.005. Flag limited strata and
contradictory regional results separately.

Use ideal-relative deterioration in absolute intercept error at +0.05
and slope error at +0.10. Require absolute intercept ≤0.20 and slope
0.80–1.20. The 0.20 intercept corresponds to about 22% multiplication of
the odds at fixed slope. Require aggregate O/E within 0.80–1.25 and
deterioration in absolute log(O/E) ≤log(1.10). This symmetric proportional
measure penalizes under- and overprediction on equal log scales. Report
absolute intercept shift as a stability metric and preserve all MAE results.
A through-origin H0 NLL deficit above +0.010 triggers review, while the
through-origin comparison remains descriptive.

Prefer latest-history H0 if the cutoff policy can be authenticated and the
realistic age-one cells provide adequate scientific evidence. Consider H2
if it clears all screens and provides a mean NLL benefit of ≥0.001 and a
paired upper CI below zero against H0 throughout the proposed envelope.
Require both horizons and both environmental conditions for each contiguous
age interval. Choose at most one H3 research schedule using development
alone: greatest number of passing predictive cells, then minimum mean
paired NLL across the frozen grid, then shortest half-life. Require the
same practical improvement over the best simpler strategy for research
priority. H3 always lacks a qualified P4 class, independent of predictive
metrics. Report all H3 cells and both endpoint support classes.

## Resource and release boundary

Use 21 Atlas array jobs with eight CPUs, 24 GiB and a 90-minute ceiling
each, at most four concurrent. Allow up to 6 hours for the W50 diagnostics,
secondary evaluation, aggregation and render. Anticipate under 15 GiB on
Atlas. Keep all individual locations, predictor matrices and per-cell
predictions on Atlas. Transfer disclosure-checked aggregate results and
manifest identities only. P6 production and original W50 remain untouched.
