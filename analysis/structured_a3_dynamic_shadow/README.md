# STRUCTURED_A3 dynamic environmental shadow forecasts

The frozen fitted instance, active selector and exact T−1 production proxy remain governed by the [production runbook](../../docs/production_runbook.md). Shadow products carry `SHADOW_FORECAST_NOT_AUTHORIZED_PRODUCTION`. They use the same P6 calendar, detection-history builder, 34 ordered features, fitted scaling, hurdle inference, fitted-instance P4 references and count predictive distribution. Parameter-bootstrap standard deviations remain null with `NOT_COMPUTED_OPERATIONALLY`.

## Issue time

P6 labels an issue by the ISO week T that starts at Monday 00:00 UTC. Legacy P6 targets T+1, T+2 and T+3, requires exact T−1 environment and permits a history cutoff through T when its receipt passes the timestamp check. Its fitted path checks acceptance by issue time. It does not independently constrain the model training endpoint relative to the issue.

Shadow P6 requires history and fitted training through at most T−1. The actual observation cutoff may be earlier. The history builder uses only detections through that cutoff and advances recency and rolling history to each target. Use the earlier of actual generation start and the nominal issue timestamp as the input information cutoff. Source availability, both shadow receipt creation timestamps, and fitted-instance acceptance must precede that cutoff. Environmental, training and accepted history weeks must have completed by that cutoff. The environmental receipt identifies the latest complete common reference week L(T) authenticated at that time. Age is T−L(T) and the extrapolation to horizon h is T+h−L(T), both measured in whole ISO weeks. All 12 environmental values from L(T) persist unchanged across issued horizons.

P7I labels a completed origin O. Its executable issue timestamp is Monday 00:00 UTC at the start of O+1, and its targets are O+1 through O+3. Training and causal history end at or before O. For the same UTC timestamp, target and reference, P6 T is O+1, P6 age is archived age plus one, and P6 horizon is archived horizon minus one. Extrapolation remains the same. Using the same week label across implementations changes the timestamp and information cutoff. The archived results retain their original labels.

The initial primary envelope is P6 ages **2–3**, horizons **1–2**, and extrapolation **3–5 weeks**. It is the intersection of the task's proposed cap with tested timestamp-matched combinations. A P6 age of 1 corresponds to the untested archive age 0 and a just-completed environmental week cannot pass validation strictly before its ending boundary. P6 horizon 3 corresponds to untested archive horizon 4.

| Case | P6 issue UTC | Reference and result |
| --- | --- | --- |
| Within-year example | 2026-W32 at 2026-08-03 00:00 | W30, age 2, targets W33 and W34, extrapolation 3 and 4. Maximum history and training week W31. |
| ISO-year boundary | 2027-W01 at 2027-01-04 00:00 | 2026-W52, age 2, targets 2027-W02 and W03, extrapolation 3 and 4. Maximum history and training week 2026-W53. |
| Delayed environment | 2026-W50 at 2026-12-07 00:00 | W47 yields age 3 and extrapolation 4 and 5 for W51 and W52 if receipts precede the issue. W46 would yield age 4 and block. |
| Historical replay | 2026-W49 at 2026-11-30 00:00 | W46 yields age 3 and targets W50 and W51. W46 surviving products postdate this issue. An explicitly retrospective run has no prospective evidentiary status. |
| Prospective example | 2026-W50 at 2026-12-07 00:00 | A complete W47 or W48 vintage and an authenticated causal history are required. After committing those exact identities, generation and registration can occur before the nominal boundary while W51 and W52 remain the targets. |

The [accepted latency evidence](../structured_a3_environmental_latency/evidence.md) retains `ENVIRONMENTAL_LATENCY_EVIDENCE_INSUFFICIENT`. The simulated dynamic persistence proxy passed ages 1–3 and extrapolations through six weeks in archive timing. Equal trailing means passed through age 2. None of the weighted proxies met the locked improvement threshold. Age 4 at horizon 3 failed the global extrapolative-share tolerance. As-issued historical availability and outcome maturity remain unauthenticated. Review support shifts in Mexico explicitly.

## Operation

Use a separate Atlas checkout and the existing P6 Python environment. Keep source data, receipts with restricted paths, and row-level outputs on Atlas. The default namespace is `/project/disease_ecology/STGNN-output/structured_a3_shadow_forecasts/v1`. Restrict writes to the responsible operators. Retain exact input vintages and restrict later upstream replacements from reusing their receipt identities. A checksum change fails preflight. The official production launcher and publisher use their existing entrypoints and directories.

Use `p6_shadow.py environment-receipt --issue-week WEEK --atlas-config "$SELECTOR" --portfolio PATH` with the validated cds-datagrab portfolio manifest and reference ISO week. The command reads UTC acquisition and aggregation completion from the portfolio's Slurm accounting, verifies all seven input hashes for every product, checks processing identity, verifies canonical geometry and finite support, and binds the exact weekly rasters, sidecars and portfolio manifest. Availability is the current verified creation time. The receipt cannot establish prior provider release or prior issue availability.

Use `p6_shadow.py history-receipt` with a JSON declaration containing:

- `source`, `source_release_receipt`, `canonical_assignment` and `classification` file records, each with absolute `path` and `sha256`.
- `source_available_at_utc` from an independently retained, operator-authenticated release receipt. The release receipt contains `source`, `available_at_utc` and `evidence_class: SOURCE_RELEASE_VERIFIED_FOR_FORWARD_USE` for a prospective issue.
- `canonical_nodes_sha256` and the classifier provenance. The assignment record contains `source`, `classification`, `canonical_nodes_sha256`, `canonical_mask_sha256`, `duplicate_disposition` and `evidence_class: CANONICAL_CLASSIFICATION_VERIFIED_FOR_FORWARD_USE` for a prospective issue.
- `cutoff_week`, `latest_observed_week`, `duplicate_disposition` and `reporting_limitations`. The cutoff describes accepted history actually available to the issue. The last recorded detection week alone provides no completeness determination.

With the accepted history receipt and the canonical active Atlas selector, commit preflight before the nominal issue. As soon as that succeeds, the issue command can generate and register the forecast. Finish both steps before the first target week begins. Use the repository's Atlas CPU environment and a suitable Slurm allocation for inference. Use the same checkout and input records for both commands.

The issue label and nominal time define target indexing. The manifest stores the actual information cutoff, receipt availability, generation start and completion. The registry stores the actual registration time and elapsed lead to each target at publication. It records whether generation preceded the nominal issue and the signed hours from registration to that nominal time. Environmental age and observation-history age use the same nominal reference. For a reviewed executable update, `plan --prior-commitment-sha256 SHA` can append a successor while verifying that model, receipt, predictor and paired-control identities are unchanged. Use `issue --expected-commitment-sha256 SHA` to require that exact successor at execution.

```bash
python analysis/p6_production_hardening/scripts/p6_shadow.py plan \
  --issue-week "$ISSUE_WEEK" --atlas-config "$SELECTOR" --history "$HISTORY_RECEIPT"
python analysis/p6_production_hardening/scripts/p6_shadow.py issue \
  --issue-week "$ISSUE_WEEK" --atlas-config "$SELECTOR" --history "$HISTORY_RECEIPT"
```

Registry records under `registry/prospective/<issue>` include blocked attempts, successive immutable pre-issue commitments and, if issued, the immutable registration. The latest commitment must still match the exact inputs at issue. Runs use a distinct file name and parquet classification. State for official production stays with its existing production receipts and manifests. Historical replay uses the separate `replay` action and registry, with optional isolated fixture roots under `v1/fixtures`. No age-4 experimental execution is enabled.

The shadow assessment also runs legacy P6 readiness. A paired comparator requires the existing P6 production receipt, compatible environmental data and the same history classification digest, cutoff and availability. It requires byte-equivalent non-environmental predictors and an exact pre-issue commitment to the legacy receipt and matrix. The comparator has the same shadow classification and targets as its pair. Blocked legacy readiness is preserved in the shadow attempt.

## Delayed outcomes

Run `p6_shadow_outcomes.py --registration PATH --vintage PATH` with a registered prospective issue and an authenticated `outcome_vintage` JSON. The vintage includes file records for `source`, `source_release_receipt`, `canonical_assignment` and `classification`, plus `canonical_nodes_sha256`, `available_at_utc`, `reporting_through_week`, and `coverage_rule: EXPLICIT_REPORTING_THROUGH_WEEK`. Preserve each archived input release and use the same canonical classifier and duplicate disposition. Availability and declared reporting coverage gate linking. The archive records first counts, revisions, age and observed stability for covered targets and retains prediction identities. Formal evaluation remains pending until reporting maturity is established.
