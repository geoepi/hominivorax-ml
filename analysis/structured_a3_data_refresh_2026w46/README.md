# STRUCTURED_A3 December 2026 refresh input audit

## Decision

`REFRESH_BLOCKED_BY_INPUT_DATA` as of 2026-12-05. The December 3 source has
83 exact duplicate groups and 86 redundant records in the proposed fit window.
The accepted November 13 source had zero duplicate date/location keys. The
response builder counts each included record. Fitting requires a corrected,
checksummed source or a documented disposition of the repeated records under
the frozen response contract.

W46 was provisional. The proposed fit window was 2025-W01 through 2026-W46
(98 ISO weeks, 983,626 node-weeks across 10,037 nodes). The environmental
products support W46. Reporting completeness for W46 is uncertified.

## Observations and source revisions

The December file has 167,325 rows dated 2022-02-10 through 2026-12-03. The
named schema, required values, ISO dates, and coordinate checks passed.
Exact text rows, exact decimal keys, and float64 keys each identified 83
duplicate groups. Twenty-four groups occur within the original W16 training
period. All three source checksums were stable across the audit.

| Week | Accepted November source | December source |
| --- | ---: | ---: |
| 2026-W44 | 911 | 932 |
| 2026-W45 | 668 | 735 |
| 2026-W46 | 300 | 937 |
| 2026-W47 | 0 | 826 |
| 2026-W48 | 0 | 817 |
| 2026-W49 | 0 | 170 |

A zero indicates no records in that file. W49 observations end on December 3.
The 1,813 records after W46 were retained for revision and completeness review.

| December comparison using exact coordinates | Retained | Added or changed | Removed or changed |
| --- | ---: | ---: | ---: |
| Accepted November, 2025-W01 through W46, date/coordinate/host | 83,716 | 36,889 | 36,144 |
| Accepted November, W16 frozen fit window, date/coordinate/host | 56,540 | 34,465 | 34,465 |
| Original frozen source, W16 fit window, date/coordinate | 79,257 | 11,748 | 0 |
| Original frozen source, W16 fit window, date/coordinate/host | 27,169 | 63,836 | 52,088 |

Matching November to December at eight decimal places for diagnosis recovered
all 91,005 November records in the W16 fit window, with host included.
Through W46, the same diagnostic retained 119,859 records with 746 added or
changed and one removed or changed. Float64 matching reproduced the
exact-decimal counts. The eight-place result is consistent with coordinate
precision differences accounting for most exact-key turnover. Source processing
provenance and the duplicate records require clarification. No source
coordinates or records were changed, and no deduplication was applied.

## Environmental predictors

All 12 frozen dynamic predictors have 254 contiguous weekly rasters and
sidecars from 2022-W01 through 2026-W46. Raster checksums matched the sidecars,
processing and grid signatures matched the W44 reference, and values were finite
at all 10,037 model nodes. W45 and W46 each had seven daily inputs per
predictor with checksums matching the sidecars. All 8,190,192 values in the
original 68-week fit window matched the frozen dynamic array exactly at the
established absolute tolerance of `1e-6`. The frozen bundle checksum also
matched its W44 audit reference.

All predictors had daily rasters for November 16–21. November 22 daily rasters
and W47 weekly rasters were absent. Projection parameters, WGS84 datum,
kilometre units, affine transform, and grid dimensions matched the canonical
mask. Authority-code normalization was unavailable because Atlas PROJ could
not find `proj.db`.

## Workflow and isolation

The review compared GitHub `main` at `215aebb` with the consolidated W44 branch
at `92caffc`. The W44 branch contains hardening commit `8e72aa6`, including its
Task 2A, Task 2E, and full-fit preflight and output safeguards. The Task 2E
wrapper on `main` still contains the October observation path and output
fallback. The W46 input gate stopped execution before any wrapper changes or
submissions.

The W16 model and freeze manifest, W29 model, W44 model and master inventory,
production checkout commit, and production configuration matched their
documented identities. The deployment manifest was found and checksummed under
`STGNN-production-config`. Its previously documented path under the production
code checkout was absent. Active release-tag identity and a file-by-file
deployment hash baseline were unavailable.

The candidate output path remained absent. No Slurm jobs were submitted.
No Task 2A bundle, Task 2E response, causal features, fit, predictions, or
rasters were produced. Optimizer status, product checksums, and the W44
comparison are unavailable. No scientific qualification or deployment occurred.
W44 remains the latest completed candidate.

## Evidence

- [Observation audit and source provenance](observation_audit.json)
- [Weekly observation counts](observation_weekly_counts.csv)
- [Precision and duplicate diagnostics](observation_revision_diagnostics.json)
- [Environmental inventory and existing artifact checksums](environmental_audit.json)

The approved WSL ControlMaster and existing Atlas Python environment were used.
Audit scripts and logs are retained under
`/project/disease_ecology/STGNN-output/audits/structured_a3_refresh_2026w46_20261203`.
The repository diff is category A and records the completed input audits.
Model and batch-workflow validation were omitted because the input gate
stopped execution.
