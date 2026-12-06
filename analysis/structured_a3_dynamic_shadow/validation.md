# Shadow forecast validation and production isolation

The implementation is classification D because it enables a new operational input pathway for an unchanged scientific specification. Validation uses the focused Python P6 regression suite, an isolated Atlas historical replay and exact comparison against the released legacy P6 fixture. Comprehensive P0–P7 requalification and model refitting are outside scope.

| Check | Result |
| --- | --- |
| Focused synthetic and production regression tests | 31 passed on Atlas for `da0adbda67fbcb3ee80788bfb919e54ae08c9a03`, job `21430948`. |
| No-refit shadow inference | Job `21430945` completed on the accepted W46 fitted instance, using reference W46 and the W49 issue label, with horizons 1–2. The artifacts are labeled historical replay and shadow. |
| Released legacy replay parity | The same compatibility job ran the existing W47 P6 regression fixture and reproduced all 30,111 rows exactly, including predictions, intervals, support and nullable uncertainty fields. |
| Issue integrity | Exact synthetic time and receipt tests cover rollover at W53, creation at the issue boundary, recent vs earlier eligible vintages, stale references, extrapolation limits, artifact checksums and duplicate registration. |
| Disclosure inspection | The two age-4 tables contain 4 paired and 84 benchmark aggregate rows, all exact selections from the already published PR 40 tables. Restricted source rows, classified observations, rasters and forecast rows remain on Atlas. |
| Repository hygiene | GitHub Actions passed for `da0adbda67fbcb3ee80788bfb919e54ae08c9a03`. The local Windows hygiene invocation could not load Ruby Psych. |

The isolated Atlas fixture encountered the same PROJ database lookup warning documented for the released W46 environment. It completed the existing normalized geometry checks and exact legacy parity. The replay provides compatibility evidence only. Its fixture receipts are ineligible for forward use.

## Protected identity comparison

The December [activation](../structured_a3_data_refresh_2026w46/p6_activation.md) and [pre-execution](../structured_a3_data_refresh_2026w46/preexecution_identity.json) records supply the baseline digests. Read-only Atlas probes reproduced the following digests after the shadow implementation.

| Protected item | Baseline and after SHA-256 |
| --- | --- |
| Active selector | `bcaa0493d446d73ac774970f3545dd177e351b29619412e597f6c66887f20c4d` |
| Active P6 configuration | `5e8928dcd629a31e89285f253313e7d76ae5afd35b54c87fc0cfbb6e1409ca2b` |
| W46 fitted model | `6ab6ddcfa626185673c9aa09a374948c1f7c58628f04432238f39db7dc578fe8` |
| W44 historical fitted model | `b1a66a65efbb9a65f6a4c966044d2f87576ee7e6a1d1a294c0fb1855f684f53b` |
| W29 historical fitted model | `1cb694f4323ac2d05d973b5631539bd4e3a95ed3ffe3a7405a9e35c6b377092e` |
| W29 rollback selector | `f51038b5fe553f1281418d7ed2c9f1060ca8fe32957708c80bbc7332b89b1e3d` |
| W16 qualification fitted model | `8a6a0a32a1a1e56f810b6aa1eafec5207dc3ac8d45cdf2270999f9721f080d1e` |
| W16 qualification manifest | `9d7bc7b9ce41263064104aa933e75771b2b918ed853e4e34145db83c3a2c8f61` |

The deployed `v1.0.3-research` and exact T−1 E0 contract remain active. The shadow runner uses a separate checkout and namespace, and official publishers continue using the existing production entrypoints. No deployment, model selection, release, production proxy or official product was switched or replaced.
