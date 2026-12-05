# W46 input resolution

`REFRESH_INPUT_READINESS_ESTABLISHED` on 2026-12-05. The project owner authorized
removing exact complete-row duplicates from a separate model-specific snapshot
and accepted W46 as the provisional fit endpoint. This decision supersedes the
execution hold in the [December input audit](README.md). Reporting completeness
remains uncertified.

## Observation correction

The original December source SHA-256 is
`a29932fefdf7d6ed0ac12fc1a7401a91ee29c480bb78e846addde14c31740327`.
Atlas retained the first occurrence of each complete-row record and copied the
retained record bytes in source order. The original checksum was unchanged.
The corrected read-only snapshot has 167,239 rows and SHA-256
`53fbb89aa842068a6ac373f9c7f5aa9a703eb024372a7d35408224df6afe85e4`.

The correction removed 86 redundant records from 83 exact duplicate groups,
including 24 removed in the original W16 fit window. The 1,813 December records
after W46 are byte-identical in both snapshots. Base R independently verified
the row counts, source field preservation, and zero remaining complete-row or
date-coordinate duplicates. The exclusion is a project-owner disposition of
repeated rows. Their origin remains unresolved.

## Canonical response checks

Using eight decimal places for diagnostic matching and the original
coordinates for grid assignment, all 164,765 November–December matches mapped
to the same canonical grid cell. All 119,859 matches in the proposed W46
fit window retained their grid assignments, domain membership, and weekly
cell-level counts and occurrence.

Removing the duplicate records affected 78 modeled node-week counts, including
22 in the W16 fit window. Total modeled detections fell by 83 and the maximum
decrease in one node-week was three. Three removed records were outside the
modeled domain. No binary occurrence responses changed.

## Environmental identity and fit window

The focused identity check matched the earlier W46 audit for all 12 dynamic
predictors and 254 raster-sidecar pairs per predictor. W45 and W46 daily input
hashes matched. The frozen raw bundle and protected model and configuration
checksums also matched their recorded identities.

The authorized response period is 2025-W01 through 2026-W46, covering 98 ISO
weeks and 983,626 node-weeks. W47 remains outside the fit. Its weekly products
were unavailable.

## Evidence

- [Correction provenance](observation_correction.json)
- [Corrected and original weekly counts](corrected_observation_weekly_counts.csv)
- [Independent checks and response effects](focused_observation_grid_audit.json)
- [Environmental and protected input identities](preexecution_identity.json)

Atlas audit and wrapper validation job `21429949` completed with exit code
`0:0`. Twelve preflight tests and one output-manifest test passed. Python
compilation, shell syntax checks, and R parsing passed for the initial
safeguard port. A follow-up Atlas test verified that the corrected R guards
accept absent or ordinary destinations and reject real or dangling symlinks.
