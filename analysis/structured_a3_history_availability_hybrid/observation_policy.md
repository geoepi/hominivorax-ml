# Observation roles and latest recorded history

STRUCTURED_A3 separates the acceptance of training responses, causal
prediction history, and evaluation outcomes.

| Role | Evidence used |
|---|---|
| Training response | Accepted release, duplicates and revisions reviewed, an accepted fitting endpoint, and documented completeness limitations. |
| Prediction history | Checksummed release and canonical node assignment, authenticated availability before the information cutoff, accepted duplicate handling, causally eligible dates, and explicit reporting limitations. |
| Evaluation outcome | Authenticated release vintages, reporting-coverage evidence and outcome-maturity criteria for confirmatory assessment. |

The experimental `LATEST_AUTHENTICATED_RECORDED_HISTORY_V1` policy selects
the latest eligible authenticated release using its source and classification
availability and creation times. Source validation uses the existing P6
forward-use release and canonical assignment evidence. Tied timestamps that
identify different source or classification bytes fail validation. History
cutoff is independent of the frozen fit endpoint. The policy uses the earlier
of actual generation and nominal issue as the information cutoff when
evaluating the committed W50 inputs. The original early-generation procedure
remains in force. A future operational workflow must carry the cutoff in the
committed receipt and enforce the same rule.

The classified W50 artifact retains an occurrence date and ISO week on each
row. The diagnostic requires consistent date and week, a definite UTC
information cutoff, and dates strictly before that cutoff's UTC day.
Subdaily event times are unavailable, so same-day observations cannot enter
this experimental policy from this date-only input. Without dates, an
authenticated source-vintage and classification receipt would have to attest
that the assigned records preceded the cutoff. The current implementation
fails closed when dates are missing. It also rejects vintages whose latest
recorded week reaches the first target.

A partial calendar week can contain legitimate recorded history. An absence
of known reports expresses the state of the authenticated source snapshot.
It cannot certify the absence of detections or reporting coverage. Neither
the date of the last detection nor the passing of an ISO week proves
reporting maturity. The current release has no independently verified latest
reporting-complete week. A partial nominal issue week (age zero) falls
outside the evaluated age range. Prospective eligibility for a partial week
requires a separate policy and study decision.

The December W50 vintage and its classified assignments were available on
December 5 at 20:57:51 UTC and December 6 at 17:23:47 UTC, respectively.
Its latest recorded observation was December 3 in partial W49. W48 was
the latest week ended before that record. The registration retained its
original W46 causal cutoff. Latest-history predictions in this study are
development-informed W50 sensitivity products.

## Projection strategies

H0 computes all six descriptors at each target using detections up to C.
H1 persists all six descriptors as of C+1. The previous H1 disposition
remains `H1_PERSISTENT_HISTORY_NOT_SUPPORTED`.

H2 preserves the two spatial distances, all three availability indicators,
and unavailable recency placeholders from H1. It adds target lag to valid
local recency on the original week scale before log1p and fitted scaling.
Valid recency matches H0 exactly on the original scale with fixed C.

H3 blends the two fitted linear predictors separately before applying the
original clips, inverse links and zero-truncated count calculations. The
same attenuation weight applies to both fitted components. The 2-, 4-
and 6-week schedules are development assumptions. Zero and unit weights
recover their endpoints. The separate probability and conditional count
components are bounded by their endpoints. Their product can move outside
the endpoint products when the components change in opposite directions.
H3 has no qualified P4 predictor-space class. The experiment retains actual
H0 and H1 endpoint P4 classes, novelty, and range violations.
