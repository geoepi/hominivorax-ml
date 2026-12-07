"""Score frozen archived fits under simulated observation-history latency."""

import argparse
from datetime import timedelta
import os
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "analysis/structured_a3_environmental_latency"))
from evaluate import (N, ORIGINS, P2, P7I, SHARED, ParquetSink, cKDTree,
                      hurdle_predictive_distribution, p5a, p7i, read, record, require,
                      spatial_moran, support_class_from_inputs, training_reference,
                      verified as verify_archive_hash, ztnb_loglikelihood)
from stage_a import p6, contract

LABEL = "SIMULATED_OBSERVATION_HISTORY_LATENCY"
ARCHIVE = SHARED / "environmental_latency_20261205_v1"
NUMERIC = ("weeks", "nodes", "dynamic_features", "targets_count")
FEATURES = p6.fullfit.FEATURE_ORDER
DIMS = p7i.HISTORY_START, p7i.HISTORY_END
HISTORY_NAMES = p6.fullfit.HISTORY_FEATURES


def verified(path, expected):
    return verify_archive_hash(Path(path), expected)


def prepare(out, decision):
    choice = read(decision)
    require(choice["stage_a_disposition"] == "H1_DIAGNOSTIC_MECHANISM_SUPPORTED",
            "Archived scoring is ineligible without the Stage A decision")
    gate = choice["stage_a_artifact_manifest"]
    mechanism = read(verified(gate["path"], gate["sha256"]))
    require(mechanism["nominal_issue"] == "2026-W50"
            and [item["horizon"] for item in mechanism["mechanism"]] == [1, 2]
            and all(item["numerical_gate_pass"] for item in mechanism["mechanism"]),
            "Stage A artifact manifest does not support both registered horizons")
    validation = choice["stage_a_validation"]
    stage_a = read(verified(validation["path"], validation["sha256"]))
    require(stage_a["legacy_replay"]["exact_prediction_parity"]
            and stage_a["predictive_rows_per_scenario"] == 20074 and len(stage_a["scenarios"]) == 8,
            "Stage A validation or legacy replay parity is incomplete")
    prior = read(ARCHIVE / "evaluation_inputs.json")
    require(prior["origins"] == ORIGINS, "Archived origin roster differs")
    numeric = {name: prior["numeric_inputs"][name] for name in NUMERIC}
    for item in (prior["features"], *numeric.values()):
        verified(item["path"], item["sha256"])
    roster = {}
    for origin in ORIGINS:
        manifest = P2 / "manifests" / f"origin_{origin}.json"
        status = read(manifest)
        fit_path = verified(P2 / "fits" / f"origin_{origin}.json", status["fit_artifact_sha256"])
        past_path = P7I / "origins" / f"origin_{origin}.parquet"
        p7i_status = read(past_path.with_suffix(".json"))
        target_clock = p6.IssueTime(p6.week(p6.instances.monday(origin) + timedelta(weeks=1)))
        require(target_clock.timestamp == contract.utc(p7i_status["issue_timestamp"])
                and status["target_weeks"][1:] == p7i_status["target_weeks"][1:]
                and p7i_status["fit_artifact_sha256"] == status["fit_artifact_sha256"],
                f"P7I and P6 clock or fit differ for {origin}")
        roster[origin] = {"fit": record(fit_path), "issue_week": target_clock.label,
                          "issue_at": p7i_status["issue_timestamp"], "training_cutoff": origin,
                          "targets": status["target_weeks"][1:], "p2_manifest": record(manifest),
                          "p7i_manifest": record(past_path.with_suffix(".json")),
                          "p7i_archive": {"path": str(past_path), "sha256": p7i_status["prediction_sha256"]}}
    edge_path = Path(numeric["nodes"]["path"]).with_name("edges_queen.parquet")
    expected = N * len(ORIGINS) * 2 * 2 * 5 * 2
    out.mkdir(mode=0o750, parents=False)
    p5a.write_json(out / "inputs.json", {"classification": LABEL, "decision": record(decision),
        "specification": record(Path(__file__).with_name("prespecification.md")), "origin_roster": roster,
        "numeric": numeric, "edges": record(edge_path), "features": prior["features"],
        "provenance_source": record(ARCHIVE / "evaluation_inputs.json"), "expected_rows": expected,
        "historical_receipt_authentication": False, "reporting_maturity_verified": False,
        "fit_exposure_to_observations_after_imposed_cutoff": "ages 2–5",
        "job_shape": "21 origins x 90 minutes maximum, 8 CPU, 16 GiB; concurrency 4",
        "storage_budget_gib": 6,
    })


def archive_history(nodes, labels, counts, cutoff, targets, placeholders, proxy):
    positive_sets = [np.flatnonzero(counts[index]) if index <= cutoff else np.empty(0, dtype=int)
                     for index in range(targets[-1] + 1)]
    state = p6.causal_front_descriptors(positive_sets, nodes[["x", "y"]].to_numpy(float),
                                       nodes.lat.to_numpy(float), labels[:targets[-1] + 1])
    weeks = [labels[i] for i in targets] if proxy == p6.H0_TARGET_RELATIVE else [labels[cutoff + 1]]
    selected = state[state.week.isin(weeks)].sort_values(["week", "node_id"])
    require(np.array_equal(selected.node_id, np.tile(np.arange(N), len(weeks))), "Archived node order differs")
    raw = selected[list(p6.DISTANCES)].to_numpy(float)
    present = np.isfinite(raw)
    filled = np.where(present, raw, placeholders)
    values = np.column_stack([np.log1p(filled), present]).reshape(len(weeks), N, len(HISTORY_NAMES))
    return np.broadcast_to(values, (2, N, len(HISTORY_NAMES)))


def run_origin(out, origin, workers):
    started = time.monotonic()
    declared = read(out / "inputs.json")
    row = declared["origin_roster"][origin]
    fit = p5a.load_fit(verified(row["fit"]["path"], row["fit"]["sha256"]))
    archive = verified(row["p7i_archive"]["path"], row["p7i_archive"]["sha256"])
    meta = read(verified(row["p7i_manifest"]["path"], row["p7i_manifest"]["sha256"]))
    require(fit["training_cutoff"] == origin and fit["theta_fixed"] is True
            and fit["objective"] == "exact_joint_hurdle_nll", "Archived fitted instance is ineligible")
    predicted = out / f"origin-{origin}"
    predicted.mkdir(mode=0o700, exist_ok=True)
    complete = predicted / "complete.json"
    if complete.exists():
        inputs = read(complete)
        require(inputs["inputs_identity"] == record(out / "inputs.json"), "Checkpoint input changed")
        require(inputs["worker"] == record(Path(__file__)), "Checkpoint implementation changed")
        for item in inputs["products"]:
            verified(item["path"], item["sha256"])
        return
    source = {name: verified(entry["path"], entry["sha256"]) for name, entry in declared["numeric"].items()}
    features = np.load(verified(declared["features"]["path"], declared["features"]["sha256"]),
                       mmap_mode="r", allow_pickle=False)
    environment = np.load(source["dynamic_features"], mmap_mode="r", allow_pickle=False)
    counts = np.load(source["targets_count"], mmap_mode="r", allow_pickle=False)
    labels = pd.read_parquet(source["weeks"], columns=["iso_week"]).iso_week.tolist()
    nodes = p6.fullfit.validate_nodes(pd.read_parquet(source["nodes"]))
    idx = labels.index(origin)
    targets = [idx + 2, idx + 3]
    require([labels[i] for i in targets] == row["targets"] and fit["training_week_count"] == idx + 1
            and np.array_equal(environment, features[:, :, :12]), "Archived target keys or environments differ")
    reference = pd.read_parquet(archive, filters=[("variant", "=", "V4_ISSUE_TIME_CAUSAL"),
                                                  ("horizon", "in", [2, 3])]).sort_values(["horizon", "model_node_id"])
    require(np.array_equal(reference.target_week, np.repeat(row["targets"], N))
            and np.array_equal(reference.model_node_id, np.tile(np.arange(N), 2))
            and np.array_equal(reference.observed_count, counts[targets].ravel()), "Archived validation keys differ")
    target_counts = counts[targets].ravel()
    positive = target_counts > 0
    _, standardized, scaling, ranges = training_reference(features, idx+1, f"{labels[0]}:{origin}")
    mean, sd = np.asarray(scaling["training_mean"]), np.asarray(scaling["training_sd"])
    require(np.array_equal(mean, fit["preprocessing"]["training_mean"])
            and np.array_equal(sd, fit["preprocessing"]["training_sd"]), "Archived support and scaling differ")
    tree = cKDTree(standardized, leafsize=40, compact_nodes=True, balanced_tree=True)
    loo = tree.query(standardized, k=2, workers=workers)[0][:, 1]
    edges = pd.read_parquet(verified(declared["edges"]["path"], declared["edges"]["sha256"]))
    source_ids, destination_ids = edges.source_node.to_numpy(int), edges.target_node.to_numpy(int)
    past = meta["history"]
    placeholders = [past["distance_placeholder_km"]] * 2 + [past["recency_placeholder_weeks"]]
    focal = nodes.lon.between(-107.5, -96) & nodes.lat.between(24, 33)
    require(focal.sum() == 1689, "Border mask differs from Stage A")
    texas_path = verified(out / "texas.csv", (out / "texas.csv.sha256").read_text().split()[0])
    texas_ids = pd.read_csv(texas_path).model_node_id
    texas = nodes.model_node_id.isin(texas_ids)
    require(texas.any() and nodes.loc[texas, "country_or_domain_region"].eq("U.S.-to-40N").all(),
            "Texas state assignment differs from canonical U.S. support")
    geographies = ["all", "Mexico", "U.S.-to-40N", "Texas", "border corridor"]
    spatial = []
    ranges_rows = []
    tmp = predicted / "predictions.parquet.part"
    with ParquetSink(tmp) as sink:
        for age in range(1, 6):
            cutoff = idx + 1 - age
            occupied = np.tile((counts[:cutoff + 1] > 0).any(axis=0), 2)
            for proxy in (p6.H0_TARGET_RELATIVE, p6.H1_LAST_AVAILABLE):
                history = archive_history(nodes, labels, counts, cutoff, targets, placeholders, proxy)
                if proxy == p6.H0_TARGET_RELATIVE:
                    prior = np.where(history[:, :, 3].ravel() > 0, np.expm1(history[:, :, 0].ravel()), np.inf)
                    bands = np.asarray(pd.cut(prior, [0, 25, 50, 100, 250, 500, np.inf], right=False).astype(str))
                    frontier = (~occupied) & (prior < 100)
                for env_age in (2, 3):
                    matrix = np.array(features[targets], dtype=float)
                    matrix[:, :, DIMS[0]:DIMS[1]] = history
                    matrix[:, :, :12] = environment[idx + 1 - env_age]
                    raw = matrix.reshape(-1, len(FEATURES))
                    prob, cond, mu = p5a.predict_from_fit(fit, raw)
                    expected = prob * cond
                    if age == 1 and env_age == 2 and proxy == p6.H0_TARGET_RELATIVE:
                        for now, then in [(prob, reference.p_occurrence), (expected, reference.expected_count)]:
                            np.testing.assert_allclose(now, then, atol=1e-10, rtol=0)
                    z = (raw - mean) / sd
                    novelty = tree.query(z, k=1, workers=workers)[0]
                    support, _ = support_class_from_inputs(raw, z, novelty, ranges, loo)
                    dist = hurdle_predictive_distribution(prob, mu)
                    clipped = np.clip(prob, 1e-12, 1 - 1e-12)
                    occ_loss = -np.where(positive, np.log(clipped), np.log1p(-clipped))
                    count_loss = np.full(len(prob), np.nan)
                    count_loss[positive] = -ztnb_loglikelihood(target_counts[positive], mu[positive], p5a.FIXED_THETA)
                    joint = occ_loss + np.nan_to_num(count_loss, nan=0.)
                    require(np.isfinite(joint).all() and np.isfinite(expected).all(), "Invalid archived losses")
                    sink.write(pd.DataFrame({"origin": origin, "classification": LABEL, "issue_week": row["issue_week"],
                        "target_week": np.repeat(row["targets"], N), "model_node_id": np.tile(nodes.model_node_id, 2),
                        "horizon": np.repeat([1, 2], N), "archive_horizon": np.repeat([2, 3], N), "history_age": age,
                        "env_age": env_age, "proxy": proxy, "history_cutoff": labels[cutoff],
                        "history_reference": labels[cutoff+1] if proxy == p6.H1_LAST_AVAILABLE else "TARGET_RELATIVE",
                        "environment_reference": labels[idx+1-env_age], "fit_has_post_cutoff_training": age > 1,
                        "environment_extrapolation": env_age + np.repeat([1, 2], N), "observed_count": target_counts,
                        "observed_positive": positive, "p_occurrence": prob, "conditional_count_mean": cond,
                        "expected_count": expected, "bernoulli_nll": occ_loss, "conditional_nll": count_loss,
                        "joint_nll": joint, "novelty": novelty, "support_class": support.support_class,
                        "low": dist["full_q025"], "high": dist["full_q975"], "previously_occupied": occupied,
                        "country_or_domain_region": np.tile(nodes.country_or_domain_region, 2),
                        "distance_band": bands, "frontier": frontier, "texas": np.tile(texas, 2),
                        "focal": np.tile(focal, 2)}))
                    violations = ((raw < ranges.training_min.to_numpy()) | (raw > ranges.training_max.to_numpy()))
                    for offset in (0, 1):
                        dims = {"origin": origin, "horizon": offset + 1, "history_age": age,
                                "env_age": env_age, "proxy": proxy}
                        sl = slice(offset * N, (offset + 1) * N)
                        spatial.append({**dims, "occurrence_moran_i": spatial_moran(positive[sl]-prob[sl], source_ids, destination_ids),
                            "expected_count_moran_i": spatial_moran(target_counts[sl]-expected[sl], source_ids, destination_ids)})
                        masks = [np.ones(N, bool), nodes.country_or_domain_region.eq("Mexico").to_numpy(),
                                 nodes.country_or_domain_region.eq("U.S.-to-40N").to_numpy(), texas.to_numpy(), focal.to_numpy()]
                        for geo, mask in zip(geographies, masks):
                            rates = violations[sl][mask].mean(axis=0)
                            ranges_rows.extend({**dims, "region": geo, "feature": key, "violation_share": value}
                                               for key, value in zip(FEATURES, rates))
    parquet = predicted / "predictions.parquet"
    os.replace(tmp, parquet)
    pd.DataFrame(spatial).to_csv(predicted / "spatial.csv", index=False)
    pd.DataFrame(ranges_rows).to_csv(predicted / "range-violations.csv", index=False)
    p5a.write_json(complete, {"classification": LABEL, "origin": origin, "rows": 40*N,
                             "inputs_identity": record(out / "inputs.json"), "worker": record(Path(__file__)),
                             "fit_sha256": row["fit"]["sha256"], "texas_assignment": record(texas_path), "runtime_seconds": time.monotonic() - started,
                             "products": [record(p) for p in [parquet, predicted/"spatial.csv",
                                                              predicted/"range-violations.csv"]]})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    command = cli.add_mutually_exclusive_group(required=True)
    command.add_argument("--prepare", type=Path)
    command.add_argument("--origin-index", type=int, choices=range(len(ORIGINS)))
    args = cli.parse_args()
    if args.prepare:
        prepare(args.output, args.prepare)
    else:
        run_origin(args.output, ORIGINS[args.origin_index], int(os.environ.get("SLURM_CPUS_PER_TASK", "1")))
