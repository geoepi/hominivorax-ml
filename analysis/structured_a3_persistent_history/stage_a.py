"""Run the paired W50 diagnostic from approved frozen inputs on Atlas."""

import argparse
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
import pandas as pd
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/p6_production_hardening/scripts"))
import p6_issue as p6
import p6_shadow as shadow
import p6_shadow_contract as contract
from p6_instances import monday, read, record, require, sha, source_path, verified

ATLAS = Path("/project/disease_ecology/STGNN-output")
SHADOW = shadow.ATLAS_SHADOW
RUN = SHADOW / "runs/prospective/2026-W50/20261206T212527866867Z"
REGISTRATION = SHADOW / "registry/prospective/2026-W50/registered.json"
HISTORY = SHADOW / "receipts/history/2026W50-w46.json"
FULLFIT = ATLAS / "structured_a3_refresh_2026w46_20261203/fullfit_products"
BOUNDARY = ROOT / "analysis/p7c_figure_refinement/results/boundaries/study_states_wgs84.csv"
REGION = ROOT / "analysis/p7a_figure_design/results/mexico_texas_focal_region.json"
STUDY = "W50_DEVELOPMENT_INFORMED_HISTORY_SENSITIVITY"
FROZEN = {
    RUN / "shadow_forecast.parquet": "bc7e30fee5cf6d0ee35cb427ae62d35c7e23dbc5bc138aaf620e78d051e0ffbe",
    RUN / "shadow_manifest.json": "a6062e92f851fab2768368422f182474d7517d5940a46835def97274ad867e1d",
    REGISTRATION: "9801d626de0c926d19d66920f542291bc6feddf883fe02d94a5487056198d588",
    HISTORY: "a47dc280054684a18da67a017db882ccb0b360f10ade922b1be4332a28973b62",
    shadow.ATLAS_SELECTOR: "bcaa0493d446d73ac774970f3545dd177e351b29619412e597f6c66887f20c4d",
    BOUNDARY: "0b790b82fb7373fec51d9dc6a1a41658ff52dc8ed0852e323085120b8f5542f9",
}
ORDER = p6.fullfit.FEATURE_ORDER
HISTORY_COLS = [ORDER.index(name) for name in p6.fullfit.HISTORY_FEATURES]
KEEP_COLS = [i for i in range(len(ORDER)) if i not in HISTORY_COLS]
GROUPS = {"environment": list(range(12)), "static": list(range(12, 22)) + list(range(30, 34)),
          "calendar": [22, 23], "history": HISTORY_COLS}
KEYS = ["horizon", "target_week", "model_node_id", "canonical_node_id"]
METRICS = ["p_occurrence", "conditional_count_mean", "expected_count"]
CLASSES = ["SUPPORTED", "CAUTION", "EXTRAPOLATIVE"]
CUTOFFS = [f"2026-W{week}" for week in range(46, 50)]


def frozen_identities():
    identities = [record(path) for path in FROZEN]
    require(all(entry["sha256"] == digest for entry, digest in zip(identities, FROZEN.values())),
            "A protected W50 or cartography identity differs")
    return identities


def spatial_masks(nodes, initial_history, classified):
    bbox = read(REGION)["bbox"]
    focal = (nodes.lon.between(bbox["lon_min"], bbox["lon_max"])
             & nodes.lat.between(bbox["lat_min"], bbox["lat_max"])).to_numpy()
    require(focal.sum() == 1689, "Border extent differs from the registered W50 figures")
    with TemporaryDirectory() as scratch:
        coordinates = Path(scratch) / "nodes.csv"
        assignment = Path(scratch) / "texas.csv"
        nodes[["model_node_id", "lon", "lat"]].to_csv(coordinates, index=False)
        subprocess.run(["Rscript", str(Path(__file__).with_name("texas_mask.R")),
                        str(BOUNDARY), str(coordinates), str(assignment)], check=True)
        texas_mask = nodes.model_node_id.isin(pd.read_csv(assignment).model_node_id).to_numpy()
    mexico = nodes.country_or_domain_region.eq("Mexico").to_numpy()
    usa = nodes.country_or_domain_region.eq("U.S.-to-40N").to_numpy()
    require(usa.any() and mexico.any() and texas_mask.any() and not (texas_mask & ~usa).any(),
            "Canonical geography or Texas assignment differs")
    known = classified.loc[classified.iso_week.le(CUTOFFS[0])
                           & classified.revised_domain_membership & classified.model_node_id.notna()]
    occupied = nodes.model_node_id.isin(known.model_node_id).to_numpy()
    prior_km = np.expm1(initial_history[0, :, 0])
    prior_km = np.where(initial_history[0, :, 3].astype(bool), prior_km, np.inf)
    masks = {"domain": np.ones(len(nodes), dtype=bool), "Mexico": mexico, "United States": usa,
             "Texas": texas_mask, "border corridor": focal, "previously occupied": occupied,
             "previously unoccupied": ~occupied}
    for low, high in zip([0, 25, 50, 100, 250, 500], [25, 50, 100, 250, 500, np.inf]):
        masks[f"prior distance [{low},{high}) km"] = (prior_km >= low) & (prior_km < high)
    masks["no prior distance"] = ~np.isfinite(prior_km)
    return masks


def check_baseline(result, thresholds, manifest):
    original = pd.read_parquet(RUN / "shadow_forecast.parquet")
    exact = KEYS + ["support_class", "full_q025", "full_q975", "model_id", "model_sha256",
                    "proxy_id", "warning_flags", "model_uncertainty_status", "p_boot_sd", "expected_boot_sd"]
    pd.testing.assert_frame_equal(result[exact], original[exact], check_exact=True)
    continuous = METRICS + ["novelty_knn_distance"]
    np.testing.assert_allclose(result[continuous], original[continuous], atol=1e-10, rtol=0)
    require(thresholds == manifest["predictions"]["support_thresholds"] and len(original) == 20074,
            "Frozen support thresholds or prediction coverage differs")
    return {column: float((result[column] - original[column]).abs().max()) for column in continuous}


def links(raw, fit, prediction):
    scaling = fit.model["scaling"]
    standardized = (raw - scaling["training_mean"]) / scaling["training_sd"]
    columns = {}
    for component, field, bounds, inverse in [
        ("occurrence", "occurrence_coefficients", (-40, 40), expit),
        ("count", "count_coefficients", (-20, 20), np.exp),
    ]:
        beta = np.asarray(fit.model[field])
        terms = standardized * beta[1:]
        intercept = np.full(len(terms), beta[0])
        link = np.column_stack([np.ones(len(terms)), standardized]) @ beta
        columns[f"{component}:intercept"] = intercept
        columns[f"{component}:total"] = link
        for name, indices in GROUPS.items():
            columns[f"{component}:{name}"] = terms[:, indices].sum(axis=1)
        for index in HISTORY_COLS:
            columns[f"{component}:{ORDER[index]}"] = terms[:, index]
        summed = intercept + sum(columns[f"{component}:{name}"] for name in GROUPS)
        np.testing.assert_allclose(summed, link, atol=1e-10, rtol=0)
        transformed = inverse(np.clip(summed, *bounds))
        if component == "occurrence":
            np.testing.assert_allclose(transformed, prediction.p_occurrence, atol=1e-10, rtol=0)
        else:
            theta = fit.model["theta"]
            positive_mass = -np.expm1(theta * (np.log(theta) - np.log(theta + transformed)))
            np.testing.assert_allclose(transformed / positive_mass, prediction.conditional_count_mean,
                                       atol=1e-10, rtol=0)
    return pd.DataFrame(columns)


def summarize(frame, baseline, contributions, reference, masks, ranges, thresholds):
    summary, effects, violation_rows, transitions = [], [], [], []
    flagged = ((frame[ORDER].to_numpy() < ranges.training_min.to_numpy())
               | (frame[ORDER].to_numpy() > ranges.training_max.to_numpy()))
    frame["history_violations"] = flagged[:, HISTORY_COLS].sum(axis=1)
    frame["novelty_above_q99"] = frame.novelty_knn_distance > thresholds["training_loo_knn_q99"]
    for horizon, target in frame[["horizon", "target_week"]].drop_duplicates().itertuples(index=False, name=None):
        for region, mask in masks.items():
            idx = (frame.horizon == horizon).to_numpy() & np.tile(mask, 2)
            if not idx.any():
                continue
            group = {"scenario": frame.scenario.iloc[0], "horizon": int(horizon), "target": target,
                     "region": region, "cells": int(idx.sum())}
            current = frame.loc[idx]
            old = baseline.loc[idx]
            row = {**group}
            for name in METRICS:
                values = current[name]
                row.update({f"{name}_mean": values.mean(), f"{name}_max": values.max(),
                            f"{name}_min": values.min(),
                            f"{name}_mae_vs_registered": (values - old[name]).abs().mean()})
                row.update({f"{name}_{q:g}": values.quantile(q) for q in (0.05, 0.25, 0.5, 0.75, 0.95, 0.99)})
                if name != "conditional_count_mean":
                    row[f"{name}_sum"] = values.sum()
                    row[f"{name}_sum_delta"] = values.sum() - old[name].sum()
            for minimum in (0.01, 0.025, 0.05, 0.10):
                row[f"p_above_{minimum:g}"] = (current.p_occurrence > minimum).sum()
            for support_class in CLASSES:
                row[f"{support_class.lower()}_share"] = current.support_class.eq(support_class).mean()
                for destination in CLASSES:
                    transitions.append({**group, "registered_support": support_class, "support": destination,
                                        "cells_transition": (old.support_class.eq(support_class)
                                                             & current.support_class.eq(destination)).sum()})
            row.update({"novelty_q50": current.novelty_knn_distance.median(),
                        "novelty_q95": current.novelty_knn_distance.quantile(.95),
                        "novelty_above_q99_share": current.novelty_above_q99.mean()})
            row.update({f"{name}_violation_share": flagged[idx][:, indices].any(axis=1).mean()
                        for name, indices in GROUPS.items()})
            summary.append(row)
            for name in contributions:
                effect = contributions.loc[idx, name]
                effects.append({**group, "term": name, "mean": effect.mean(),
                                "q05": effect.quantile(.05), "q50": effect.median(),
                                "q95": effect.quantile(.95), "mean_delta": (effect - reference.loc[idx, name]).mean()})
            for feature, outside in zip(ORDER, flagged[idx].mean(axis=0)):
                violation_rows.append({**group, "feature": feature, "range_violation_share": outside})
    return summary, effects, violation_rows, transitions


def historical_context(out, classified, fit, nodes, mask):
    historical = FULLFIT / "predictions/weekly_predictions.parquet"
    require(sha(FULLFIT / "model/fullfit_a3_model.json") == fit.data["model"]["sha256"],
            "Fitted-period comparison belongs to a different model")
    expected = pd.read_parquet(historical, filters=[("week", "==", "2026-W46")],
                               columns=["model_node_id", "week", *METRICS]).sort_values("model_node_id")
    require(np.array_equal(expected.model_node_id, nodes.model_node_id), "Fitted W46 node coverage differs")
    in_region = classified.revised_domain_membership & classified.model_node_id.isin(nodes.model_node_id[mask])
    observed = (classified.loc[in_region & classified.iso_week.between("2026-W43", "2026-W49")]
                .groupby("iso_week", observed=True).agg(records=("model_node_id", "size"),
                                                       positive_cells=("model_node_id", "nunique")))
    labels = [f"2026-W{i}" for i in range(43, 50)]
    table = observed.reindex(labels, fill_value=0).rename_axis("week")
    table["source"] = "Corrected December 3 vintage"
    table["referenced_partial_week"] = table.index == "2026-W49"
    table.to_csv(out / "focal-observed-context.csv")
    expected.loc[mask, ["p_occurrence", "expected_count"]].sum().to_frame().T.assign(
        week="2026-W46", source="Fitted-period estimates").to_csv(out / "focal-fitted-context.csv", index=False)
    return record(historical)


def legacy_replay():
    base = ATLAS / "operational/structured-a3-2026w46"
    config_path = base / "p6-replay.json"
    config, _ = shadow.production.load_config(config_path)
    shadow.production.verify_referenced_hashes(config)
    fit = shadow.production.resolve_fitted(SimpleNamespace(config=config_path), config)
    inputs = config["issue_inputs"]
    readiness, bundle = p6.prepare(fit, "2026-W47", inputs["receipts_root"], inputs["environmental_root"], True)
    require(bundle is not None, f"Legacy regression fixture failed: {readiness['blockers']}")
    new, _ = p6.predict(fit, readiness, bundle)
    old_path = base / "w47-replay/predictions.parquet"
    old = pd.read_parquet(old_path)
    require(len(new) == len(old) == 30111, "Legacy fixture has wrong row count")
    metadata = read(old_path.with_name("run_manifest.json"))
    new = shadow.production.add_metadata(new, metadata["run_id"], metadata["warning_codes"], "replay")
    shadow.production.validate_output(new, "2026-W47", metadata["run_id"])
    pd.testing.assert_frame_equal(new, old, check_exact=True)
    return {"classification": "HISTORICAL_REPLAY_COMPATIBILITY", "rows": len(new),
            "exact_prediction_parity": True, "reference": record(old_path)}

def execute(out, *, resume=False):
    before = frozen_identities()
    manifest = read(RUN / "shadow_manifest.json")
    cutoff_time = contract.utc(manifest["input_information_cutoff_utc"])
    timing = p6.IssueTime("2026-W50")
    args = SimpleNamespace(root=SHADOW, atlas_config=shadow.ATLAS_SELECTOR, history=HISTORY)
    report, fit, bundle, _ = shadow.assess(args, timing, False, as_of=cutoff_time)
    require(bundle is not None, f"W50 input validation failed: {report['blockers']}")
    require(report["predictor_sha256"] == manifest["predictor_sha256"] and all(report["model"][key] == value for key, value in manifest["model"].items() if key != "code_git_sha")
            and all(report[key] == manifest[key] for key in ("environment_receipt", "history_receipt",
                                                           "environment_reference_week", "observation_cutoff")),
            "Registered predictor or fitted-instance provenance differs")
    verified(manifest["input_commitment"], REGISTRATION.parent, "W50 input commitment")
    hist_receipt = read(HISTORY)
    classified_path = verified(hist_receipt["classification"], HISTORY.parent, "W50 canonical history")
    classified = pd.read_parquet(classified_path,
                                  columns=["iso_week", "model_node_id", "revised_domain_membership"])
    issue = report["shadow_readiness"]
    features, nodes, support = bundle
    targets = issue["target_weeks"]
    ranges = pd.read_parquet(support["ranges.parquet"])
    masks = spatial_masks(nodes, features[:, :, HISTORY_COLS], classified)
    out.mkdir(parents=False, exist_ok=resume)
    restricted = out / "restricted"
    restricted.mkdir(mode=0o700, exist_ok=resume)
    nodes.loc[masks["border corridor"], ["model_node_id", "row", "column", "lon", "lat"]].to_csv(
        restricted / "focal-nodes.csv", index=False)
    historical = historical_context(out, classified, fit, nodes, masks["border corridor"])
    results = [[], [], [], []]
    scenarios = []
    for cutoff in CUTOFFS:
        state_week = p6.week(monday(cutoff) + timedelta(weeks=1))
        for short, history_proxy in [("H0", p6.H0_TARGET_RELATIVE), ("H1", p6.H1_LAST_AVAILABLE)]:
            scenario = f"{short}-{cutoff[-3:]}"
            final = features.copy()
            state = p6.future_history(fit, nodes, classified, cutoff, targets, proxy=history_proxy)
            final[:, :, HISTORY_COLS] = state
            require(np.array_equal(final[:, :, KEEP_COLS], features[:, :, KEEP_COLS]),
                    "A non-history predictor changed")
            if short == "H1":
                target_at_reference = [state_week, *targets]
                witness = p6.future_history(fit, nodes, classified, cutoff, target_at_reference)
                require(np.array_equal(state, np.broadcast_to(witness[0], state.shape)),
                        "Persistent history differs from H0 at the reference week")
            checkpoint_path = restricted / f"{scenario}.parquet"
            if resume and checkpoint_path.exists():
                saved = pd.read_parquet(checkpoint_path)
                require(saved.scenario.eq(scenario).all() and saved.classification.eq(STUDY).all()
                        and saved.history_proxy_id.eq(history_proxy).all() and saved.history_cutoff.eq(cutoff).all()
                        and np.array_equal(saved[ORDER].to_numpy(), final.reshape(-1, len(ORDER))),
                        "Saved scenario changed provenance or predictor values")
                names = ["scenario", "classification", "history_proxy_id", "history_cutoff", "history_reference_week"]
                values = saved.drop(columns=[*names, *ORDER, "history_violations",
                                             "novelty_above_q99", *[c for c in saved if ":" in c]])
                bounds = manifest["predictions"]["support_thresholds"]
            else:
                values, bounds = p6.predict(fit, issue, (final, nodes, support), proxy_id=shadow.PROXY)
            require(len(values) == 20074 and not values.duplicated(KEYS).any()
                    and np.isfinite(values[METRICS]).all().all()
                    and np.array_equal(values.expected_count, values.p_occurrence * values.conditional_count_mean)
                    and values.full_q025.le(values.full_q975).all()
                    and values[["p_boot_sd", "expected_boot_sd"]].isna().all().all(),
                    "Stage A prediction contract differs")
            if scenario == "H0-W46":
                require(np.array_equal(final, features), "H0 experimental entry differs from registered features")
                errors = check_baseline(values, bounds, manifest)
                baseline = values.copy()
            raw = final.reshape(-1, len(ORDER))
            require(HISTORY_COLS == list(range(24, 30)), "Frozen history predictor order differs")
            contributions = links(raw, fit, values)
            if scenario == "H0-W46":
                reference_contributions = contributions.copy()
            values[ORDER] = raw
            values.insert(0, "scenario", scenario)
            values.insert(1, "classification", STUDY)
            values.insert(2, "history_proxy_id", history_proxy)
            values.insert(3, "history_cutoff", cutoff)
            values.insert(4, "history_reference_week", state_week if short == "H1" else values.target_week)
            for output, data in zip(results, summarize(values, baseline, contributions, reference_contributions,
                                                       masks, ranges, bounds)):
                output.extend(data)
            focal = values.loc[np.tile(masks["border corridor"], 2),
                               ["scenario", "target_week", "horizon", "model_node_id", *METRICS,
                                "support_class", "novelty_knn_distance", "history_violations"]]
            focal.to_csv(restricted / f"{scenario}-maps.csv", index=False)
            if not checkpoint_path.exists():
                partial = checkpoint_path.with_suffix(".parquet.part")
                values.join(contributions).to_parquet(partial, index=False)
                partial.rename(checkpoint_path)
            scenarios.append({"scenario": scenario, "classification": STUDY, "history_proxy": history_proxy,
                              "cutoff": cutoff, "cutoff_partial_source_week": cutoff == "2026-W49",
                              "history_age": timing.age(cutoff),
                              "history_reference": state_week if short == "H1" else "TARGET_RELATIVE",
                              "history_reference_age_at_target": ([timing.age(cutoff) + h - 1 for h in [1, 2]]
                                                                  if short == "H1" else [0, 0]),
                              "sha256": hashlib.sha256(final.tobytes()).hexdigest()})
            print(f"Finished {scenario}", flush=True)
    names = ["magnitudes", "link-contributions", "predictor-ranges", "support-transitions"]
    for name, data in zip(names, results):
        pd.DataFrame(data).to_csv(out / f"{name}.csv", index=False)
    source_avail = contract.utc(manifest["observation_source_available_at_utc"])
    reg_time = contract.utc(read(REGISTRATION)["registered_at_utc"])
    hours = lambda when, target: (p6.IssueTime(target).timestamp - when).total_seconds() / 3600
    result = {
        "classification": STUDY, "protected_identities": before, "protected_identities_after": frozen_identities(),
        "model": manifest["model"], "diagnostic_code_git_sha": report["model"]["code_git_sha"],
        "environment_reference": manifest["environment_reference_week"],
        "environment_age": manifest["environment_age"], "environment_extrapolation": manifest["environment_extrapolation"],
        "history_source": hist_receipt["source"], "history_classification": hist_receipt["classification"],
        "history_source_available_at_utc": manifest["observation_source_available_at_utc"],
        "history_classification_validated_at_utc": manifest["observation_available_at_utc"],
        "registered_information_cutoff_utc": manifest["input_information_cutoff_utc"],
        "elapsed_history_source_lead_hours": {target: hours(source_avail, target) for target in targets},
        "elapsed_registration_lead_hours": {target: hours(reg_time, target) for target in targets},
        "exact_registered_predictor_sha256": report["predictor_sha256"],
        "registered_forecast_max_absolute_errors": errors, "predictive_rows_per_scenario": len(baseline),
        "legacy_replay": legacy_replay(), "historical_fitted_identity": historical, "focal_contract": record(REGION), "p4_thresholds": bounds,
        "targets": targets, "scenarios": scenarios,
    }
    (out / "stage-a.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    execute(args.output, resume=args.resume)
