# Current model and repository status

**Status date** 2026-12-05.

The supported architecture is the frozen 34-predictor `STRUCTURED_A3`
spatiotemporal hurdle specification. W16 remains the immutable original
scientific qualification reference. The project owner adopted the
[routine refresh policy](routine_model_refresh.md) and accepted W46 as the
latest validated refit under the unchanged specification.

**Candidate status:** W46 routine fit accepted. Operational activation blocked.

| Fitted instance | Fit horizon | Model SHA-256 | Scientific and operational disposition |
| --- | --- | --- | --- |
| Original W16 | 2025-W01–2026-W16 | `8a6a0a32a1a1e56f810b6aa1eafec5207dc3ac8d45cdf2270999f9721f080d1e` | Immutable original qualification reference and the identity pinned by the repository P6 contract. |
| W29 | 2025-W01–2026-W29 | `1cb694f4323ac2d05d973b5631539bd4e3a95ed3ffe3a7405a9e35c6b377092e` | Atlas production configuration selects this artifact for the released no-refit scorer. |
| W44 | 2025-W01–2026-W44 | `b1a66a65efbb9a65f6a4c966044d2f87576ee7e6a1d1a294c0fb1855f684f53b` | Historical candidate full fit with recorded disposition `CANDIDATE_READY_FOR_REVIEW_NOT_PRODUCTION_QUALIFIED`. Its Q1 retrospective scientific qualification decision remains `NOT_ASSIGNED` because target maturity was uncertified. |
| `STRUCTURED_A3_2026W46` | 2025-W01–2026-W46 | `6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8` | Routine fit accepted. Operational activation is blocked by the P6 model/support binding and missing issue-time inputs. No independent prospective improvement has been demonstrated. |

The W46 endpoint is provisional. Reporting completeness and CRS authority
normalization remain unresolved. The [W46 activation record](../../analysis/structured_a3_data_refresh_2026w46/operational_activation.md)
records the verified model and configuration identities, the
`v1.0.1-research` manifest declaration versus the `v1.0.2-research` checkout,
and the readiness gate. The existing Atlas production selection remains in
place. See the [data and artifact map](data_artifact_map.md) for locations.

## Scientific findings and limitations

- The A3 development comparison advanced and the `STRUCTURED A3 DEVELOPMENT
  SPECIFICATION FROZEN` disposition remains the supported architecture.
- A4, A5, A5B, and evaluated A6 alternatives were not selected. Their evidence
  and exact decision codes are in the [model-development decision
  register](model_development_decisions.md).
- The completed point-level investigation decision is
  `POINT_PROXIMITY_CHALLENGER_NOT_JUSTIFIED`. The descriptive same-week
  nearest-neighbour median was approximately 1.45 km; opportunistic reporting
  limits interpretation, and the tested history features were redundant with
  the frozen A3 predictors.
- Residual spatial correlation remains a diagnostic and scientific limitation.
  It is not a new pass/fail requirement to eliminate spatial autocorrelation.
- Predictions describe recorded reports, not organism abundance. Issue-time
  environmental availability, outcome maturity, frontier support, and
  historical data revisions limit transfer claims.

## Execution pathways

The P6 operational inference command, P0–P5 descriptive full-fit and
evaluation pipeline, and routine refresh workflow have distinct contracts.
See the [production entrypoint inventory](../release/production_entrypoint_inventory.md)
and [production runbook](../production_runbook.md). Independent monitoring
uses registered issue-time predictions and mature outcomes.
