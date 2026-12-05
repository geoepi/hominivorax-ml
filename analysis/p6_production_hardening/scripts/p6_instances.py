"""Verify fitted-instance provenance and build deterministic P4 references."""

from __future__ import annotations

import argparse
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "analysis/structured_a3_fullfit/scripts"))
sys.path.insert(0, str(ROOT / "analysis/p4_uncertainty_extrapolation/scripts"))
import run_fullfit_products as fullfit
import run_p4_uncertainty_extrapolation as p4

ARCHITECTURE = "STRUCTURED_A3"
NODE_COUNT = 10037
SUPPORT_METHOD = "P4_TRAINING_KNN_RANGE"
UNCERTAINTY_METHOD = "P4_EXACT_HURDLE"
FREEZE_SHA256 = "420946f5752d24eeb643ec1bc0052d69420310d4c01d4795da23f11486a3de33"


class CompatibilityError(ValueError):
    """The selected artifact cannot satisfy the operational contract."""


def require(condition, message):
    if not condition:
        raise CompatibilityError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"Expected a JSON object: {Path(path).name}")
    return value


def record(path):
    path = Path(path).resolve(strict=True)
    return {"path": str(path), "sha256": sha(path)}


def verified(entry, base, label):
    require(isinstance(entry, dict) and {"path", "sha256"} <= entry.keys(), f"{label} record missing")
    path = Path(entry["path"])
    path = (Path(base) / path).resolve() if not path.is_absolute() else path.resolve()
    require(path.is_file() and sha(path) == entry["sha256"].lower(), f"{label} checksum mismatch or file missing")
    return path


def monday(label):
    y, w = label.split("-W")
    value = date.fromisocalendar(int(y), int(w), 1)
    year, week, _ = value.isocalendar()
    require(label == f"{year:04d}-W{week:02d}", "Week is not canonical ISO format")
    return value


def timestamp(value):
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(moment.utcoffset() is not None, "Timestamp must have a timezone")
    return moment


def payload_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_model(instance, model):
    freeze = ROOT / "config/production_model_freeze.json"
    require(sha(freeze) == FREEZE_SHA256, "Immutable scientific freeze checksum differs")
    specification = read(freeze)
    predictor_order = [item["name"] for item in specification["predictor_specification"]["ordered_predictors"]]
    require(instance["architecture"] == ARCHITECTURE and model["model_id"] == fullfit.MODEL_ID,
            "Incompatible scientific architecture")
    require(model["predictor_order"] == predictor_order == fullfit.FEATURE_ORDER and model["predictor_count"] == 34
            and model["transformations"] == fullfit.TRANSFORMATIONS, "Predictor schema or transforms differ")
    require(model["theta_fixed"] is True and model["theta"] == fullfit.FIXED_THETA
            and model["penalty"] == fullfit.PENALTY and model["objective"] == "exact_joint_hurdle_nll",
            "Frozen hurdle specification differs")
    weeks = (monday(instance["fit_end_week"]) - monday(instance["fit_start_week"])).days // 7 + 1
    require(instance["fit_start_week"] == fullfit.START_WEEK and weeks > 0
            and (model["fit_start_week"], model["fit_end_week"], model["fit_week_count"]) ==
            (instance["fit_start_week"], instance["fit_end_week"], weeks)
            and model["training_rows"] == weeks * NODE_COUNT, "Fitted horizon or canonical training size differs")
    require(model["status"] == "completed_full_fit" and all(
        model["fit_info"][f"{name}_success"] is True for name in ("occurrence", "count")), "Fit is incomplete")
    for part in ("occurrence", "count"):
        values = np.asarray(model[f"{part}_coefficients"], dtype=float)
        require(values.shape == (35,) and np.isfinite(values).all(), "Fitted coefficients are invalid")
    state = model["scaling"]
    unscaled = [i for i, name in enumerate(predictor_order) if name.endswith(("_imputed", "_available"))
                or name in fullfit.CALENDAR_FEATURES]
    scaled = [i for i in range(34) if i not in unscaled]
    mean, sd = (np.asarray(state[key], dtype=float) for key in ("training_mean", "training_sd"))
    require(state["feature_names"] == predictor_order and mean.shape == sd.shape == (34,)
            and np.isfinite(mean).all() and np.isfinite(sd).all() and np.all(sd > 0)
            and state["unscaled_feature_indices"] == unscaled and state["scaled_feature_indices"] == scaled
            and np.all(mean[unscaled] == 0) and np.all(sd[unscaled] == 1)
            and payload_sha(state) == instance["scaling_sha256"], "Fitted scaling does not match")


def load_instance(path, require_support=True):
    path = Path(path)
    data = read(path)
    require(data["schema_version"] == 1 and data["acceptance_status"] == "ACCEPTED",
            "Fitted instance has not been accepted")
    require(isinstance(data["instance_id"], str) and data["instance_id"].strip()
            and data["instance_id"] != ARCHITECTURE, "Distinct fitted instance ID required")
    timestamp(data["accepted_at_utc"])
    model_path = verified(data["model"], path.parent, "fitted model")
    model = read(model_path)
    validate_model(data, model)
    acceptance = read(verified(data["acceptance_evidence"], path.parent, "acceptance evidence"))
    require(acceptance.get("routine_fit_acceptance") == "ACCEPTED_BY_PROJECT_OWNER"
            and acceptance.get("accepted_instance") == data["instance_id"]
            and acceptance.get("accepted_model_sha256") == data["model"]["sha256"], "Acceptance evidence differs")
    fit_info = read(verified(data["fit_manifest"], path.parent, "fit provenance"))
    observed = fit_info["horizon"]
    require(fit_info["status"] == "fit_complete"
            and (observed["full_fit_start_week"], observed["full_fit_end_week"], observed["node_count"]) ==
            (data["fit_start_week"], data["fit_end_week"], NODE_COUNT), "Fit provenance horizon differs")
    source = fit_info["source_artifacts"]
    for key in ("production_manifest", "weeks", "nodes", "static_features", "calendar_features",
                "anthropogenic_features", "soil_features", "front_feature_manifest"):
        require(key in source, f"Fit provenance lacks {key}")
    response = read(verified(source["production_manifest"], path.parent, "training source manifest"))
    obs = response["observation_source"]
    require(obs["sha256"] == acceptance["accepted_observation_sha256"] == data["observation_sha256"],
            "Training observation vintage differs")
    require(data["uncertainty"] == {"predictive": UNCERTAINTY_METHOD, "parameter": "NOT_COMPUTED_OPERATIONALLY"},
            "Unrecognized uncertainty contract for refreshed model")
    fit = SimpleNamespace(data=data, model=model, model_path=model_path, manifest_path=path,
                          source=source, response=response, support=None)
    if require_support:
        support_path = verified(data["support_reference"], path.parent, "support reference metadata")
        support = read(support_path)
        require(support["method"] == SUPPORT_METHOD and support["model_sha256"] == data["model"]["sha256"]
                and support["scaling_sha256"] == data["scaling_sha256"]
                and support["fit_manifest_sha256"] == data["fit_manifest"]["sha256"]
                and support["training_rows"] == model["training_rows"], "Support reference belongs to a different fit")
        fit.support = support
        fit.support_root = support_path.parent
    return fit


def source_path(fit, key):
    return verified(fit.source[key], fit.manifest_path.parent, key)


def prepare_support(instance_path, output, workers):
    fit = load_instance(instance_path, require_support=False)
    output = Path(output)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    paths = {name: source_path(fit, name) for name in fit.source}
    bundle = fullfit.load_bundle(SimpleNamespace(
        model_output=paths["production_manifest"].parents[1], front_features=paths["front_features"],
        anthropogenic_features=paths["anthropogenic_features"], soil_features=paths["soil_features"]))
    raw, standardized, state, ranges = p4.training_reference(
        bundle["features"], fit.model["fit_week_count"],
        f'{fit.data["fit_start_week"]}:{fit.data["fit_end_week"]}')
    require(bundle["labels"][0] == fit.data["fit_start_week"] and bundle["labels"][-1] == fit.data["fit_end_week"]
            and len(raw) == fit.model["training_rows"] and payload_sha(state) == fit.data["scaling_sha256"],
            "Rebuilt P4 training design or scaling differs from completed fit")
    del bundle, raw
    tree = p4.cKDTree(standardized, leafsize=40, compact_nodes=True, balanced_tree=True)
    loo = np.empty(len(standardized))
    for start in range(0, len(loo), 20000):
        stop = min(start + 20000, len(loo))
        loo[start:stop] = tree.query(standardized[start:stop], k=2, workers=workers)[0][:, 1]
    require(np.isfinite(loo).all() and (loo >= 0).all(), "Invalid P4 leave-one-out distances")
    np.save(output / "standardized.npy", standardized, allow_pickle=False)
    np.save(output / "leave_one_out.npy", loo, allow_pickle=False)
    ranges.to_parquet(output / "ranges.parquet", index=False)
    metadata = {"method": SUPPORT_METHOD, "model_sha256": fit.data["model"]["sha256"],
                "scaling_sha256": fit.data["scaling_sha256"], "fit_manifest_sha256": fit.data["fit_manifest"]["sha256"],
                "training_rows": len(loo), "artifacts": {name: record(output / name) for name in
                ("standardized.npy", "leave_one_out.npy", "ranges.parquet")}}
    (output / "reference.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instance", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "1")))
    args = parser.parse_args()
    prepare_support(args.instance, args.output, args.workers)


if __name__ == "__main__":
    main()
