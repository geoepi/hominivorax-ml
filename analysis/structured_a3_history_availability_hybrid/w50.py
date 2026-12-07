"""Reuse validated W50 checkpoints and score hybrid and attenuated diagnostics."""

import argparse
from datetime import timedelta
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

import stage_a as original
from strategies import (PROXIES, POLICY, SCHEDULES, UNQUALIFIED, attenuation, attenuate,
                        hybrid, inverse_hurdle, latest_recorded_history, state_age)
from stage_a import contract, p6, shadow, record, require, read, verified
from stage_b import p5a

PRIOR = original.ATLAS / "structured_a3_persistent_history/w50-stage-a-v2"
ARTIFACTS_SHA = "45c3ef6a5920c85d9a4a5fc54524bca38e7405945133758f2a48de355e31bac1"
VALIDATION_SHA = "52ebae63789013dda6e14ef53dd4070170f4b6979ff17c9f90972e861c962c9e"
LINKS = ["occurrence:total", "count:total"]
METRICS = original.METRICS
KEYS = original.KEYS
ORDER = original.ORDER
HISTORY_COLS = original.HISTORY_COLS


def exact_archive(out):
    prior_manifest = verified({"path": str(PRIOR / "artifact-manifest.json"), "sha256": ARTIFACTS_SHA},
                              PRIOR, "H1 study artifact manifest")
    validation_path = verified({"path": str(PRIOR / "stage-a.json"), "sha256": VALIDATION_SHA},
                               PRIOR, "H1 study validation")
    inventory = {entry["path"]: entry for entry in read(prior_manifest)["artifacts"]}
    validation = read(validation_path)
    protected = original.frozen_identities()
    _, fit, active = shadow.active_model(shadow.ATLAS_SELECTOR)
    require(all(active[name] == validation["model"][name] for name in ("model_sha256", "selector_sha256",
                "config_sha256", "instance_manifest_sha256", "support_sha256")), "W50 model identity changed")
    generation = contract.utc(validation["registered_information_cutoff_utc"])
    targets = validation["targets"]
    receipt = read(original.HISTORY)
    availability, classified = latest_recorded_history(fit, [receipt], generation, targets)
    require(availability["latest_observed_week"] == "2026-W49" and availability["partial_observed_calendar_week"],
            "Expected authenticated partial W49")
    nodes = p6.fullfit.validate_nodes(pd.read_parquet(p6.instances.source_path(fit, "nodes")))
    masks = original.spatial_masks(nodes, np.zeros((2, len(nodes), 6)), classified)
    base = pd.read_parquet(verified(inventory["restricted/H0-W46.parquet"], PRIOR, "H0 reference"))
    original.check_baseline(base, validation["p4_thresholds"], read(original.RUN / "shadow_manifest.json"))
    legacy = original.legacy_replay()
    support = p6.validate_support(fit)
    ranges = pd.read_parquet(support["ranges.parquet"])
    eligible = classified[classified.revised_domain_membership & classified.model_node_id.notna()
                          & classified.iso_week.le("2026-W46")]
    occupied = nodes.model_node_id.isin(eligible.model_node_id).to_numpy()
    distance = np.expm1(base[ORDER[HISTORY_COLS[0]]].to_numpy()[:len(nodes)])
    masks["frontier"] = (~occupied) & (distance < 100)
    masks = {key: value for key, value in masks.items() if "prior distance" not in key}
    out.mkdir(mode=0o750)
    private = out / "restricted"
    private.mkdir(mode=0o700)
    observations = pd.read_csv(verified(inventory["focal-observed-context.csv"], PRIOR, "W50 historical counts"))
    observations.to_csv(out / "historical-focal-reference.csv", index=False)
    result, contrasts, support_rows, overlaps = [], [], [], []
    reports = {"forecast_horizons_available": [1, 2], "issue_week": "2026-W50", "target_weeks": targets}
    for cutoff in original.CUTOFFS:
        label = cutoff[-3:]
        pair = {}
        for name in ("H0", "H1"):
            key = f"restricted/{name}-{label}.parquet"
            frame = pd.read_parquet(verified(inventory[key], PRIOR, f"{name} {cutoff} checkpoint"))
            require(len(frame) == len(base) and frame[KEYS].equals(base[KEYS])
                    and frame.history_cutoff.eq(cutoff).all() and frame.model_sha256.eq(active["model_sha256"]).all(),
                    "Reused W50 checkpoint no longer represents registered keys and model")
            pair[name] = frame
        h0, h1 = pair["H0"], pair["H1"]
        invariant = [ORDER[i] for i in original.KEEP_COLS]
        require(h0[invariant].equals(h1[invariant]) and h0[invariant].equals(base[invariant]), "Non-history fields differ")
        ages = state_age(cutoff, targets)
        h2_raw = h1[ORDER].to_numpy().reshape(2, len(nodes), len(ORDER)).copy()
        h2_raw[:, :, HISTORY_COLS] = hybrid(h2_raw[:, :, HISTORY_COLS], ages)
        recency = ORDER[HISTORY_COLS[2]]
        np.testing.assert_allclose(h2_raw.reshape(-1, len(ORDER))[:, HISTORY_COLS[2]], h0[recency], rtol=0, atol=1e-14)
        new, threshold = p6.predict(fit, reports, (h2_raw, nodes, support), proxy_id="E0_DYNAMIC_HISTORY_DIAGNOSTIC")
        require(threshold == validation["p4_thresholds"], "P4 thresholds changed")
        pd.testing.assert_frame_equal(new[KEYS], base[KEYS])
        raw = h2_raw.reshape(-1, len(ORDER))
        new = new.join(original.links(raw, fit, new))
        new[ORDER] = raw
        pair["H2"] = new
        z0, z1 = h0[LINKS].to_numpy(), h1[LINKS].to_numpy()
        for short in SCHEDULES:
            weight = np.repeat(attenuation(ages, short), len(nodes))
            link = attenuate(z0, z1, weight)
            prob, cond, mu = inverse_hurdle(link)
            require(np.all(link >= np.minimum(z0, z1) - 1e-12) and
                    np.all(link <= np.maximum(z0, z1) + 1e-12), "H3 lies outside a fitted link endpoint")
            intervals = p6.p4.hurdle_predictive_distribution(prob, mu)
            pair[short] = h0[KEYS].assign(p_occurrence=prob, conditional_count_mean=cond, expected_count=prob*cond,
                support_class=UNQUALIFIED, novelty_knn_distance=np.nan, weight=weight,
                endpoint_h0_support=h0.support_class, endpoint_h1_support=h1.support_class,
                endpoint_h0_novelty=h0.novelty_knn_distance, endpoint_h1_novelty=h1.novelty_knn_distance,
                full_q025=intervals["full_q025"], full_q975=intervals["full_q975"])
            for i, column in enumerate(LINKS):
                pair[short][column] = link[:, i]
                pair[short][column.replace(":total", ":history")] = attenuate(
                    h0[[column.replace(":total", ":history")]].to_numpy(),
                    h1[[column.replace(":total", ":history")]].to_numpy(), weight).ravel()
        for i, target in enumerate(targets):
            target_start = p6.instances.monday(target)
            eligible_weeks = sum(target_start-timedelta(weeks=d) <= p6.instances.monday(cutoff) for d in range(1,5))
            overlaps.append({"history_cutoff": cutoff, "horizon": i+1, "target_week": target,
                "history_age": state_age(cutoff, ["2026-W51"])[0].item(),
                "reference_state_age": ages[i].item(), "h0_eligible_window_weeks": int(eligible_weeks),
                "partial_latest_week": cutoff == "2026-W49"})
        for strategy, frame in pair.items():
            frame = frame.assign(history_strategy=strategy, history_proxy_id=PROXIES[strategy], history_cutoff=cutoff,
                history_input_policy=POLICY if cutoff == availability["latest_observed_week"] else "DECLARED_CUTOFF",
                classification=original.STUDY)
            if strategy not in ("H0", "H1"):
                frame.to_parquet(private / f"{strategy}-{label}.parquet", index=False)
            if strategy in ("H0", "H1", "H2"):
                violations = (frame[ORDER].to_numpy() < ranges.training_min.to_numpy()) | (
                    frame[ORDER].to_numpy() > ranges.training_max.to_numpy())
            for i, target in enumerate(targets):
                sections = np.arange(i*len(nodes), (i+1)*len(nodes))
                for region, mask in masks.items():
                    if not np.any(mask):
                        continue
                    indices = sections[mask]
                    a, b0, b1 = [data.iloc[indices] for data in (frame, h0, h1)]
                    d = {"strategy": strategy, "cutoff": cutoff, "horizon": i+1, "target_week": target,
                         "region": region, "cells": len(a)}
                    summary = {**d}
                    for feature in METRICS:
                        summary.update({f"{feature}_q{q}": a[feature].quantile(q/100) for q in (5,50,95,99)})
                        summary[f"{feature}_sum"] = a[feature].sum()
                        summary[f"{feature}_delta_h0"] = a[feature].sum() - b0[feature].sum()
                        summary[f"{feature}_delta_h1"] = a[feature].sum() - b1[feature].sum()
                        summary[f"{feature}_rank_h0"] = a[feature].corr(b0[feature], method="spearman")
                    for name in LINKS + ["occurrence:history", "count:history"]:
                        summary[f"mean_{name}"] = a[name].mean()
                    summary["extrapolative_share"] = np.nan if strategy in SCHEDULES else a.support_class.eq("EXTRAPOLATIVE").mean()
                    for cls in ("SUPPORTED","CAUTION","EXTRAPOLATIVE"):
                        summary[f"p4_{cls.lower()}_share"] = np.nan if strategy in SCHEDULES else a.support_class.eq(cls).mean()
                    summary["novelty_median"] = np.nan if strategy in SCHEDULES else a.novelty_knn_distance.median()
                    if strategy in SCHEDULES:
                        summary["weight"] = a.weight.iloc[0]
                        summary["expected_outside_endpoint_share"] = (
                            (a.expected_count < np.minimum(b0.expected_count,b1.expected_count)-1e-12) |
                            (a.expected_count > np.maximum(b0.expected_count,b1.expected_count)+1e-12)).mean()
                        for (left, right), group in a.groupby(["endpoint_h0_support","endpoint_h1_support"]):
                            contrasts.append({**d, "h0_support":left,"h1_support":right,"stratum_cells":len(group),
                                "mean_expected_count":group.expected_count.mean()})
                    else:
                        support_rows.extend({**d, "feature":ORDER[j], "outside_fitted_range":violations[indices,j].mean()}
                                            for j in HISTORY_COLS)
                        for j in HISTORY_COLS:
                            for component in ("occurrence","count"):
                                column = f"{component}:{ORDER[j]}"
                                summary[f"mean_{column}"] = a[column].mean()
                    result.append(summary)
    for name, records in [("w50-comparison", result), ("w50-h3-endpoint-support", contrasts),
                          ("w50-window-overlap", overlaps), ("w50-range-violations",support_rows)]:
        pd.DataFrame(records).to_csv(out / (name+".csv"), index=False)
    p5a.write_json(out / "stage-a.json", {"classification": original.STUDY, "source_study": record(prior_manifest),
        "availability": availability, "model": active, "registered_rows_verified": len(base),
        "legacy_replay": legacy, "generation_information_cutoff_utc": validation["registered_information_cutoff_utc"],
        "nominal_issue": "2026-W50", "environment_reference": validation["environment_reference"], "targets": targets,
        "protected": protected, "protected_after": original.frozen_identities(), "restricted_predictions": True,
        "interventions": {"latest_history_H0": "DIAGNOSTIC_HISTORY_WINDOW_RECOVERED", "H2":"DIAGNOSTIC_SEMANTICS_VERIFIED",
                          **dict.fromkeys(SCHEDULES,"DIAGNOSTIC_LINK_SEMANTICS_VERIFIED_RESEARCH_ONLY")},
        "products": [record(path) for path in sorted(out.rglob("*")) if path.is_file()],
        "w51_w52_outcomes_accessed": False})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    exact_archive(cli.parse_args().output)
