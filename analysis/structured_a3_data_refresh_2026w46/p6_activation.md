# STRUCTURED_A3 W46 operational activation

**Disposition** `STRUCTURED_A3_2026W46_ACTIVE_PRODUCTION` as of 2026-12-05.

| State | Verified identity or result |
| --- | --- |
| Scientific specification | Frozen `STRUCTURED_A3` 34-predictor hurdle specification, with W16 as the immutable original qualification reference. |
| Latest accepted fitted instance | `STRUCTURED_A3_2026W46`, training 2025-W01 through provisional 2026-W46. |
| Active operational inference instance | `STRUCTURED_A3_2026W46`. Both the released no-refit resolver and P6 resolved SHA-256 `6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8` through the live Atlas selector. |
| Issue W49 | `BLOCKED_INPUT_MISSING`. E0 requires W48. None of the 12 weekly products or the issue receipt was available. |
| Issue W50 | `BLOCKED_INPUT_MISSING`. E0 requires W49. None of the 12 weekly products or the issue receipt was available. The post-activation P6 check still selected W46. |

The W46 fit uses the same accepted [December input vintage](input_resolution.md).
The reporting-completeness and CRS authority-code limitations remain. The
[pre-activation hold](operational_activation.md) is retained as historical
evidence. The replay and the fitted-period results do not provide prospective
performance evidence.

## Deployment and rollback identities

The annotated release `v1.0.3-research` resolves to
`a5f1312b60b3c07347255a84193b504c2c3fa5f1`. It is checked out separately from the prior W29 release.
Atlas selects it through
`/project/disease_ecology/STGNN-production-config/atlas-production.yaml`.

| Artifact | SHA-256 |
| --- | --- |
| Active Atlas selector | `bcaa0493d446d73ac774970f3545dd177e351b29619412e597f6c66887f20c4d` |
| Versioned deployment manifest | `c6f821cd858ac516c78259209353e6a5f02fa8324e4c526235d50a2d45871343` |
| Versioned P6 configuration | `5e8928dcd629a31e89285f253313e7d76ae5afd35b54c87fc0cfbb6e1409ca2b` |
| W46 deterministic support manifest | `75aae4501bcd0274ace0c1fc2c93bc96477ca6c4b9aef52f9d7d5bfdd72e4ec0` |
| Previous W29 selector | `f51038b5fe553f1281418d7ed2c9f1060ca8fe32957708c80bbc7332b89b1e3d` |
| Previous deployment manifest | `0eb09ffe304a929edb0f4d0018b8a0a9eac661fe1b93f95f54be12af10f8a46d` |

The previous selector and manifest are archived at
`/project/disease_ecology/STGNN-production-config/rollback/structured-a3-before-w46`. Their archived hashes match the recorded
pre-change values. The previous production checkout and historical W16,
W29, and W44 fitted artifacts retain their verified identities. The selector
switch used a compare-and-replace check; the original selector file mode and
owner were preserved. The operator-owned versioned configuration, model data,
and replay outputs remain on Atlas.

## Compatibility and issue results

- Atlas Slurm job `21430006` rebuilt the P4 deterministic range and
  leave-one-out kNN reference from all 983,626 W46 training rows using the
  stored W46 scaling. It used the unchanged P4 method. It did not fit new
  coefficients. The reference manifest binds the W46 model, fit provenance
  and scaling digests. W16 numeric references were not reused.
- Atlas job `21430013` passed 21 focused tests. It resolved the original
  W16 model under the legacy configuration and W46 under the staged Atlas
  selector. It tested missing inputs without fallback and completed a
  labeled W47 replay using the archived W46 environment and history cut off
  at W46. This produces h1–h3 for W48–W50 with no target outcomes.
- The independent P6 verifier checked all 30,111 replay rows and digest
  `7c1ae188ccb3490a1c39d67579d5b7458e3184fa1427a04ad8dc57e405468141`. It verified exact model identity,
  horizons, canonical keys, E0 metadata, expected-count identity, interval
  validity, and uncertainty status. Neither readiness probe wrote
  predictions. The active selector reproduced the W50 blocked status.
- Count predictive intervals were computed from the existing exact hurdle
  distribution. Bootstrap parameter uncertainty is explicitly unavailable
  under the existing nullable output contract. It would require additional
  instance-specific model fits, which were outside this activation. No W16
  uncertainty estimates were substituted.

The initial Atlas smoke job `21430011` caught a Boolean reduction error in
the new output check and stopped before running a replay. The successful job
used the corrected check. The separate selector tests exercised activation,
verification, and rollback, including corrupt and stale configurations.
Authority-code normalization remains limited by the Atlas PROJ environment.

See the [versioned P6 contract](../../docs/current/p6_fitted_instances.md)
and [quantitative activation record](p6_activation.json).
