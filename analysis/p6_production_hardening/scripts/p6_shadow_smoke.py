"""Run the isolated W46 historical-replay and legacy parity fixtures on Atlas."""

import argparse
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pandas as pd

import p6_shadow as shadow
import p6_shadow_contract as contract


def run(fixture_root, selector, stage, source, portfolio):
    config, fit, identity = shadow.active_model(selector)
    shadow.require(identity["model_id"] == "STRUCTURED_A3_2026W46", "Fixture requires the W46 fit")
    fixture_root.mkdir(parents=True, exist_ok=False)
    receipt = shadow.environment_receipt(fit, "2026-W46", Path(config["issue_inputs"]["environmental_root"]), portfolio)
    contract.write_once(fixture_root / "receipts" / "environment" / "2026-W46.json", receipt)
    archived_path = stage / "replay-receipts" / "2026-W47.json"
    archived = contract.read(archived_path)["observation_history"]
    classified = shadow.instances.verified(archived["classification"], archived_path.parent, "archive classification")
    source_record = contract.record(source)
    classification = contract.record(classified)
    latest_week = max(pd.read_parquet(classified, columns=["iso_week"])["iso_week"].dropna().unique(),
                      key=contract.monday)
    assignment = fixture_root / "fixture-assignment.json"
    duplicate_disposition = "ARCHIVED_W46_EXACT_DUPLICATE_CORRECTION_FIXTURE"
    contract.write_once(assignment, {
        "evidence_class": "HISTORICAL_COMPATIBILITY_FIXTURE",
        "source": source_record, "classification": classification,
        "canonical_nodes_sha256": archived["canonical_nodes_sha256"], "duplicate_disposition": duplicate_disposition,
        "canonical_mask_sha256": fit.data["canonical_mask"]["sha256"],
        "archived_issue_receipt": contract.record(archived_path),
    })
    release = fixture_root / "fixture-observed-vintage.json"
    verified_now = contract.iso(contract.now())
    contract.write_once(release, {"evidence_class": "HISTORICAL_COMPATIBILITY_FIXTURE",
                                  "source": source_record, "available_at_utc": verified_now})
    history = shadow.create_history_receipt(fit, {
        "source": source_record, "source_release_receipt": contract.record(release),
        "source_available_at_utc": verified_now, "canonical_assignment": contract.record(assignment),
        "classification": classification, "canonical_nodes_sha256": archived["canonical_nodes_sha256"],
        "cutoff_week": archived["cutoff_week"], "latest_observed_week": latest_week,
        "duplicate_disposition": duplicate_disposition,
        "reporting_limitations": "Historical compatibility fixture using revised-vintage observations",
    })
    history_path = fixture_root / "receipts" / "history" / "replay.json"
    contract.write_once(history_path, history)
    args = SimpleNamespace(action="replay", root=fixture_root, issue_week="2026-W49", history=history_path,
                           atlas_config=selector)
    shadow.require(shadow.execute(args) == 0, "Historical shadow pipeline failed")
    runner = Path(shadow.production.__file__)
    legacy_output = fixture_root / "legacy-regression"
    legacy_config = stage / "p6-replay.json"
    subprocess.run([sys.executable, "-B", str(runner), "--mode", "replay", "--config", str(legacy_config),
                    "--issue-week", "2026-W47", "--run-id", "w46-w47-compatibility",
                    "--output-root", str(legacy_output)], check=True)
    archived_predictions = pd.read_parquet(stage / "w47-replay" / "predictions.parquet")
    legacy_predictions = pd.read_parquet(legacy_output / "predictions.parquet")
    pd.testing.assert_frame_equal(archived_predictions, legacy_predictions, check_exact=True)
    print(f"Historical shadow fixture passed. Legacy replay matched all {len(legacy_predictions)} rows exactly.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-root", type=Path, required=True)
    parser.add_argument("--selector", type=Path, default=shadow.ATLAS_SELECTOR)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--portfolio", type=Path, required=True)
    args = parser.parse_args()
    root = args.fixture_root.resolve()
    shadow.require(root.is_relative_to(shadow.ATLAS_SHADOW / "fixtures"), "Use a fresh Atlas fixture root")
    run(root, args.selector, args.stage, args.source, args.portfolio)


if __name__ == "__main__":
    main()
