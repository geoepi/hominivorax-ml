"""Run paired archive comparisons with frozen fits and validated H0/H1 checkpoints."""

import argparse
import os
from pathlib import Path
import time

import numpy as np
import pandas as pd

import stage_b as prior
from stage_a import p6, require, record, read
from strategies import (H0, H1, H2, SCHEDULES, THETA, UNQUALIFIED, attenuation, attenuate,
                        beta, hybrid, inverse_hurdle, linear_predictors)

N = prior.N
ROSTER = prior.ORIGINS
BASE = prior.SHARED / "structured_a3_persistent_history/archive-stage-b-v1"
BASE_SHA = "62a4b61eddc1fab0cee61206b0c6722fa0a714c5b038a1f751e56cdd965a63f5"
COHORTS = {"development": ROSTER[:10], "assessment": ROSTER[12:]}
CANDIDATES = ["H0", "H1", "H2", *SCHEDULES]
P4_NAMES = ["SUPPORTED", "CAUTION", "EXTRAPOLATIVE"]


def checked(entries):
    return {name: prior.verified(value["path"], value["sha256"]) for name, value in entries.items()}


def initialize(root, diagnostic):
    validated = read(diagnostic)
    require(validated["registered_rows_verified"] == 20074 and not validated["w51_w52_outcomes_accessed"]
            and validated["legacy_replay"]["exact_prediction_parity"]
            and all(validated["interventions"][name].startswith("DIAGNOSTIC_")
                    for name in ["latest_history_H0", "H2", *SCHEDULES]),
            "Stage A gate and archived endpoint parity are required")
    cfg = read(prior.verified(BASE / "inputs.json", BASE_SHA))
    require(list(cfg["origin_roster"]) == ROSTER and cfg["expected_rows"] == 840 * N,
            "Historical H0/H1 archive design differs")
    for item in (cfg["features"], cfg["edges"], *cfg["numeric"].values()):
        prior.verified(item["path"], item["sha256"])
    archive = {}
    for origin in ROSTER:
        path = BASE / f"origin-{origin}/complete.json"
        endpoint = read(path)
        require(endpoint["rows"] == 40*N and endpoint["inputs_identity"]["sha256"] == BASE_SHA
                and endpoint["fit_sha256"] == cfg["origin_roster"][origin]["fit"]["sha256"],
                f"{origin} endpoint checkpoint differs from original design")
        archive[origin] = {"checkpoint": record(path), "predictions": endpoint["products"][0]}
    labels = pd.read_parquet(cfg["numeric"]["weeks"]["path"], columns=["iso_week"]).iso_week.tolist()
    earlier = {origin: labels[labels.index(origin)-3] for origin in COHORTS["assessment"]}
    require(all(item in cfg["origin_roster"] for item in earlier.values()), "Earlier exact-cutoff fits are incomplete")
    root.mkdir(mode=0o750)
    prior.p5a.write_json(root / "inputs.json", {"endpoint_archive": archive, "historical_inputs": cfg,
        "historical_commitment": record(BASE/"inputs.json"), "diagnostic_gate": record(diagnostic),
        "prespecification": record(Path(__file__).with_name("prespecification.md")),
        "earlier_fit_cutoffs": earlier, "main_scored_rows": len(ROSTER)*120*N,
        "secondary_scored_rows": len(earlier)*24*N, "historical_receipt_authentication": False,
        "outcome_maturity_verified": False, "classification": "SIMULATED_OBSERVATION_HISTORY_LATENCY",
        "interpretation": "DEVELOPMENT_INFORMED_ARCHIVED_COMPARISON",
        "H3_support": UNQUALIFIED, "schedules_weeks": SCHEDULES})


def fit_context(cfg, features, labels, train_week, workers):
    entry = cfg["origin_roster"][train_week]["fit"]
    fit = prior.p5a.load_fit(prior.verified(entry["path"], entry["sha256"]))
    end = labels.index(train_week) + 1
    require(fit["training_cutoff"] == train_week and fit["training_week_count"] == end
            and fit["feature_order"] == prior.FEATURES and fit["theta_fixed"] is True
            and fit["theta"] == THETA and fit["penalty"] == 0.01
            and fit["objective"] == "exact_joint_hurdle_nll", "Earlier or origin fit contract differs")
    raw, standardized, scaling, ranges = prior.training_reference(features, end, f"{labels[0]}:{train_week}")
    del raw
    mu, sd = np.asarray(scaling["training_mean"]), np.asarray(scaling["training_sd"])
    require(np.array_equal(mu, fit["preprocessing"]["training_mean"])
            and np.array_equal(sd, fit["preprocessing"]["training_sd"]), "Historical support scaling differs")
    tree = prior.cKDTree(standardized, leafsize=40, compact_nodes=True, balanced_tree=True)
    loo = tree.query(standardized, k=2, workers=workers)[0][:, 1]
    return beta(fit), mu, sd, ranges, tree, loo


def archive_states(nodes, labels, counts, cutoff, targets, placeholders):
    positives = [np.flatnonzero(counts[i]) if i <= cutoff else np.empty(0, dtype=int)
                 for i in range(targets[-1] + 1)]
    frame = p6.causal_front_descriptors(positives, nodes[["x", "y"]].to_numpy(float),
                                       nodes.lat.to_numpy(float), labels[:targets[-1]+1])
    indices = [cutoff+1, *targets]
    frame = frame[frame.week.isin({labels[i] for i in indices})].sort_values(["week", "node_id"])
    weeks = sorted(set(indices))
    require(np.array_equal(frame.node_id, np.tile(np.arange(N), len(weeks))), "Canonical history state keys differ")
    raw = frame[list(p6.DISTANCES)].to_numpy(float)
    present = np.isfinite(raw)
    states = np.column_stack([np.log1p(np.where(present, raw, placeholders)), present]).reshape(len(weeks),N,6)
    h0 = states[[weeks.index(i) for i in targets]]
    h1 = np.broadcast_to(states[weeks.index(cutoff+1)], h0.shape)
    ages = np.array(targets) - cutoff - 1
    h2 = hybrid(h1, ages)
    np.testing.assert_allclose(h2[:, :, 2], h0[:, :, 2], atol=1e-14, rtol=0)
    return (h0, h1, h2), ages


def scored(template, link, support, novelty):
    y = template.observed_count.to_numpy()
    positive = y > 0
    prob, cond, mu = inverse_hurdle(link)
    expected = prob * cond
    intervals = prior.hurdle_predictive_distribution(prob, mu)
    q = np.clip(prob, 1e-12, 1-1e-12)
    bernoulli = -np.where(positive, np.log(q), np.log1p(-q))
    conditional = np.full(len(y), np.nan)
    conditional[positive] = -prior.ztnb_loglikelihood(y[positive],mu[positive],THETA)
    joint = bernoulli + np.nan_to_num(conditional,nan=0.)
    require(np.isfinite(joint).all() and np.isfinite(expected).all(), "Invalid hurdle score")
    return template.assign(p_occurrence=prob, conditional_count_mean=cond, expected_count=expected,
        bernoulli_nll=bernoulli, conditional_nll=conditional, joint_nll=joint, novelty=novelty,
        support_class=support, low=intervals["full_q025"], high=intervals["full_q975"])


def run(root, origin, workers):
    start = time.monotonic()
    declared = read(root/"inputs.json")
    cfg = declared["historical_inputs"]
    row = cfg["origin_roster"][origin]
    fit = row["fit"]
    stage = root / f"origin-{origin}"
    stage.mkdir(mode=0o700, exist_ok=True)
    checkpoint = stage / "complete.json"
    if checkpoint.exists():
        old = read(checkpoint)
        require(old["inputs"] == record(root/"inputs.json") and old["worker"] == record(Path(__file__)),
                "Checkpoint worker or input identity differs")
        for product in old["products"]:
            prior.verified(product["path"], product["sha256"])
        return
    data = checked(cfg["numeric"])
    features_path = prior.verified(cfg["features"]["path"], cfg["features"]["sha256"])
    features = np.load(features_path, mmap_mode="r", allow_pickle=False)
    env = np.load(data["dynamic_features"], mmap_mode="r", allow_pickle=False)
    counts = np.load(data["targets_count"], mmap_mode="r", allow_pickle=False)
    labels = pd.read_parquet(data["weeks"], columns=["iso_week"]).iso_week.tolist()
    nodes = p6.fullfit.validate_nodes(pd.read_parquet(data["nodes"]))
    edges = pd.read_parquet(prior.verified(cfg["edges"]["path"], cfg["edges"]["sha256"]))
    edge_i, edge_j = edges.source_node.to_numpy(int), edges.target_node.to_numpy(int)
    ix = labels.index(origin)
    target_ix = [ix+2, ix+3]
    require([labels[i] for i in target_ix] == row["targets"] and np.array_equal(env, features[:,:,:12]),
            "Target or environmental input identity differs")
    meta = read(prior.verified(row["p7i_manifest"]["path"], row["p7i_manifest"]["sha256"]))["history"]
    placeholders = [meta["distance_placeholder_km"]]*2 + [meta["recency_placeholder_weeks"]]
    endpoint = declared["endpoint_archive"][origin]["predictions"]
    endpoints = pd.read_parquet(prior.verified(endpoint["path"], endpoint["sha256"]))
    require(len(endpoints) == 40*N and endpoints.origin.eq(origin).all(), "Archived endpoint row roster differs")
    context = fit_context(cfg,features,labels,origin,workers)
    earlier = declared["earlier_fit_cutoffs"].get(origin)
    earlier_context = fit_context(cfg,features,labels,earlier,workers) if earlier else None
    spatial, violations = [], []
    target = stage/"predictions.parquet"
    temp = target.with_suffix(".parquet.part")
    with prior.ParquetSink(temp) as sink:
        for age in range(1,6):
            cutoff = ix+1-age
            histories, a_h = archive_states(nodes,labels,counts,cutoff,target_ix,placeholders)
            panel = endpoints[endpoints.history_age.eq(age)]
            contexts = [("main",origin,context)]
            if earlier_context is not None and age == 4:
                require(labels[cutoff] == earlier, "Secondary fit does not end at the imposed cutoff")
                contexts.append(("earlier",earlier,earlier_context))
            for estimand, train_week, fit_parts in contexts:
                coefficients, mean, sd, ranges, tree, loo = fit_parts
                for env_age in (2,3):
                    h0 = panel[panel.env_age.eq(env_age) & panel.proxy.eq(H0)].reset_index(drop=True)
                    h1 = panel[panel.env_age.eq(env_age) & panel.proxy.eq(H1)].reset_index(drop=True)
                    keys = ["origin","target_week","horizon","model_node_id","observed_count"]
                    require(len(h0)==2*N and h0[keys].equals(h1[keys]) and h0.history_cutoff.eq(labels[cutoff]).all()
                            and np.array_equal(h0.target_week,np.repeat(row["targets"],N))
                            and np.array_equal(h0.model_node_id,np.tile(nodes.model_node_id,2))
                            and np.array_equal(h0.observed_count,counts[target_ix].ravel())
                            and h0.environment_reference.eq(labels[ix+1-env_age]).all(), "Reused forecast endpoints are unpaired")
                    cols = [*keys,"issue_week","env_age","history_age","observed_positive","texas","focal","frontier",
                            "previously_occupied","country_or_domain_region","distance_band","environment_reference"]
                    template = h0[cols].assign(estimand=estimand, training_cutoff=train_week,
                        fit_sha256=cfg["origin_roster"][train_week]["fit"]["sha256"],
                        history_cutoff=labels[cutoff], history_state_age=np.repeat(a_h,N),
                        environment_extrapolation=env_age+h0.horizon,
                        window_weeks=np.maximum(0,5-age-h0.horizon))
                    base_raw = np.array(features[target_ix], dtype=float)
                    base_raw[:,:,:12] = env[ix+1-env_age]
                    outcome = {}
                    links = {}
                    for strategy,history in zip(("H0","H1","H2"),histories):
                        raw = base_raw.copy()
                        raw[:,:,prior.DIMS[0]:prior.DIMS[1]] = history
                        raw = raw.reshape(-1,len(prior.FEATURES))
                        z = (raw-mean)/sd
                        links[strategy] = linear_predictors(z,coefficients)
                        cached = {"H0":h0,"H1":h1}.get(strategy)
                        if estimand == "main" and cached is not None:
                            pp,cc,_ = inverse_hurdle(links[strategy])
                            np.testing.assert_allclose(pp,cached.p_occurrence,atol=1e-10,rtol=0)
                            np.testing.assert_allclose(cc,cached.conditional_count_mean,atol=1e-10,rtol=0)
                            held = [name for name in ("p_occurrence","conditional_count_mean","expected_count",
                                "bernoulli_nll","conditional_nll","joint_nll","novelty","support_class","low","high")]
                            outcome[strategy] = template.join(cached[held])
                        else:
                            distance = tree.query(z,k=1,workers=workers)[0]
                            support, _ = prior.support_class_from_inputs(raw,z,distance,ranges,loo)
                            outcome[strategy] = scored(template,links[strategy],support.support_class,distance)
                        outside = (raw < ranges.training_min.to_numpy()) | (raw > ranges.training_max.to_numpy())
                        for i in range(2):
                            part = slice(i*N,(i+1)*N)
                            for region, mask in [("domain",np.ones(N,dtype=bool)),
                                ("Mexico",nodes.country_or_domain_region.eq("Mexico").to_numpy()),
                                ("United States",nodes.country_or_domain_region.eq("U.S.-to-40N").to_numpy()),
                                ("Texas",h0.texas.to_numpy()[:N]),("border corridor",h0.focal.to_numpy()[:N])]:
                                violations.extend({"origin":origin,"estimand":estimand,"history_age":age,"env_age":env_age,
                                    "horizon":i+1,"strategy":strategy,"region":region,
                                    "feature":feature,"range_violation_share":value}
                                    for feature,value in zip(prior.FEATURES,outside[part][mask].mean(axis=0)))
                    for strategy in SCHEDULES:
                        weights = np.repeat(attenuation(a_h,strategy),N)
                        outcome[strategy] = scored(template,attenuate(links["H0"],links["H1"],weights),UNQUALIFIED,np.nan)
                        outcome[strategy]["attenuation_weight"] = weights
                    for strategy,frame in outcome.items():
                        if strategy not in SCHEDULES:
                            frame["attenuation_weight"] = np.nan
                        frame["endpoint_h0_support"] = outcome["H0"].support_class
                        frame["endpoint_h1_support"] = outcome["H1"].support_class
                        frame["endpoint_h0_novelty"] = outcome["H0"].novelty
                        frame["endpoint_h1_novelty"] = outcome["H1"].novelty
                        frame["strategy"] = strategy
                        sink.write(frame)
                        for i, sl in enumerate((slice(0,N),slice(N,2*N))):
                            a = frame.iloc[sl]
                            spatial.append({"origin":origin,"horizon":i+1,"estimand":estimand,
                                "history_age":age,"env_age":env_age,"strategy":strategy,
                                "occurrence_moran_i":prior.spatial_moran(a.observed_positive.to_numpy()-a.p_occurrence.to_numpy(),edge_i,edge_j),
                                "expected_count_moran_i":prior.spatial_moran(a.observed_count.to_numpy()-a.expected_count.to_numpy(),edge_i,edge_j)})
    os.replace(temp,target)
    sri, ranges = stage/"spatial.csv", stage/"ranges.csv"
    pd.DataFrame(spatial).to_csv(sri,index=False)
    pd.DataFrame(violations).to_csv(ranges,index=False)
    prior.p5a.write_json(checkpoint,{"origin":origin,"inputs":record(root/"inputs.json"),
        "worker":record(Path(__file__)), "strategy_code":record(Path(__file__).with_name("strategies.py")),
        "products":[record(path) for path in (target,sri,ranges)],
        "main_rows":120*N,"secondary_rows":24*N if earlier else 0,
        "earlier_fit_cutoff": earlier, "fit":fit,"runtime_seconds":time.monotonic()-start})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    modes = cli.add_mutually_exclusive_group(required=True)
    modes.add_argument("--prepare",type=Path)
    modes.add_argument("--index",type=int,choices=range(len(ROSTER)))
    args = cli.parse_args()
    if args.prepare:
        initialize(args.output,args.prepare)
    else:
        run(args.output,ROSTER[args.index],int(os.environ.get("SLURM_CPUS_PER_TASK","1")))
