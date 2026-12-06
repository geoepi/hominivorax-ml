"""Score archived P2 fits under prespecified environmental latency, without fitting."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis/p4_uncertainty_extrapolation/scripts"))
sys.path.insert(0, str(ROOT / "analysis/structured_a3_prospective_diagnostics/scripts"))
from analysis.p5a_environmental_proxy.scripts import run_p5a_environmental_proxy as p5a
from analysis.p7i_issue_time_validation.scripts import run_p7i_validation as p7i
from analysis.p2_operational_nowcast.scripts.run_p2_operational_nowcast import ztnb_loglikelihood
from run_p4_uncertainty_extrapolation import training_reference, support_class_from_inputs, hurdle_predictive_distribution
from run_diagnostics import spatial_moran

SHARED = Path("/project/disease_ecology/STGNN-output")
P2 = SHARED / "p2_operational_nowcast_20261029"
P7I = SHARED / "p7i_issue_time_validation_20261031_v1"
PROXIES = {"E0-DYNAMIC": (1.0,), "E1-DYNAMIC": (1/3, 1/3, 1/3),
           "E1W-A": (.2, .3, .5), "E1W-B": (.1, .3, .6), "E1W-C": (.1, .2, .7)}
ORIGINS = [f"2026-W{n:02d}" for n in range(16, 37)]
LABEL = "SIMULATED_ENVIRONMENTAL_LATENCY"
N = 10037


def read(path):
    return json.loads(Path(path).read_text())


def record(path):
    return {"path": str(path), "sha256": p5a.sha256_file(path)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verified(path, expected):
    require(p5a.sha256_file(path) == expected, f"checksum mismatch: {path}")
    return Path(path)


def prepare(output):
    m = read(P2 / "manifests/input_manifest.json")
    files = {row["name"]: {"path": row["path"], "sha256": row["sha256"]} for row in m["sources"]}
    active = {}
    for key, item in files.items():
        digest = p5a.sha256_file(Path(item["path"]))
        if key != "production_manifest":
            require(digest == item["sha256"], f"archived P2 input changed: {key}")
        active[key] = {**item, "current_sha256": digest}
    cache = record(P2 / "manifests/a3_features.npy")
    require(cache["sha256"] == m["feature_cache_sha256"], "Archived P2 feature cache changed")
    sources = {"p2_input_manifest": record(P2 / "manifests/input_manifest.json"), "numeric_inputs": active,
               "features": cache, "historical_release_time_available": False,
               "outcome_maturity_verified": False, "evaluation": LABEL, "origins": ORIGINS,
               "prespecification": record(ROOT / "analysis/structured_a3_environmental_latency/prespecification.md")}
    p5a.write_json(output / "evaluation_inputs.json", sources)


def proxy_state(dynamic, origin_index, age, weights):
    require(1 <= age <= 4 and all(w > 0 for w in weights) and np.isclose(sum(weights), 1), "Invalid predeclared proxy")
    ref = origin_index - age
    start = ref - len(weights) + 1
    require(start >= 0, "Incomplete trailing environmental window")
    block = np.asarray(dynamic[start:ref+1], float)
    require(len(block) == len(weights) and np.isfinite(block).all(), "Incomplete or invalid environmental state")
    return np.tensordot(weights, block, axes=1)


def env_metrics(proxy, realized, scales, names):
    delta = proxy - realized
    return [{"predictor": name, "bias": delta[:,j].mean(), "mae": np.abs(delta[:,j]).mean(),
             "rmse": np.sqrt((delta[:,j]**2).mean()), "mean_standardized_error": (delta[:,j]/scales[j]).mean(),
             "sd_proxy_standardized": proxy[:,j].std()/scales[j],
             "sd_realized_standardized": realized[:,j].std()/scales[j]} for j,name in enumerate(names)]


def origin_run(output, origin, workers):
    start = time.time()
    base = output / "origins" / origin
    base.mkdir(parents=True, exist_ok=True)
    success = base / "complete.json"
    if success.exists():
        old = read(success)
        require(old["input_identity"] == p5a.sha256_file(output / "evaluation_inputs.json"), "Restart input manifest changed")
        require(old["worker_sha256"] == p5a.sha256_file(Path(__file__)), "Restart implementation changed")
        for name, value in old["artifacts"].items():
            verified(base / name, value)
        return
    declared = read(output / "evaluation_inputs.json")
    source = {key: Path(value["path"]) for key,value in declared["numeric_inputs"].items()}
    fit_status = read(P2 / "manifests" / f"origin_{origin}.json")
    fit_path = verified(P2 / "fits" / f"origin_{origin}.json", fit_status["fit_artifact_sha256"])
    pred_path = verified(P2 / "predictions" / f"origin_{origin}.parquet", fit_status["prediction_artifact_sha256"])
    fit = p5a.load_fit(fit_path)
    require(fit_status["status"] == "COMPLETED" and fit["origin_week"] == origin
            and fit["training_cutoff"] == origin and fit["theta_fixed"] is True
            and fit["objective"] == "exact_joint_hurdle_nll", "Fit fails the frozen cutoff/specification")
    labels = pd.read_parquet(source["weeks"], columns=["iso_week"])["iso_week"].tolist()
    idx = labels.index(origin)
    take = np.arange(idx+1, idx+4)
    require(fit["training_week_count"] == idx+1 and fit_status["target_weeks"] == [labels[i] for i in take], "Unexpected rolling-origin labels")
    features = np.load(declared["features"]["path"], mmap_mode="r")
    counts = np.load(source["targets_count"], mmap_mode="r")
    dynamic = np.load(source["dynamic_features"], mmap_mode="r")
    nodes = pd.read_parquet(source["nodes"])
    edges = pd.read_parquet(source["nodes"].with_name("edges_queen.parquet"))
    edge_source, edge_target = edges["source_node"].to_numpy(int), edges["target_node"].to_numpy(int)
    require(np.array_equal(dynamic, features[:, :, :12]), "P2 input environmental arrays disagree")
    history, history_meta = p7i.build_history_for_origin(idx, labels, counts, nodes)
    require(history_meta["latest_history_cutoff"] == origin and history_meta["post_origin_positive_sets_empty"], "History cutoff validation failed")
    adjusted = np.array(features[take], dtype=float)
    adjusted[:, :, p7i.HISTORY_START:p7i.HISTORY_END] = history
    keep = ["horizon", "model_node_id", "target_week", "observed_count", "previously_occupied", "country_or_domain_region"]
    ref = pd.read_parquet(pred_path, columns=keep).sort_values(["horizon", "model_node_id"]).reset_index(drop=True)
    require(len(ref) == 3*N and np.array_equal(ref["model_node_id"], np.tile(np.arange(N), 3))
            and np.array_equal(ref["target_week"], np.repeat([labels[i] for i in take], N))
            and np.array_equal(ref["observed_count"], counts[take].reshape(-1)), "Archived pairing keys or responses changed")
    raw, z, state, ranges = training_reference(features, idx+1, f"{labels[0]}:{origin}")
    mean, scales = (np.asarray(state[key]) for key in ("training_mean","training_sd"))
    for key, array in (("training_mean",mean),("training_sd",scales)):
        require(np.array_equal(array, fit["preprocessing"][key]), "Support and fitted scaling differ")
    del raw
    tree = cKDTree(z, leafsize=40, compact_nodes=True, balanced_tree=True)
    loo = tree.query(z, k=2, workers=workers)[0][:,1]
    require(np.isfinite(loo).all(), "Training novelty distances invalid")
    y = ref["observed_count"].to_numpy()
    positive = y > 0
    dist = np.expm1(history[:,:,0]).reshape(-1)
    dist[history[:,:,3].reshape(-1) == 0] = np.nan
    dist_bin = pd.cut(dist, bins=[0,25,50,100,250,500,np.inf], right=False).astype(str)
    cases = [(name, age, weights) for age in (1,2,3,4) for name,weights in PROXIES.items()]
    cases.append(("REALIZED_ENV",0,()))
    pred = base / "predictions.parquet"
    temp = base / "predictions.parquet.part"
    errors, spatial = [], []
    exact = None
    with ParquetSink(temp) as writer:
        for name, age, weights in cases:
            matrix = adjusted.copy()
            if age:
                matrix[:,:,:12] = proxy_state(dynamic, idx, age, weights)
            flat = matrix.reshape(-1,34)
            probability, conditional, mu = p5a.predict_from_fit(fit, flat)
            expected = probability * conditional
            eval_z = (flat-mean)/scales
            novelty = tree.query(eval_z, k=1, workers=workers)[0]
            classes, _ = support_class_from_inputs(flat,eval_z,novelty,ranges,loo)
            distn = hurdle_predictive_distribution(probability,mu)
            p = np.clip(probability,1e-12,1-1e-12)
            nll = -np.where(positive,np.log(p),np.log1p(-p))
            count_nll = np.full(len(p), np.nan)
            count_nll[positive] = -ztnb_loglikelihood(y[positive],mu[positive],p5a.FIXED_THETA)
            joint = nll + np.nan_to_num(count_nll,nan=0.0)
            require(np.isfinite(joint).all() and np.isfinite(expected).all(), "Nonfinite scenario output")
            if name=="E0-DYNAMIC" and age==1:
                exact=probability.copy(),expected.copy()
                previous = P7I / "origins" / f"origin_{origin}.parquet"
                if previous.is_file():
                    status = read(previous.with_suffix(".json"))
                    verified(previous, status["prediction_sha256"])
                    require(status["fit_artifact_sha256"] == fit_status["fit_artifact_sha256"],
                            "P7I reference uses another fit")
                    archived = pd.read_parquet(previous, filters=[("variant","=","V4_ISSUE_TIME_CAUSAL")],
                                               columns=["horizon","model_node_id","p_occurrence","expected_count"])
                    archived = archived.sort_values(["horizon","model_node_id"])
                    require(len(archived) == 3*N and np.allclose(probability, archived["p_occurrence"], atol=1e-10, rtol=0)
                            and np.allclose(expected, archived["expected_count"], atol=1e-10, rtol=0),
                            "Legacy E0 scores differ from P7I V4")
            frame = ref.assign(proxy=name,age=age,origin=origin,environment_reference=(labels[idx-age] if age else ref["target_week"]),
                               extrapolation=(ref["horizon"]+age if age else 0),distance_band=dist_bin,
                               observed_positive=positive,p_occurrence=probability,conditional_count_mean=conditional,expected_count=expected,
                               bernoulli_nll=nll,conditional_nll=count_nll,joint_nll=joint,support_class=classes["support_class"],
                               novelty=novelty,low=distn["full_q025"],high=distn["full_q975"],
                               abs_p_delta=np.abs(probability-exact[0]),abs_expected_delta=np.abs(expected-exact[1]))
            writer.write(frame)
            for j,h in enumerate((1,2,3)):
                section=slice(j*N,(j+1)*N)
                dims={"origin":origin,"target":labels[take[j]],"proxy":name,"age":age,"horizon":h,"extrapolation":age+h if age else 0}
                errors.extend({**dims,**metrics} for metrics in env_metrics(matrix[j,:,:12], dynamic[take[j]],scales,p5a.ENVIRONMENTAL_FEATURES))
                spatial.append({**dims,"occurrence_moran_i":spatial_moran(positive[section]-probability[section],edge_source,edge_target),
                                "expected_count_moran_i":spatial_moran(y[section]-expected[section],edge_source,edge_target)})
    os.replace(temp,pred)
    p5a.write_csv(base/"environment_errors.csv",pd.DataFrame(errors))
    p5a.write_csv(base/"spatial_residuals.csv",pd.DataFrame(spatial))
    p5a.write_json(success,{"origin":origin,"targets":[labels[i] for i in take],"fit_sha256":fit_status["fit_artifact_sha256"],
        "training_cutoff":fit["training_cutoff"],"training_rows":len(z),"history":history_meta,
        "row_count":3*N*len(cases),"runtime_seconds":time.time()-start,
        "input_identity":p5a.sha256_file(output/"evaluation_inputs.json"),"worker_sha256":p5a.sha256_file(Path(__file__)),
        "artifacts":{name:p5a.sha256_file(base/name) for name in ("predictions.parquet","environment_errors.csv","spatial_residuals.csv")}})


class ParquetSink:
    def __init__(self,path):
        self.path=path
        self.writer=None

    def __enter__(self):
        return self

    def write(self,frame):
        table=pa.Table.from_pandas(frame,preserve_index=False)
        if self.writer is None:
            self.writer=pq.ParquetWriter(self.path,table.schema)
        self.writer.write_table(table)

    def __exit__(self,*args):
        if self.writer is not None:
            self.writer.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--origin-index",type=int,choices=range(len(ORIGINS)))
    parser.add_argument("--workers",type=int,default=int(os.environ.get("SLURM_CPUS_PER_TASK","1")))
    args=parser.parse_args()
    if args.origin_index is None:
        prepare(args.output)
    else:
        origin_run(args.output,ORIGINS[args.origin_index],args.workers)
