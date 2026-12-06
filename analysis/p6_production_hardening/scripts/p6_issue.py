"""Build response-free predictors and forecasts for a selected fitted instance."""

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

import p6_instances as instances
from p6_instances import CompatibilityError, NODE_COUNT, fullfit, p4, require
from p6_time import IssueTime, week
from build_a3_front_features import _source_counts
from run_task3a_v2_audit import causal_front_descriptors

HORIZONS = (1, 2, 3)
H0_TARGET_RELATIVE = "H0_TARGET_RELATIVE_V1"
H1_LAST_AVAILABLE = "H1_LAST_AVAILABLE_HISTORY_V1"
ENV_NAMES = fullfit.FEATURE_ORDER[:12]
CALENDAR_PERIOD = 52.1775
STATIC_NAMES = fullfit.FEATURE_ORDER[12:22]
DISTANCES = ("distance_to_any_prior_detection_km", "distance_to_previous4_detection_km",
             "weeks_since_any_detection_within_50km")


def environment_proxy(values, proxy):
    """E1 retains its three-week mean as a separate sensitivity."""
    if proxy == "E0_LAST_AVAILABLE":
        require(len(values) == 1, "E0 requires exactly the T-1 state")
        return values[-1]
    require(proxy == "E1_TRAILING3_MEAN" and len(values) == 3,
            "E1 requires the T-3, T-2 and T-1 states")
    return np.mean(values, axis=0)


def issue_inventory(root, reference):
    return {name: bool(list((Path(root) / name / "weekly").glob(f"*_{reference}.tif")))
            for name in ENV_NAMES}


def geometry(dataset):
    crs = dataset.crs.to_dict()
    names = ("proj", "lat_0", "lon_0", "lat_1", "lat_2", "x_0", "y_0", "datum", "ellps", "units")
    return dataset.shape, tuple(dataset.transform), {key: crs.get(key) for key in names}


def read_environment(entry, name, reference, as_of, replay, base, root, specification, grid, indices):
    require(entry["week"] == reference, f"{name} does not identify required E0 week {reference}")
    available_at = instances.timestamp(entry["available_at_utc"])
    require(replay or available_at <= as_of, f"{name} publication is after issue")
    raster_path = instances.verified(entry["raster"], base, f"{name} E0 raster")
    sidecar_path = instances.verified(entry["sidecar"], base, f"{name} E0 sidecar")
    require(raster_path.parent == (Path(root) / name / "weekly").resolve()
            and raster_path.name.endswith(f"_{reference}.tif")
            and sidecar_path == Path(str(raster_path) + ".json"), f"{name} is outside the registered E0 product path")
    metadata = instances.read(sidecar_path)
    require(all(metadata.get(key) == value for key, value in specification.items()),
            f"{name} processing specification differs from the accepted instance")
    required_days = [(instances.monday(reference) + timedelta(days=n)).isoformat() for n in range(7)]
    require(metadata["week_id"] == reference and metadata["variable_id"] == name
            and metadata["output_sha256"] == entry["raster"]["sha256"]
            and metadata["selected_daily_dates"] == required_days
            and metadata["aggregation_algorithm_version"] == "weekly-v3-support-mask",
            f"{name} processing provenance is incompatible")
    created = datetime.fromisoformat(metadata["created_utc"].replace("Z", "+00:00"))
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    require(replay or created <= available_at, f"{name} publication precedes raster creation")
    with rasterio.open(raster_path) as dataset:
        require(geometry(dataset) == grid, f"{name} grid differs from the fitted canonical mask")
        data = dataset.read(1, masked=True).astype(float).filled(np.nan)
    values = data[indices]
    require(np.isfinite(values).all(), f"{name} has missing canonical cells")
    return values


def future_calendar(last_week, last_values, targets):
    step = np.array([(instances.monday(target) - instances.monday(last_week)).days / 7
                     for target in targets])
    theta = 2 * np.pi * step / CALENDAR_PERIOD
    sin0, cos0 = last_values
    return np.column_stack((sin0 * np.cos(theta) + cos0 * np.sin(theta),
                            cos0 * np.cos(theta) - sin0 * np.sin(theta)))


def future_history(fit, nodes, classified, cutoff, targets, *, proxy=H0_TARGET_RELATIVE):
    require(proxy in (H0_TARGET_RELATIVE, H1_LAST_AVAILABLE), "Unknown detection-history proxy")
    calendar_path = instances.verified(fit.data["history_weeks"], fit.manifest_path.parent, "fitted history calendar")
    history = pd.read_parquet(calendar_path, columns=["history_index", "iso_week"]).sort_values("history_index")
    start, end = instances.monday(history["iso_week"].iloc[0]), instances.monday(targets[-1])
    labels = [week(start + timedelta(weeks=i)) for i in range((end - start).days // 7 + 1)]
    require(history["iso_week"].tolist() == labels[:len(history)], "Fitted history calendar is discontinuous")
    require(cutoff in labels and cutoff < targets[0], "Invalid observation history boundary")
    state_weeks = targets if proxy == H0_TARGET_RELATIVE else [week(instances.monday(cutoff) + timedelta(weeks=1))]
    usable = {label: i for i, label in enumerate(labels) if label <= cutoff}
    counts = _source_counts(classified, usable, NODE_COUNT)
    positives = [np.flatnonzero(row) for row in counts]
    positives.extend(np.empty(0, dtype=int) for _ in range(len(labels) - len(positives)))
    state = causal_front_descriptors(positives, nodes[["x", "y"]].to_numpy(float), nodes["lat"].to_numpy(float), labels)
    frame = state[state["week"].isin(state_weeks)].sort_values(["week", "node_id"])
    require(np.array_equal(frame["node_id"].to_numpy(), np.tile(np.arange(NODE_COUNT), len(state_weeks))),
            "Future history node order differs")
    front = instances.read(instances.source_path(fit, "front_feature_manifest"))["leakage_audit"]
    raw = frame[list(DISTANCES)].to_numpy(float)
    available = np.isfinite(raw)
    placeholders = np.array([front["distance_placeholder_km"], front["distance_placeholder_km"],
                             front["recency_placeholder_weeks"]])
    features = np.column_stack([np.log1p(np.where(available, raw, placeholders)), available]).reshape(
        len(state_weeks), NODE_COUNT, len(fullfit.HISTORY_FEATURES))
    if proxy == H0_TARGET_RELATIVE:
        return features
    return np.broadcast_to(features, (len(targets), NODE_COUNT, features.shape[-1]))


def static_predictors(fit):
    stock = np.load(instances.source_path(fit, "static_features"), allow_pickle=False).astype(float)
    require(stock.shape == (NODE_COUNT, len(STATIC_NAMES)), "Fitted livestock shape differs")
    stock[:, :5] = np.log1p(stock[:, :5])
    road = fullfit.validate_feature_nodes(pd.read_parquet(instances.source_path(fit, "anthropogenic_features")), "anthropogenic")
    soil = fullfit.validate_feature_nodes(pd.read_parquet(instances.source_path(fit, "soil_features")), "soil")
    above = np.log1p(road[["road_density", "night_illumination"]].to_numpy(float))
    soil_names = [name if name in soil.columns else f"{name}__mean" for name in fullfit.FEATURE_ORDER[-2:]]
    return stock, np.column_stack((above, soil[soil_names].to_numpy(float)))


def validate_support(fit):
    require(set(fit.support["artifacts"]) == {"standardized.npy", "leave_one_out.npy", "ranges.parquet"},
            "P4 support inventory is incomplete")
    return {name: instances.verified(entry, fit.support_root, f"P4 {name}")
            for name, entry in fit.support["artifacts"].items()}


def prepare(fit, issue_week, receipts_root, environmental_root, replay, *,
            reference=None, horizons=HORIZONS, verified_receipt=None):
    timing = IssueTime(issue_week)
    issue, as_of = timing.start, timing.timestamp
    reference = timing.last_completed if reference is None else reference
    targets = [timing.target(h) for h in horizons]
    inventory = issue_inventory(environmental_root, reference)
    report = {"architecture": instances.ARCHITECTURE, "selected_instance": fit.data["instance_id"],
              "model_sha256": fit.data["model"]["sha256"], "issue_week": issue_week,
              "required_environment_weeks": [reference], "required_products": ENV_NAMES,
              "available_products_on_disk": {reference: [k for k, found in inventory.items() if found]},
              "missing_environment_products": [k for k, found in inventory.items() if not found],
              "target_weeks": targets, "observation_history_cutoff": None,
              "predictor_bundle_ready": False, "support_compatible": False,
              "uncertainty_compatibility": fit.data["uncertainty"], "forecast_horizons_available": [],
              "replay": replay, "blockers": [], "input_receipt_sha256": None}
    try:
        support_paths = validate_support(fit)
        report["support_compatible"] = True
    except (CompatibilityError, OSError) as exc:
        report["blockers"].append({"code": "SUPPORT_REFERENCE_INVALID", "message": str(exc)})
    receipt_path = Path(receipts_root) / f"{issue_week}.json"
    if report["missing_environment_products"]:
        report["blockers"].append({"code": "MISSING_E0_PRODUCTS", "message": f"Required environmental products for {reference} are absent"})
    if verified_receipt is None and not receipt_path.is_file():
        report["blockers"].append({"code": "MISSING_ISSUE_RECEIPT", "message": "Issue-time environmental and history receipt is missing"})
    if not replay and instances.timestamp(fit.data["accepted_at_utc"]) > as_of:
        report["blockers"].append({"code": "MODEL_NOT_ACCEPTED_BY_ISSUE", "message": "Fitted instance was accepted after the issue"})
    if report["blockers"]:
        return report, None
    base = receipt_path.parent
    try:
        if verified_receipt is None:
            receipt = instances.read(receipt_path)
            report["input_receipt_sha256"] = instances.sha(receipt_path)
        else:
            receipt = verified_receipt
            report["input_receipt_sha256"] = instances.payload_sha(receipt)
        require(receipt["schema_version"] == 1 and receipt["issue_week"] == issue_week,
                "Issue receipt schema or issue week differs")
        require(not receipt.get("replay_only", False) or replay, "Receipt is restricted to historical replay")
        require(set(receipt["environment"]) == set(ENV_NAMES), "Issue receipt must identify all 12 E0 products")
        history = receipt["observation_history"]
        cutoff = history["cutoff_week"]
        report["observation_history_cutoff"] = cutoff
        require(instances.monday(cutoff) <= issue, "Observation-history cutoff is after issue")
        require(replay or instances.timestamp(history["available_at_utc"]) <= as_of, "Observation history publication is after issue")
        classified = pd.read_parquet(instances.verified(history["classification"], base, "canonical observation history"),
                                     columns=["iso_week", "model_node_id", "revised_domain_membership"])
        nodes_path = instances.source_path(fit, "nodes")
        require(history["canonical_nodes_sha256"] == instances.sha(nodes_path),
                "Observation history was assigned to a different canonical node table")
        nodes = fullfit.validate_nodes(pd.read_parquet(nodes_path))
        mask = instances.verified(fit.data["canonical_mask"], fit.manifest_path.parent, "canonical mask")
        with rasterio.open(mask) as dataset:
            grid = geometry(dataset)
            row, col = nodes["row"].to_numpy(int) - 1, nodes["column"].to_numpy(int) - 1
            require(np.array_equal(nodes["raster_cell"].to_numpy(int) - 1, row * dataset.width + col)
                    and row.min() >= 0 and col.min() >= 0 and row.max() < dataset.height and col.max() < dataset.width,
                    "Canonical raster cell geometry differs")
        specification = fit.data["environment_specification"]
        fields = {"variable_spec_hash", "weekly_statistic", "template_sha256", "support_mask_sha256",
                  "aggregation_algorithm_version"}
        require(set(specification) == set(ENV_NAMES)
                and all(set(specification[name]) >= fields for name in ENV_NAMES),
                "Accepted environment specification is incomplete")
        values = np.column_stack([read_environment(receipt["environment"][name], name, reference, as_of, replay,
                                                   base, environmental_root, specification[name], grid, (row, col))
                                  for name in ENV_NAMES])
        fitted_calendar = pd.read_parquet(instances.source_path(fit, "calendar_features"),
                                          columns=["week_sin", "week_cos"]).to_numpy(float)
        last_week = fit.data["fit_end_week"]
        previous_week = week(instances.monday(last_week) - timedelta(weeks=1))
        require(np.allclose(future_calendar(previous_week, fitted_calendar[-2], [last_week])[0],
                            fitted_calendar[-1], atol=1e-12, rtol=0), "Fitted calendar phase differs")
        calendar = future_calendar(last_week, fitted_calendar[-1], targets)
        causal = future_history(fit, nodes, classified, cutoff, targets)
        stock, landscape = static_predictors(fit)
        def expand(array):
            return np.broadcast_to(array, (len(horizons), *array.shape))

        features = np.concatenate((expand(environment_proxy([values], "E0_LAST_AVAILABLE")), expand(stock),
                                   np.broadcast_to(calendar[:, None, :], (len(horizons), NODE_COUNT, 2)),
                                   causal, expand(landscape)), axis=2)
        require(features.shape == (len(horizons), NODE_COUNT, 34) and np.isfinite(features).all(),
                "Prediction features violate frozen shape or finite-value contract")
    except (CompatibilityError, OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        report["blockers"].append({"code": "INCOMPATIBLE_ISSUE_INPUT", "message": str(exc)})
        return report, None
    report["predictor_bundle_ready"] = True
    report["forecast_horizons_available"] = list(horizons)
    return report, (features, nodes, support_paths)


def predict(fit, issue_report, bundle, *, proxy_id="E0_LAST_AVAILABLE"):
    features, nodes, support_paths = bundle
    horizons = issue_report["forecast_horizons_available"]
    raw = features.reshape(-1, 34)
    scaling = fit.model["scaling"]
    standardized = (raw - scaling["training_mean"]) / scaling["training_sd"]
    state = {"occurrence_beta": np.asarray(fit.model["occurrence_coefficients"], float),
             "count_beta": np.asarray(fit.model["count_coefficients"], float)}
    p, conditional, mu = fullfit.predict(state, standardized)
    support = np.load(support_paths["standardized.npy"], mmap_mode="r", allow_pickle=False)
    loo = np.load(support_paths["leave_one_out.npy"], mmap_mode="r", allow_pickle=False)
    ranges = pd.read_parquet(support_paths["ranges.parquet"])
    require(support.shape == (fit.model["training_rows"], 34) and loo.shape == support.shape[:1]
            and ranges["feature_name"].tolist() == fullfit.FEATURE_ORDER
            and np.isfinite(support).all() and np.isfinite(loo).all(), "Incompatible P4 reference arrays")
    tree = p4.cKDTree(support, leafsize=40, compact_nodes=True, balanced_tree=True)
    workers = int(os.environ.get("SLURM_CPUS_PER_TASK", "1"))
    distance = tree.query(standardized, k=1, workers=workers)[0]
    flags, thresholds = p4.support_class_from_inputs(raw, standardized, distance, ranges, loo)
    intervals = p4.hurdle_predictive_distribution(p, mu)
    support_class = flags["support_class"].to_numpy()
    warning = np.select([support_class == "EXTRAPOLATIVE", support_class == "CAUTION"],
                        ["EXTRAPOLATIVE_SUPPORT;PARTIAL_UNCERTAINTY", "CAUTION_SUPPORT;PARTIAL_UNCERTAINTY"],
                        default="PARTIAL_UNCERTAINTY")
    result = pd.DataFrame({
        "canonical_node_id": np.tile(nodes["canonical_node_id"].to_numpy(), len(horizons)),
        "model_node_id": np.tile(nodes["model_node_id"].to_numpy(), len(horizons)),
        "issue_week": issue_report["issue_week"], "target_week": np.repeat(issue_report["target_weeks"], NODE_COUNT),
        "horizon": np.repeat(horizons, NODE_COUNT), "p_occurrence": p, "conditional_count_mean": conditional,
        "expected_count": p * conditional, "full_q025": intervals["full_q025"], "full_q975": intervals["full_q975"],
        "p_boot_sd": np.nan, "expected_boot_sd": np.nan, "novelty_knn_distance": distance, "support_class": support_class,
        "warning_flags": warning, "model_uncertainty_status": fit.data["uncertainty"]["parameter"],
        "model_id": fit.data["instance_id"], "model_sha256": fit.data["model"]["sha256"], "proxy_id": proxy_id,
    })
    return result, thresholds
