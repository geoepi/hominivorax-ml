# W46 routine acceptance and operational compatibility

## Decision

On 2026-12-05 the project owner adopted the
[routine refresh policy](../../docs/current/routine_model_refresh.md) and
accepted the completed `STRUCTURED_A3_2026W46` fit. Scientific qualification
remains anchored to the immutable W16 reference. Routine W46 fit acceptance
is based on its [candidate validation](candidate_refresh.md), including
optimizer, causality, raster, integrity and descriptive comparison checks.
No new fit or scientific qualification was run. Provisional W46 reporting
completeness and CRS authority-code normalization remain limitations.

Accepted model SHA-256
`6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8`.
The fit uses the [corrected December source](input_resolution.md),
98 weeks from 2025-W01 through 2026-W46, and 10,037 canonical nodes.
Its products and scaling record remain in the versioned Atlas output root.

## Atlas deployment reconciliation

| Surface | Verified result |
| --- | --- |
| Configured no-refit scorer | The deployed path resolver selects W29 at `/project/disease_ecology/STGNN-output/structured_a3_fullfit/model/fullfit_a3_model.json`, SHA-256 `1cb694f4323ac2d05d973b5631539bd4e3a95ed3ffe3a7405a9e35c6b377092e`. The deployed manifest passes the existing scorer's validation and declares W29 fit and evaluation cutoffs. |
| Protected Atlas YAML | `/project/disease_ecology/STGNN-production-config/atlas-production.yaml`, SHA-256 `f51038b5fe553f1281418d7ed2c9f1060ca8fe32957708c80bbc7332b89b1e3d`. |
| Deployment manifest | `/project/disease_ecology/STGNN-production-config/deployment_manifest.yaml`, SHA-256 `0eb09ffe304a929edb0f4d0018b8a0a9eac661fe1b93f95f54be12af10f8a46d`. It declares `v1.0.1-research` at `9fa3bbf2896c2bdd6009ad140b158f736b0ef9d9`. |
| Atlas production checkout | `v1.0.2-research` at `b1095e7fc8ef94ce4613aa7adcdc643e76a2e927`. Its tracked tree lacks the P6 entrypoint. |
| Repository P6 contract | The P6 configuration and model loader pin the W16 hash and schema. The archived P4 reference identifies the W16 model. These are distinct from the W29 scorer binding. |

## Operational compatibility result

Activation is blocked. Five existing P6 contract tests passed on Atlas. A
trial binding using the verified W46 hash was rejected by the unmodified P6
guard with `PRODUCTION_CONFIG_MODEL_MISMATCH` and
`BLOCKED_MODEL_INTEGRITY`. The W46 artifact carries scaled inputs under
`scaling`; P6's current predictor expects the W16 `preprocessing` schema.
Replacing only the configured path or expected hash would leave the model,
configuration, input and support bindings inconsistent. The W29 no-refit
scorer uses supported weeks with outcomes and cannot serve as h=1–3 E0
inference.

The W46 response and history bundle ends at 2026-W46. All 12 W46 environment
rasters exist. The checked source has zero weekly rasters for W47, W48, or
W49. A W47 replay could use W46 as its E0 reference, but the existing P6
loader still requires W47 and W48–W50 target predictor rows. W49 and
W50 issue weeks require W48 and W49 E0 inputs, respectively. Neither reference
is present. A historical replay would provide operational compatibility
evidence only.

A compatible release must verify and consume the W46 checksum and fitted
scaling, use verifiable issue-time environmental and strictly causal history
inputs, and produce all three forecast horizons with the established E0
and product aggregation rules. Use the existing outcome-free deterministic
support method on the W46 training reference and verify predictive intervals
against W46 predictions. Bootstrap parameter uncertainty requires W46-specific
evidence or explicit unavailable status under a consumer-validated existing
output contract. The W16 reference is kept for scientific provenance. A
complete staged inference run must exercise support, interval and provenance
joins as well as output verification and rollback.

## Production and monitoring

The current Atlas configuration and manifest retain their recorded checksums
at the paths above. W29 remains the selected scorer artifact, and the
original W16, W29, W44 and W46 artifacts are retained. There was no production
switch. The existing configuration, manifest and checkout remain in place
as the baseline for a future versioned rollback capture. No alternate
configuration or release tag was installed.

W46's routine fit acceptance records a validated updated instance of the
established specification. The fitted-period evidence does not demonstrate
improved prospective performance. Independent monitoring will use registered
issue-time forecasts and outcomes that meet target maturity and provenance
requirements.

[Machine-readable compatibility and identity record](operational_compatibility.json)
