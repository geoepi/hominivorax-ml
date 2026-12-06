# W50 history sensitivity and archived evaluation protocol

## History construction

P6 uses the corrected source classification and canonical node assignment. Count
retained reports by ISO week and model node. A positive count identifies a
detection cell for that week. For each state week, the canonical projected-grid
builder computes distances in kilometres to the nearest prior detection and to
the nearest detection in the four immediately preceding weeks. It also computes
integer weeks since the most recent detection within 50 km. The current week's
detections enter the state only after that week's descriptors are constructed.

In the frozen order, the three values are distance to any prior detection,
distance to a detection in the previous four weeks, and weeks since a detection
within 50 km. Replace unavailable distances and recency with their respective
fitted front-feature manifest placeholders, apply log1p, then append the three
original availability indicators in the same order. Apply the selected fit's
saved means and standard deviations during inference.

H0 evaluates this state at each target. H1 evaluates it once at C+1 and
persists all six columns, including recency and availability. Both use reports
through C and retain target-relative calendar features. When C is W46, the H1
previous-four window is W43–W46. With C at W49, it is W46–W49, including the
partial W49 vintage covering reports through December 3. Calendar completion and
reporting maturity are distinct.

For nominal issue T, target T+h, environmental reference E and history cutoff
C, the two ages are T−E and T−C. The respective environmental extrapolation and
H1 reference lag are T+h−E and T+h−(C+1). Record elapsed UTC lead times separately.

## Stage A gate

Use the registered W50 predictor matrix, environment W47, unchanged W46 fit,
original cutoff receipt, and targets W51–W52. Reproduce registered predictor
SHA-256, keys, support, intervals, and numeric predictions to absolute tolerance
1e-10. Require pointwise equality in all 28 non-history predictors and all
within-reference H1 history columns. Check causality and year boundaries using
synthetic cases. Compare plan thresholds 0.01, 0.025, 0.05, 0.10 for occurrence.
Use geographic masks and occupation and distance strata frozen at W46.

Require both history-window range violations to decrease and absolute global
extrapolative share to improve by more than five percentage points at each
structurally collapsed registered horizon. Verify meaningful spatial variation
and examine signed link contributions, geographic transitions, and totals in
context of the fitted W46 and recent recorded counts. An increase in predictions
alone does not pass. If evidence is inadequate or the mechanism fails, stop
before Stage B. This gate is specific to the W50 mechanism. No W51 or W52
outcomes enter this stage.

## Stage B design, conditional on Stage A

Use archived fits through completed origin O for the 21 compatible origins
2026-W16 through W36, with P6 issue T=O+1. P6 horizons 1 and 2 use archive targets
O+2 and O+3 at both environments E=O−1 and E=O−2. For history ages 1–5, set
C=T−age. Compare H1 with H0 at the same C, using identical fit, scaling, P4
references, environment, calendar, targets, assessment outcomes and keys. A
separate theoretical reference uses H0 with cutoff O. When C precedes O, the
fit and its preprocessing may already contain history after C. Treat this
experiment as SIMULATED_OBSERVATION_HISTORY_LATENCY under a fixed fit. Report
calendar and vintage limitations separately. This experiment supplies no
as-issued or prospective evidence.

Use W16–W25 for development summaries and W28–W36 for formal assessment. W26–W27
may enter all-origin descriptive summaries only. Freeze geography, occupancy
and frontier strata from H0 causal history at each shared C. A target-relative
recent window has max(0, 5−history age−h) eligible weeks. Review structurally
empty windows separately. Retain the full available origin roster, identity
and failure inventory and disclose non-estimable comparisons.

Use paired joint hurdle NLL as primary loss. Compare differences by history
age, environment age and horizon using 199 paired target-week block bootstrap
replicates (seed 20261029) at fixed horizon. Require at least 99% paired keys and
both mean and upper 95% bound <= +0.005. Preserve the PR #40 practical
tolerances for Brier (+0.002), relative AP loss (5%), absolute calibration
intercept shift (0.05), expected count MAE (+0.02), conditional MAE (+0.10),
previously unoccupied Brier (+0.002), and extrapolative support share (+0.05).
Report occurrence AP, Brier, log loss, calibration slope and intercept,
conditional count error and NLL, expected count error and observed/predicted
ratios, interval coverage and width, spatial residual Moran's I, novelty and
support causes, geographic and frontier strata. Require support mitigation in
collapsed strata apart from the accuracy nondegradation screen. Investigate
sparse or contradictory Mexico, U.S., frontier and unoccupied results before
confirming any contiguous age-by-horizon envelope. A failed cell cannot be
overridden by pooled results. This design can support only experimental
prospective shadow evaluation subject to SAE review.


The implementation records a second descriptive contrast against H0 through O.
The same-age matched H0 comparison is the primary screen. Apply the same
five-point extrapolative-share tolerance separately in Mexico and the U.S.
Measure frontier Brier deterioration at the existing 0.002 tolerance among
previously unoccupied cells within 100 km of prior reports. In the collapsed
cells, require at least a five-percentage-point reduction in global
extrapolative share. Report the named frontier group separately from all
previously unoccupied cells.

Plan 20 scenarios across two target weeks per archived fit for 8,431,080 total
node-horizon predictions. The through-O H0 reference already appears in each
environment under history age 1. Use 21 origin workers with 8 CPUs, 16 GiB,
a 90-minute ceiling and at most four simultaneous jobs. Allow up to 6 GiB of
study storage and two additional hours for preparation and aggregation. Check
the plan against the verified archive and storage inventory before running.
Preserve successful origin checkpoints. Re-run only failed origins under a
matching input and code identity. The archive contains no verified
as-available source vintages or mature-outcome receipts for this panel.
