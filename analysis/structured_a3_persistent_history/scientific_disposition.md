# Archived H1 assessment and scientific disposition

**Stage A** `H1_DIAGNOSTIC_MECHANISM_SUPPORTED`

**Stage B** `H1_PERSISTENT_HISTORY_NOT_SUPPORTED`

**Supported H1 envelope** None across observation-history ages 1–5,
environmental ages 2–3, and P6 horizons 1–2. The study does not qualify H1
for a prospective shadow arm. H1 remains selectable in the diagnostic
history constructor. The existing operational and shadow runners use H0.

## Assessment

The full archived comparison covered 21 frozen fits, 20 scenarios per origin,
two targets per scenario, and 8,431,080 node-horizon prediction rows paired across strategies.
The formal W28–W36 assessment used nine target-week blocks per horizon.
The archived completed origin O corresponds to the P6 issue T=O+1 at the
same UTC timestamp. P6 horizons 1 and 2 use archive targets O+2 and O+3.
Environmental ages 2 and 3 use O−1 and O−2. The matched H0 and H1 arms share
the same cutoff C=T−age, fit, scaling, environment, spatial keys and outcomes.
Through-origin H0, using history through O, is a separate theoretical
reference. The rolling origin and target metadata are in the
[origin inventory](results/archived-origin-inventory.json).

All 20 formal assessment cells met the +0.005 joint NLL upper-bound tolerance
against same-cutoff H0. None met the complete screen. All exceeded the
absolute calibration intercept shift tolerance of 0.05. Observed shifts
ranged from 0.254 to 4.834. Eighteen cells exceeded both the expected-count
MAE tolerance of +0.02 and conditional-count MAE tolerance of +0.10. The
development and all-origin summaries likewise yielded zero passing cells.
Both environmental-age conditions produced the same failure pattern.
[Assessment screen](results/assessment-screen.csv)

### Observation-history age 4

H0's target-relative previous-four-week window had no eligible weeks at
both horizons. H1 removed the collapse, and global P4 extrapolative share
fell from 100% to 0–0.49%. Mean joint NLL favored H1 over same-cutoff H0.

| Environmental age | P6 horizon | H1 − H0 mean joint NLL | Paired 95% interval |
|---:|---:|---:|---:|
| 2 | 1 | −0.1080 | [−0.1128, −0.1028] |
| 2 | 2 | −0.1073 | [−0.1121, −0.1012] |
| 3 | 1 | −0.1083 | [−0.1135, −0.1020] |
| 3 | 2 | −0.1077 | [−0.1129, −0.1013] |

Under H1, expected-count MAE was 0.157–0.162 compared with 0.103–0.104
under same-cutoff H0. Positive-count MAE was 1.650–1.670 compared with
1.221–1.235. H1 predicted more reports than observed, with observed-to-expected
ratios of 0.723–0.731. H0 greatly underpredicted, with ratios of 18.25–19.16.
The calibration intercept moved toward zero and crossed it, from approximately
4.43–4.60 to −0.32 to −0.23. The shift still exceeded the locked bound.
Theoretical through-origin H0 scored 0.168–0.172 joint NLL compared with
0.178–0.184 for age-4 H1.
[Absolute metrics](results/assessment-metrics.csv)

Across the four age-4 cells, Mexico joint NLL improved by 0.348–0.351.
U.S. joint NLL rose by roughly 0.0016. Texas joint NLL rose by 0.0061–0.0062,
with all four paired intervals above zero. Joint NLL improved in the border
corridor, in previously unoccupied cells, and in the frontier subset of
previously unoccupied cells within 100 km of prior reports. Mean occurrence
residual Moran's I fell from 0.314–0.317 to 0.164–0.177. Expected-count
residual Moran's I fell from 0.212–0.217 to 0.128–0.134. These improvements
do not offset the locked calibration and count-error failures.
[Paired differences](results/assessment-paired.csv) ·
[Spatial diagnostics](results/assessment-spatial-moran.csv)

## Evidence limits and operational decision

The archive uses a revised observation vintage with imposed weekly cutoffs.
At history ages 2–5, fits, scaling and P4 references can contain information
from after the imposed predictor cutoff. Authenticated historical input
availability and outcome maturity were unavailable for this cohort.
The paired, week-block intervals quantify variation in the archived
assessment. No W50 target outcomes or new prospective runs entered either
stage. The SAE decision applies to this fixed H1 strategy under the
prespecified screen.

There is no accepted H1 maximum history age or reference-state lag. The
W50 H0 registration, current production selector and exact T−1 E0 rule,
W46 model, original W16 qualification, W29/W44 artifacts, W29 rollback
archive, and existing shadow monitoring state retain their recorded
identities. Conditional integration and a new prospective H1 arm were not
eligible under the scientific gate.

## Validation and computation

Thirty-six focused P6 tests passed. Registered W50 H0 reproduced all 20,074
predictions, with exact numeric equality for occurrence, conditional mean,
expected count and novelty. The released legacy W47 fixture reproduced all
30,111 records, including response intervals and uncertainty fields.
The experimental comparisons preserved the 28 non-history predictors.
All eight scenarios and both signed hurdle links were verified. Earlier
diagnostic attempts stopped on an invalid boundary ring, a nullable-column
Boolean reduction, and missing replay metadata in the comparison harness.
The validation then reproduced the scenarios byte for byte and verified
the archived replay using the existing metadata function. A renderer
argument correction reused those results with no new inference.

The archived array completed in 62 minutes 42 seconds across 21 origin jobs,
with a 3.69-hour sum of worker runtimes. Each worker requested 8 CPUs and
16 GiB. The array used at most four concurrent workers. Atlas holds the 12
Stage A figures and seven Stage B figures, raw scenario checkpoints, and
full tables. The repository retains only disclosure-checked aggregate tables,
checksums and operational records. See the [review manifest](results/review-manifest.json)
and [Slurm completion records](results/slurm-completion.csv).
