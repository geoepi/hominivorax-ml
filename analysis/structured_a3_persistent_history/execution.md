# Atlas study execution

Use the approved Atlas connection and an isolated checkout from a reviewed
commit. Submit jobs to the authorized `disease_ecology` account on the
`atlas` partition. Set the working output root under
`/project/disease_ecology/STGNN-output/structured_a3_persistent_history/`.
The batch scripts source the existing R environment and use the approved
Python runtime.

## W50 diagnostic

Pass the checkout and a new, versioned output directory to `stage_a.sbatch`.
The validation run used one node, 16 CPUs, 24 GiB, and a one-hour ceiling.
All scenario rows, canonical coordinates, and link decompositions at node
level stay in the private study directory. The runner retains each scenario
checkpoint after validation. If a downstream check fails, retain the
checkpoint directory and collect the failed job log. Use `--resume` on a new
job to compare each saved scenario against the exact reconstructed predictor
matrix and re-run only missing inference. Once a figure suite or manifest
is complete, preserve it as an artifact. Use a separate output path for any
later rendering revision.

Stage A predicts W51–W52 exclusively from frozen inputs. It produces a
mechanism manifest and an exact legacy replay comparison. Document the SAE
decision and bind the manifest and validation checksums before beginning
archived scoring.

## Conditional archived comparison

Pass the checkout and a new Stage B directory to `stage_b.sbatch`. Submit
its three modes in this order using Slurm success dependencies.

1. `prepare DECISION_JSON` validates the Stage A decision and checksums,
   archived origin timing, input identities, and saved model eligibility.
2. `origin` runs the indexed origin. Use `--array=0-20%4` with 8 CPUs, 16 GiB,
   and a 90-minute ceiling per task. One index covers all 20 comparisons
   at one origin. Retain the manifest-backed checkpoints. Use the same
   checkout and input commitment when rerunning missing indices.
3. `aggregate` verifies all origin artifacts, computes paired target-week
   scores, evaluates the locked screen, and renders the aggregate figures.
   Allow the bounded preparation and aggregation budget in the protocol.

Use an outcome-blind source-availability inventory to distinguish the
imposed-cutoff archive from any real issue-time data. Keep all row-level
artifacts on Atlas. Inspect aggregate tables and figure manifests before
transferring authorized summaries. Any favorable result is subject to SAE
review before adding a distinct, explicitly selected prospective shadow arm.
