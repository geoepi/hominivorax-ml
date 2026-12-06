"""Prepare, issue and register E0-DYNAMIC forecasts in a dedicated namespace."""

import argparse
import hashlib
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from a3_pipeline import load_yaml
import p6_instances as instances
import p6_issue as p6
import p6_production as production
import p6_shadow_contract as contract
from p6_shadow_contract import CLASSIFICATION, HORIZONS, PROXY, IssueTime, require

ATLAS_SHADOW = Path("/project/disease_ecology/STGNN-output/structured_a3_shadow_forecasts/v1")
ATLAS_SELECTOR = Path("/project/disease_ecology/STGNN-production-config/atlas-production.yaml")
KNOWN_ERRORS = (ValueError, OSError, KeyError, TypeError, IndexError, RuntimeError, subprocess.SubprocessError)


def active_model(selector):
    selection = load_yaml(selector)["p6_inference_config"]
    config_path = instances.verified(selection, selector.parent, "active P6 configuration")
    config, digest = production.load_config(config_path)
    production.verify_referenced_hashes(config)
    fit = production.resolve_fitted(SimpleNamespace(config=config_path), config)
    return config, fit, {
        "selector_sha256": instances.sha(selector),
        "config_sha256": digest,
        "instance_manifest_sha256": instances.sha(fit.manifest_path),
        "model_id": fit.data["instance_id"],
        "model_sha256": fit.data["model"]["sha256"],
        "model_training_end": fit.data["fit_end_week"],
        "support_sha256": fit.data["support_reference"]["sha256"],
        "code_git_sha": production.git_sha(),
    }


def portfolio_identity(manifest, root, reference):
    end = (IssueTime(reference).start + timedelta(days=6)).isoformat()
    require(manifest["status"] == "success" and manifest["profile"] == "production"
            and (Path(manifest["output_root"]) / "data" / "production").resolve() == Path(root).resolve()
            and set(manifest["product_ids"]) == set(p6.ENV_NAMES)
            and manifest["portfolio_inventory_start"] <= IssueTime(reference).start.isoformat()
            and end <= manifest["portfolio_inventory_end"],
            "Successful portfolio does not cover the common production week and products")
    require(manifest["source_git_commit"] == manifest["installed_git_commit"],
            "Portfolio source and installed software differ")
    return manifest["source_git_commit"]


def stage_accounting(manifest, reference):
    stages = {}
    portfolio_done = contract.utc(manifest["completed_at"].replace(" UTC", "Z"))
    previous = IssueTime(reference).timestamp + timedelta(weeks=1)
    for stage, field in (("acquisition", "source_job_ids"), ("processing", "aggregation_job_ids")):
        expected = {str(value) for value in manifest[field].values()}
        require(len(expected) >= 5 and all(job.isdecimal() for job in expected),
                f"Portfolio {stage} Slurm inventory is incomplete")
        command = ["sacct", "-X", "-n", "-P", "-j", ",".join(sorted(expected)), "-o", "JobIDRaw,State,End"]
        result = subprocess.run(command, env={**os.environ, "TZ": "UTC"}, check=True, capture_output=True, text=True)
        records = {}
        for line in result.stdout.splitlines():
            job, state, end = line.rstrip("|").split("|")
            require(job in expected and job not in records and state == "COMPLETED", f"Incomplete {stage} job")
            completed = contract.utc(end + "Z")
            require(previous <= completed <= portfolio_done, f"Invalid {stage} completion timestamp")
            records[job] = contract.iso(completed)
        require(set(records) == expected, f"Missing {stage} Slurm accounting")
        stages[stage] = records
        previous = max(map(contract.utc, records.values()))
    return stages


def sidecar_created(metadata):
    # cds-datagrab writes its created_utc field with an implicit UTC offset.
    moment = datetime.fromisoformat(metadata["created_utc"].replace(" UTC", "Z"))
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def environment_receipt(fit, reference, root, portfolio):
    manifest = contract.read(portfolio)
    commit = portfolio_identity(manifest, root, reference)
    week_end = IssueTime(reference).timestamp + timedelta(weeks=1)
    completed = contract.utc(manifest["completed_at"].replace(" UTC", "Z"))
    require(week_end <= completed <= contract.now(), "Portfolio completion timestamp is inconsistent")
    accounting = stage_accounting(manifest, reference)
    nodes_path = instances.source_path(fit, "nodes")
    nodes = p6.fullfit.validate_nodes(pd.read_parquet(nodes_path))
    mask_path = instances.verified(fit.data["canonical_mask"], fit.manifest_path.parent, "canonical mask")
    row = nodes["row"].to_numpy(int) - 1
    col = nodes["column"].to_numpy(int) - 1
    with rasterio.open(mask_path) as mask:
        grid = p6.geometry(mask)
        require(row.min() >= 0 and col.min() >= 0 and row.max() < mask.height and col.max() < mask.width
                and np.array_equal(row * mask.width + col + 1, nodes["raster_cell"]),
                "Canonical node order or raster geometry differs")
    entries = {}
    for name in p6.ENV_NAMES:
        paths = list((root / name / "weekly").glob(f"*_{reference}.tif"))
        require(len(paths) == 1, f"Expected exactly one weekly product for {name}", missing=not paths)
        raster = paths[0]
        sidecar = raster.with_name(raster.name + ".json")
        metadata = contract.read(sidecar)
        require(sidecar_created(metadata) <= completed,
                f"{name} weekly product was created after portfolio validation")
        days = metadata["selected_daily_dates"]
        daily_paths = metadata["selected_daily_paths"]
        digests = metadata["selected_daily_sha256"]
        require(len(days) == len(daily_paths) == len(digests) == 7, f"Incomplete daily provenance for {name}")
        daily = []
        for date, path, digest in zip(days, daily_paths, digests):
            artifact = {"path": path, "sha256": digest}
            daily_path = contract.checked_file(artifact)
            require(daily_path.parent.resolve() == (root / name / "daily").resolve()
                    and daily_path.name.endswith(f"_{date}.tif"), f"Unexpected daily path for {name}")
            daily.append({"date": date, **artifact})
        entry = {"week": reference, "available_at_utc": contract.iso(contract.now()),
                 "raster": contract.record(raster), "sidecar": contract.record(sidecar), "daily": daily}
        p6.read_environment(entry, name, reference, contract.now(), False, portfolio.parent,
                            root, fit.data["environment_specification"][name], grid, (row, col))
        entries[name] = entry
    created = contract.iso(contract.now())
    for entry in entries.values():
        entry["available_at_utc"] = created
    return {
        "schema_version": 1, "record_type": "environment_availability", "classification": CLASSIFICATION,
        "week": reference, "available_at_utc": created, "created_at_utc": created, "products": entries,
        "validated_portfolio": contract.record(portfolio), "source_software_commit": commit,
        "processing_specification_sha256": instances.payload_sha(fit.data["environment_specification"]),
        "canonical_nodes_sha256": instances.sha(nodes_path), "canonical_mask_sha256": instances.sha(mask_path),
        "complete_common_week": True, "canonical_grid_and_support_verified": True,
        "portfolio_completed_at_utc": contract.iso(completed),
        "acquisition_completed_at_utc": max(accounting["acquisition"].values()),
        "processing_completed_at_utc": max(accounting["processing"].values()),
        "slurm_completed_jobs_utc": accounting,
    }


def verify_environment(fit, environmental, environmental_root, issue, replay, *, as_of=None):
    available, _ = contract.verify_times(environmental, issue, replay=replay, available_before=as_of)
    require(environmental["schema_version"] == 1
            and environmental["record_type"] == "environment_availability"
            and environmental["complete_common_week"] is True
            and environmental["canonical_grid_and_support_verified"] is True
            and environmental["canonical_nodes_sha256"] == instances.sha(instances.source_path(fit, "nodes"))
            and environmental["canonical_mask_sha256"] == fit.data["canonical_mask"]["sha256"]
            and environmental["processing_specification_sha256"] ==
            instances.payload_sha(fit.data["environment_specification"]),
            "Environmental receipt does not authenticate the complete canonical fitted-instance specification")
    portfolio = contract.read(contract.checked_file(environmental["validated_portfolio"]))
    reference = environmental["week"]
    require(portfolio_identity(portfolio, environmental_root, reference) == environmental["source_software_commit"],
            "Environmental receipt portfolio identity differs")
    completed = contract.utc(environmental["portfolio_completed_at_utc"])
    require(completed == contract.utc(portfolio["completed_at"].replace(" UTC", "Z"))
            and IssueTime(reference).timestamp + timedelta(weeks=1) <= completed <= available,
            "Environmental portfolio validation or availability time differs")
    accounting = environmental["slurm_completed_jobs_utc"]
    acquisition = accounting["acquisition"]
    processing = accounting["processing"]
    require(set(acquisition) == set(map(str, portfolio["source_job_ids"].values()))
            and set(processing) == set(map(str, portfolio["aggregation_job_ids"].values()))
            and environmental["acquisition_completed_at_utc"] == max(acquisition.values())
            and environmental["processing_completed_at_utc"] == max(processing.values())
            and IssueTime(reference).timestamp + timedelta(weeks=1) <= min(map(contract.utc, acquisition.values()))
            <= max(map(contract.utc, acquisition.values())) <= min(map(contract.utc, processing.values()))
            <= max(map(contract.utc, processing.values())) <= completed,
            "Environmental acquisition or processing completion evidence differs")
    entries = environmental["products"]
    require(set(entries) == set(p6.ENV_NAMES), "Environmental receipt lacks frozen products", missing=True)
    for entry in entries.values():
        require(contract.utc(entry["available_at_utc"]) == available, "Environmental products lack a common availability time")
        require(len(entry["daily"]) == 7, "Environmental receipt lacks seven daily source records")
        metadata = contract.read(contract.checked_file(entry["sidecar"]))
        require(sidecar_created(metadata) <= completed
                and [row["date"] for row in entry["daily"]] == metadata["selected_daily_dates"]
                and [row["path"] for row in entry["daily"]] == metadata["selected_daily_paths"]
                and [row["sha256"] for row in entry["daily"]] == metadata["selected_daily_sha256"],
                "Daily receipt identity differs from validated weekly aggregation")
    return entries


def validate_history_artifacts(fit, history, *, prospective=False):
    available = contract.utc(history["available_at_utc"])
    created = contract.utc(history["created_at_utc"])
    require(history["schema_version"] == 1 and history["record_type"] == "observation_history"
            and isinstance(history["reporting_limitations"], str) and bool(history["reporting_limitations"].strip())
            and isinstance(history["duplicate_disposition"], str) and bool(history["duplicate_disposition"].strip()),
            "Observation history metadata or cutoff does not follow the issue contract")
    source_available = contract.utc(history["source_available_at_utc"])
    require(source_available <= available <= created, "History processing precedes source availability")
    release = contract.read(contract.checked_file(history["source_release_receipt"]))
    require(release["source"] == history["source"] and
            contract.utc(release["available_at_utc"]) == source_available,
            "Source release record does not authenticate the observation vintage")
    contract.checked_file(history["source"])
    assignment = contract.read(contract.checked_file(history["canonical_assignment"]))
    require(not prospective or (release.get("evidence_class") == "SOURCE_RELEASE_VERIFIED_FOR_FORWARD_USE"
                               and assignment.get("evidence_class") == "CANONICAL_CLASSIFICATION_VERIFIED_FOR_FORWARD_USE"),
            "Source and canonical assignment are not authenticated for forward use")
    nodes = instances.sha(instances.source_path(fit, "nodes"))
    require(history["canonical_nodes_sha256"] == nodes == assignment["canonical_nodes_sha256"]
            and assignment["canonical_mask_sha256"] == fit.data["canonical_mask"]["sha256"]
            and assignment["classification"] == history["classification"]
            and assignment["source"] == history["source"]
            and assignment["duplicate_disposition"] == history["duplicate_disposition"],
            "Observation receipt does not bind source, classification and fitted canonical domain")
    frame = pd.read_parquet(contract.checked_file(history["classification"]), columns=["iso_week"])
    weeks = set(frame["iso_week"].dropna())
    require(bool(weeks) and max(weeks, key=instances.monday) == history["latest_observed_week"],
            "Retained classification weeks do not match the source receipt")
    return history


def verify_history(fit, history, issue, replay, *, as_of=None):
    cutoff = issue.timestamp if as_of is None else as_of
    contract.verify_times(history, issue, replay=replay, available_before=cutoff)
    require(issue.completed(history["cutoff_week"]) and (replay or issue.completed(history["latest_observed_week"])),
            "Observation-history cutoff or source contains an incomplete or future week")
    require(replay or contract.completed_by(issue, history["cutoff_week"], cutoff),
            "Observation-history cutoff was incomplete at the information cutoff")
    return validate_history_artifacts(fit, history, prospective=not replay)


def create_history_receipt(fit, declaration):
    """Bind a responsible source release and canonical assignment to a new receipt."""
    created = contract.iso(contract.now())
    receipt = {**declaration, "schema_version": 1, "record_type": "observation_history",
               "product_classification": CLASSIFICATION, "available_at_utc": created,
               "created_at_utc": created}
    instances.monday(receipt["cutoff_week"])
    return validate_history_artifacts(fit, receipt)


def assess(args, issue, replay, *, as_of=None):
    cutoff = issue.timestamp if as_of is None else as_of
    config, fit, identity = active_model(args.atlas_config)
    issue_inputs = config["issue_inputs"]
    environmental_root = issue_inputs["environmental_root"]
    legacy, legacy_bundle = p6.prepare(fit, issue.label, issue_inputs["receipts_root"], environmental_root, replay)
    legacy_predictions = None
    if legacy_bundle is not None:
        features, nodes, support_paths = legacy_bundle
        legacy_predictions = {**legacy, "target_weeks": legacy["target_weeks"][:len(HORIZONS)],
                              "forecast_horizons_available": list(HORIZONS)}
        legacy_bundle = (features[:len(HORIZONS)], nodes, support_paths)
    report = {"model": identity, "legacy_readiness": legacy, "blockers": [],
              "experimental_age_four": "DISABLED_PENDING_SEPARATE_REVIEW",
              "scientific_monitoring_warnings": ["PARTIAL_UNCERTAINTY", "MONITOR_MEXICO_EXTRAPOLATIVE_SUPPORT"]}
    try:
        require(issue.completed(fit.data["fit_end_week"]), "Active fit training ends after the last completed week")
        require(replay or contract.completed_by(issue, fit.data["fit_end_week"], cutoff),
                "Active fit training was incomplete at the information cutoff")
        accepted_at = fit.data["accepted_at_utc"]
        require(replay or instances.timestamp(accepted_at) < cutoff,
                "Active fitted instance was not accepted before the information cutoff")
        report["model_accepted_at_utc"] = accepted_at
        env_id, environmental = contract.select_environment(args.root / "receipts" / "environment", issue,
                                                             replay=replay, available_before=cutoff)
        reference = environmental["week"]
        report.update({"environment_receipt": env_id, "environment_reference_week": reference,
                       "environment_age": issue.age(reference),
                       "environment_available_at_utc": environmental["available_at_utc"],
                       "environment_extrapolation": [issue.extrapolation(reference, h) for h in HORIZONS]})
        contract.eligible(issue, reference)
        history_path = args.history.resolve()
        require(history_path.is_relative_to((args.root / "receipts" / "history").resolve()),
                "Observation history must use the controlled receipt directory")
        require(history_path.is_file(), "Observation-history receipt is missing", missing=True)
        history_id = contract.record(history_path)
        history = verify_history(fit, contract.read(history_path), issue, replay, as_of=cutoff)
        entries = verify_environment(fit, environmental, environmental_root, issue, replay, as_of=cutoff)
        receipt = {"schema_version": 1, "issue_week": issue.label, "environment": entries,
                   "observation_history": history, "replay_only": replay}
        report.update({"history_receipt": history_id, "observation_cutoff": history["cutoff_week"],
                       "observation_history_age_weeks": issue.age(history["cutoff_week"]),
                       "observation_available_at_utc": history["available_at_utc"],
                       "observation_source_available_at_utc": history["source_available_at_utc"]})
        shadow, bundle = p6.prepare(fit, issue.label, issue_inputs["receipts_root"], environmental_root,
                                    replay, reference=reference, horizons=HORIZONS, verified_receipt=receipt)
        report["shadow_readiness"] = shadow
        if bundle is None:
            missing = any(x["code"] == "MISSING_E0_PRODUCTS" for x in shadow["blockers"])
            raise contract.ShadowBlock("Shadow predictor construction failed", missing=missing)
        if legacy_bundle is not None:
            legacy_path = Path(issue_inputs["receipts_root"]) / f"{issue.label}.json"
            legacy_receipt = instances.read(legacy_path)
            old = legacy_receipt["observation_history"]
            old_classification = instances.verified(old["classification"], legacy_path.parent, "legacy history")
            time_eligible = replay or (contract.completed_by(issue, issue.last_completed, cutoff)
                                       and all(contract.utc(product["available_at_utc"]) <= cutoff
                                               for product in legacy_receipt["environment"].values()))
            paired = (time_eligible and instances.sha(old_classification) == history["classification"]["sha256"]
                      and old["cutoff_week"] == history["cutoff_week"]
                      and contract.utc(old["available_at_utc"]) == contract.utc(history["available_at_utc"])
                      and np.array_equal(legacy_bundle[0][:, :, 12:], bundle[0][:, :, 12:]))
            if not paired:
                report["legacy_pair_blocker"] = ("LEGACY_HISTORY_IDENTITY_DIFFERS" if time_eligible
                                                 else "LEGACY_ENVIRONMENT_UNAVAILABLE_AT_ACTUAL_CUTOFF")
                legacy_bundle = None
            else:
                report["legacy_paired_readiness"] = legacy_predictions
        report["predictor_sha256"] = hashlib.sha256(bundle[0].tobytes()).hexdigest()
        if legacy_bundle is not None:
            report["legacy_predictor_sha256"] = hashlib.sha256(legacy_bundle[0].tobytes()).hexdigest()
            report["legacy_environment_receipt_sha256"] = legacy["input_receipt_sha256"]
        report["eligible_horizons"] = list(HORIZONS)
    except KNOWN_ERRORS as exc:
        report["blockers"].append(str(exc))
        report["status"] = getattr(exc, "status", "DYNAMIC_SHADOW_BLOCKED_PROVENANCE")
        return report, fit, None, None
    return report, fit, bundle, legacy_bundle


def write_predictions(root, args, issue, fit, report, bundle, *, replay, legacy=False):
    proxy_id = "E0_LAST_AVAILABLE" if legacy else PROXY
    predictions, thresholds = p6.predict(fit, report, bundle, proxy_id=proxy_id)
    run_id = f"{issue.label}-{root.parent.parent.name}-{root.name}"
    predictions = production.add_metadata(predictions, run_id, [], "replay" if replay else "shadow")
    production.validate_fitted_output(predictions, issue.label, run_id, fit.data["instance_id"],
                                      fit.data["model"]["sha256"], replay, horizons=HORIZONS, proxy_id=proxy_id)
    predictions["product_classification"] = CLASSIFICATION
    predictions["issue_timestamp_utc"] = contract.iso(issue.timestamp)
    predictions["environment_reference_week"] = args.legacy_reference if legacy else args.shadow_reference
    predictions["environment_age"] = predictions["environment_reference_week"].map(issue.age)
    predictions["environment_extrapolation"] = predictions["environment_age"] + predictions["horizon"]
    predictions["interval_uncertainty"] = "FITTED_HURDLE_PREDICTIVE_DISTRIBUTION"
    path = root / ("paired_legacy_shadow.parquet" if legacy else "shadow_forecast.parquet")
    production.write_parquet(path, predictions)
    require(pd.read_parquet(path).equals(predictions), "Written shadow predictions do not match validated outputs")
    return {"artifact": contract.record(path), "rows": len(predictions), "run_id": run_id,
            "support_thresholds": thresholds,
            "support_class_counts": predictions["support_class"].value_counts().to_dict()}


def execute(args):
    issue = IssueTime(args.issue_week)
    replay = args.action == "replay"
    registry = args.root / "registry" / ("historical_replay" if replay else "prospective") / issue.label
    with contract.exclusive(registry / ".issue.lock"):
        return execute_locked(args, issue, replay, registry)


def execute_locked(args, issue, replay, registry):
    identity = {"issue_week": issue.label, "issue_timestamp_utc": contract.iso(issue.timestamp),
                "nominal_issue_timestamp_utc": contract.iso(issue.timestamp),
                "product_classification": CLASSIFICATION, "proxy_id": PROXY}
    first_target = IssueTime(issue.target(HORIZONS[0])).timestamp
    action_started = contract.now()
    cutoff = contract.information_cutoff(issue, action_started)
    action_stamp = action_started.strftime("%Y%m%dT%H%M%S%fZ")
    attempt = registry / "attempts" / f"{args.action}-{action_stamp}.json"
    report = {"blockers": []}
    try:
        if not replay:
            require(args.atlas_config.resolve() == ATLAS_SELECTOR.resolve(),
                    "Prospective shadow inference requires the active Atlas selector")
            require(not (registry / "registered.json").exists(), "Prospective issue is already registered")
            checkout = production.REPOSITORY_ROOT
            clean = subprocess.run(["git", "-C", str(checkout), "status", "--porcelain", "--untracked-files=no"],
                                   capture_output=True, text=True, check=True)
            require(not clean.stdout, "Prospective inference requires a clean tracked checkout")
        if replay:
            require(action_started >= issue.timestamp, "Nominal issue has not occurred; historical replay is ineligible")
        elif args.action == "plan":
            require(action_started < issue.timestamp, "Prospective commitment must be created before the nominal issue")
        else:
            require(action_started < first_target, "First target has started; use historical replay")
        report, fit, bundle, legacy_bundle = assess(args, issue, replay, as_of=cutoff)
        if not report["blockers"]:
            require(replay or report["model"].get("code_git_sha", "unknown") != "unknown",
                    "Prospective inference requires a verifiable Git commit")
            inputs = {key: report[key] for key in ("model", "environment_receipt", "history_receipt",
                                                   "predictor_sha256", "eligible_horizons")}
            legacy_inputs = {key: report[key] for key in ("legacy_environment_receipt_sha256",
                                                          "legacy_predictor_sha256") if key in report}
            if args.action == "plan":
                committed_at = contract.now()
                require(committed_at < issue.timestamp, "Preflight finished after the issue boundary")
                commitment = {**identity, "inputs": inputs, "legacy_inputs": legacy_inputs,
                              "input_information_cutoff_utc": contract.iso(cutoff),
                              "committed_at_utc": contract.iso(committed_at)}
                prior_sha = getattr(args, "prior_commitment_sha256", None)
                if prior_sha is not None:
                    prior = latest_commitment(registry)
                    previous = contract.read(prior)
                    expected = {**previous["inputs"], "model": {**previous["inputs"]["model"],
                                "code_git_sha": inputs["model"]["code_git_sha"]}}
                    require(contract.sha(prior) == prior_sha and expected == inputs
                            and previous["legacy_inputs"] == legacy_inputs,
                            "Successor commitment changes a previously committed input identity")
                    commitment["prior_commitment"] = contract.record(prior)
                contract.write_once(registry / "commitments" / f"{action_stamp}.json", commitment,
                                    before=issue.timestamp)
                report["status"] = "PREFLIGHT_COMMITTED"
            else:
                if not replay:
                    commitment_path = latest_commitment(registry)
                    commitment = contract.read(commitment_path)
                    expected_sha = getattr(args, "expected_commitment_sha256", None)
                    require(expected_sha is None or contract.sha(commitment_path) == expected_sha,
                            "Current commitment differs from the specified checksum")
                    require(all(commitment.get(k) == v for k, v in identity.items())
                            and contract.utc(commitment["committed_at_utc"]) < issue.timestamp
                            and contract.utc(commitment["committed_at_utc"]) < action_started
                            and commitment["inputs"] == inputs,
                            "Forecast inputs or code differ from the prior commitment")
                    report["input_commitment"] = contract.record(commitment_path)
                    report["input_information_cutoff_utc"] = contract.iso(cutoff)
                    if not legacy_inputs or commitment["legacy_inputs"] != legacy_inputs:
                        if legacy_inputs:
                            report["legacy_pair_blocker"] = "LEGACY_RECEIPT_OR_PREDICTORS_NOT_COMMITTED"
                        legacy_bundle = None
                run = args.root / "runs" / ("historical_replay" if replay else "prospective") / issue.label
                run = run / action_stamp
                run.mkdir(parents=True, exist_ok=False)
                args.legacy_reference = issue.last_completed
                args.shadow_reference = report["environment_reference_week"]
                report["predictions"] = write_predictions(run, args, issue, fit, report["shadow_readiness"],
                                                          bundle, replay=replay)
                if legacy_bundle is not None:
                    report["paired_legacy"] = write_predictions(run, args, issue, fit, report["legacy_paired_readiness"],
                                                               legacy_bundle, replay=replay, legacy=True)
                finished_at = contract.now()
                require(action_started <= finished_at, "Forecast completion precedes generation start")
                require(replay or finished_at < first_target, "Inference completed after the first target started")
                report["forecast_completed_at_utc"] = contract.iso(finished_at)
                report["forecast_generation_started_at_utc"] = contract.iso(action_started)
                report["generation_before_nominal_issue"] = action_started < issue.timestamp
                report["lead_hours_at_forecast_completion"] = contract.lead_hours(issue, finished_at)
                report["status"] = "HISTORICAL_REPLAY_COMPLETE" if replay else "DYNAMIC_SHADOW_FORECAST_REGISTERED"
                report["outcome_evaluation_status"] = ("HISTORICAL_REPLAY" if replay else
                                                       "DYNAMIC_SHADOW_MONITORING_PENDING_OUTCOMES")
                report["outcome_maturity_status"] = "UNCERTIFIED"
                manifest = run / "shadow_manifest.json"
                run_id = report["predictions"]["run_id"]
                contract.write_once(manifest, {**identity, **report, "run_id": run_id, "historical_replay": replay})
                report["run_manifest"] = contract.record(manifest)
                registered_at = contract.now()
                require(finished_at <= registered_at, "Registration precedes forecast completion")
                require(replay or registered_at < first_target, "First target started before registration")
                report["registered_at_utc"] = contract.iso(registered_at)
                report["lead_hours_at_registration"] = contract.lead_hours(issue, registered_at)
                report["hours_before_nominal_issue_at_registration"] = (
                    issue.timestamp - registered_at).total_seconds() / 3600
                contract.write_once(registry / (f"replay-{action_stamp}.json" if replay else "registered.json"),
                                    {**identity, **report}, before=None if replay else first_target)
    except KNOWN_ERRORS as exc:
        report["status"] = getattr(exc, "status", "DYNAMIC_SHADOW_BLOCKED_PROVENANCE")
        report["blockers"].append(str(exc))
    result = {**identity, **report, "attempted_at_utc": action_stamp, "action": args.action}
    contract.write_once(attempt, result)
    print(f'{issue.label} {report["status"]} {attempt}')
    return 2 if report["blockers"] else 0


def latest_commitment(registry):
    commitments = sorted((registry / "commitments").glob("*.json"))
    require(bool(commitments), "No immutable pre-issue commitment exists")
    return commitments[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "issue", "replay", "environment-receipt", "history-receipt"))
    parser.add_argument("--issue-week")
    parser.add_argument("--atlas-config", type=Path, required=True)
    parser.add_argument("--history", type=Path)
    parser.add_argument("--history-declaration", type=Path)
    parser.add_argument("--root", type=Path, default=ATLAS_SHADOW)
    parser.add_argument("--portfolio", type=Path)
    parser.add_argument("--prior-commitment-sha256")
    parser.add_argument("--expected-commitment-sha256")
    args = parser.parse_args()
    require(args.prior_commitment_sha256 is None or args.action == "plan",
            "The prior commitment checksum is used only for plan")
    require(args.expected_commitment_sha256 is None or args.action == "issue",
            "The expected commitment checksum is used only for issue")
    root = args.root.resolve()
    namespace = ATLAS_SHADOW.resolve()
    require(root == namespace or root.is_relative_to(namespace / "fixtures"),
            "Shadow products must use the dedicated Atlas namespace")
    if args.action == "history-receipt":
        require(args.history_declaration, "A source and assignment declaration is required")
        _, fit, _ = active_model(args.atlas_config)
        receipt = create_history_receipt(fit, contract.read(args.history_declaration))
        digest = instances.payload_sha(receipt)
        path = root / "receipts" / "history" / f"{digest}.json"
        contract.write_once(path, receipt)
        print(path)
        return 0
    require(args.issue_week, "An ISO week is required")
    if args.action == "environment-receipt":
        config, fit, _ = active_model(args.atlas_config)
        receipt = environment_receipt(fit, args.issue_week, Path(config["issue_inputs"]["environmental_root"]),
                                      args.portfolio)
        digest = instances.payload_sha(receipt)
        path = root / "receipts" / "environment" / f"{args.issue_week}-{digest}.json"
        contract.write_once(path, receipt)
        print(path)
        return 0
    require(args.history is not None, "An observation-history receipt path is required")
    require(root == namespace or args.action == "replay", "Fixture runs must use replay mode")
    return execute(args)


if __name__ == "__main__":
    raise SystemExit(main())
