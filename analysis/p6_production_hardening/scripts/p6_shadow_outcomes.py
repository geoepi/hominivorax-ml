"""Append successive outcome vintages to registered P6 shadow forecasts."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import p6_shadow_contract as contract
from p6_shadow import ATLAS_SHADOW, p6, production, require
from build_a3_front_features import _source_counts

KEYS = ["target_week", "horizon", "model_node_id"]


def link(predictions, classified, through):
    weeks = sorted(predictions["target_week"].unique(), key=contract.monday)
    eligible = [week for week in weeks if contract.monday(week) <= contract.monday(through)]
    result = predictions.loc[predictions["target_week"].isin(eligible)].copy()
    require(bool(eligible) and not result[KEYS].duplicated().any(), "No eligible unique forecast targets")
    week_index = {week: i for i, week in enumerate(eligible)}
    counts = _source_counts(classified, week_index, p6.NODE_COUNT)
    result["reported_count"] = counts[result["target_week"].map(week_index), result["model_node_id"]]
    return result


def archive(registration, vintage_path):
    registration = registration.resolve()
    require(registration.is_relative_to(ATLAS_SHADOW / "registry" / "prospective")
            and registration.name == "registered.json", "A registered prospective issue is required")
    forecast = contract.read(registration)
    require(forecast["status"] == "DYNAMIC_SHADOW_FORECAST_REGISTERED"
            and forecast["product_classification"] == contract.CLASSIFICATION,
            "Forecast registry identity differs")
    manifest_path = contract.checked_file(forecast["run_manifest"])
    manifest = contract.read(manifest_path)
    root = ATLAS_SHADOW / "outcome_vintages" / manifest["run_id"]
    with contract.exclusive(root / ".vintage.lock"):
        return append_vintage(manifest, forecast, vintage_path, root)


def append_vintage(manifest, forecast, vintage_path, root):
    artifact = contract.checked_file(manifest["predictions"]["artifact"])
    prediction = pd.read_parquet(artifact)
    vintage = contract.read(vintage_path)
    require(vintage["schema_version"] == 1 and vintage["record_type"] == "outcome_vintage"
            and vintage["coverage_rule"] == "EXPLICIT_REPORTING_THROUGH_WEEK",
            "Outcome vintage does not establish its reporting scope")
    available = contract.utc(vintage["available_at_utc"])
    vintage_week = contract.IssueTime(contract.IssueTime(vintage["reporting_through_week"]).target(1))
    require(vintage_week.timestamp <= available <= contract.now(), "Outcome availability is outside reporting scope")
    release = contract.read(contract.checked_file(vintage["source_release_receipt"]))
    require(release["source"] == vintage["source"] and contract.utc(release["available_at_utc"]) == available,
            "Outcome release does not identify this vintage")
    contract.checked_file(vintage["source"])
    assignment = contract.read(contract.checked_file(vintage["canonical_assignment"]))
    history = contract.read(contract.checked_file(manifest["history_receipt"]))
    history_assignment = contract.read(contract.checked_file(history["canonical_assignment"]))
    require(vintage["canonical_nodes_sha256"] == history["canonical_nodes_sha256"] ==
            assignment["canonical_nodes_sha256"]
            and history_assignment["canonical_mask_sha256"] == assignment["canonical_mask_sha256"]
            and assignment["classification"] == vintage["classification"] and assignment["source"] == vintage["source"],
            "Outcome classification is not bound to the same canonical nodes")
    classified = pd.read_parquet(contract.checked_file(vintage["classification"]))
    matched = link(prediction, classified, vintage["reporting_through_week"])
    matched["run_id"] = manifest["run_id"]
    matched["outcome_source_sha256"] = vintage["source"]["sha256"]
    matched["reporting_age_days"] = matched["target_week"].map(
        lambda week: (available - contract.IssueTime(contract.IssueTime(week).target(1)).timestamp).total_seconds() / 86400
    )
    digest = contract.sha(vintage_path)
    previous = []
    for path in root.glob("*/vintage.json"):
        prior = contract.read(path)
        previous.append((contract.utc(prior["source_available_at_utc"]), prior))
    require(all(moment < available for moment, _ in previous), "Duplicate or out-of-order outcome vintage")
    if previous:
        prior = pd.read_parquet(contract.checked_file(max(previous, key=lambda x: x[0])[1]["matched"]))
        # Reporting scopes cannot shrink, so the latest archive carries the
        # first reported count for every target seen in any earlier release.
        require(set(prior["target_week"]) <= set(matched["target_week"]),
                "Outcome reporting scope shrank across vintages")
        matched = matched.merge(prior[KEYS + ["initial_reported_count"]], on=KEYS, how="left", validate="one_to_one")
        matched["initial_reported_count"] = matched["initial_reported_count"].fillna(matched["reported_count"])
        matched = matched.merge(prior[KEYS + ["reported_count"]].rename(
            columns={"reported_count": "previous_reported_count"}), on=KEYS, how="left", validate="one_to_one")
    else:
        matched["initial_reported_count"] = matched["reported_count"]
        matched["previous_reported_count"] = np.nan
    matched["revision_since_previous"] = matched["reported_count"] - matched["previous_reported_count"]
    matched["outcome_maturity_status"] = "UNCERTIFIED"
    revisions = matched["revision_since_previous"].dropna()
    summary = {"rows_compared": int(len(revisions)),
               "observed_unchanged_share": float(revisions.eq(0).mean()) if len(revisions) else None,
               "net_revision": int(revisions.sum()) if len(revisions) else None,
               "absolute_revision": int(revisions.abs().sum()) if len(revisions) else None}
    target = root / digest
    target.mkdir(parents=True, exist_ok=False)
    output = target / "linked_outcomes.parquet"
    production.write_parquet(output, matched)
    contract.write_once(target / "vintage.json", {
        "product_classification": contract.CLASSIFICATION, "run_id": manifest["run_id"],
        "forecast_manifest": forecast["run_manifest"], "source_available_at_utc": contract.iso(available),
        "vintage_receipt": contract.record(vintage_path), "matched": contract.record(output),
        "reporting_stability": summary, "outcome_maturity_status": "UNCERTIFIED",
        "evaluation_status": "DYNAMIC_SHADOW_MONITORING_PENDING_OUTCOMES",
    })
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registration", type=Path, required=True)
    parser.add_argument("--vintage", type=Path, required=True)
    args = parser.parse_args()
    print(archive(args.registration, args.vintage))


if __name__ == "__main__":
    main()
