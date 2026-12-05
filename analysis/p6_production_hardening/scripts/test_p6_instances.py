"""Regression tests for the versioned P6 fitted-instance path."""

from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import p6_instances as instances
import p6_issue as issue
import p6_production as p6


class FittedInstanceTests(unittest.TestCase):
    def setUp(self):
        fullfit = instances.fullfit
        order = fullfit.FEATURE_ORDER
        unscaled = [i for i, key in enumerate(order) if key.endswith(("_imputed", "_available"))
                    or key in fullfit.CALENDAR_FEATURES]
        self.model = {"model_id": fullfit.MODEL_ID, "predictor_order": order.copy(), "predictor_count": 34,
                      "transformations": fullfit.TRANSFORMATIONS.copy(), "theta_fixed": True, "theta": fullfit.FIXED_THETA,
                      "penalty": fullfit.PENALTY, "objective": "exact_joint_hurdle_nll",
                      "fit_start_week": "2025-W01", "fit_end_week": "2026-W46", "fit_week_count": 98,
                      "training_rows": 983626, "status": "completed_full_fit",
                      "fit_info": {"occurrence_success": True, "count_success": True},
                      "occurrence_coefficients": [0.0] * 35, "count_coefficients": [0.0] * 35,
                      "scaling": {"feature_names": order.copy(), "training_mean": [0.0] * 34, "training_sd": [1.0] * 34,
                                  "unscaled_feature_indices": unscaled,
                                  "scaled_feature_indices": [i for i in range(34) if i not in unscaled]}}
        self.spec = {"architecture": "STRUCTURED_A3", "fit_start_week": "2025-W01", "fit_end_week": "2026-W46",
                     "scaling_sha256": instances.payload_sha(self.model["scaling"])}

    def test_science_and_scaling(self):
        instances.validate_model(self.spec, self.model)
        self.model["scaling"]["training_sd"][0] = 7
        with self.assertRaisesRegex(instances.CompatibilityError, "scaling"):
            instances.validate_model(self.spec, self.model)

    def test_architecture_and_order_fail_independently(self):
        with self.assertRaisesRegex(instances.CompatibilityError, "architecture"):
            instances.validate_model({**self.spec, "architecture": "other"}, self.model)
        self.model["predictor_order"].reverse()
        with self.assertRaisesRegex(instances.CompatibilityError, "schema"):
            instances.validate_model(self.spec, self.model)

    def test_legacy_w16_config_remains_valid(self):
        data, _ = p6.load_config(instances.ROOT / "config/p6_production_config.json")
        self.assertNotIn("fitted_instance", data)
        self.assertEqual(data["scientific_model"]["artifact_sha256"], p6.MODEL_SHA256)

    def test_corrupt_input_or_support_files_fail(self):
        with TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            path = base / "artifact"
            path.write_bytes(b"valid")
            record = instances.record(path)
            self.assertEqual(instances.verified(record, base, "test"), path.resolve())
            path.write_bytes(b"corrupt")
            with self.assertRaisesRegex(instances.CompatibilityError, "checksum"):
                instances.verified(record, base, "test")
            artifacts = {key: record for key in ("standardized.npy", "leave_one_out.npy", "ranges.parquet")}
            with self.assertRaisesRegex(instances.CompatibilityError, "P4"):
                issue.validate_support(SimpleNamespace(support={"artifacts": artifacts}, support_root=base))

    def test_unaccepted_manifest_fails(self):
        with TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "instance.json"
            path.write_text(json.dumps({"schema_version": 1, "acceptance_status": "REVIEW"}))
            with self.assertRaisesRegex(instances.CompatibilityError, "not been accepted"):
                instances.load_instance(path)

    def test_output_expected_identity_and_no_model_fallback(self):
        issue_week = "2026-W50"
        start = instances.monday(issue_week)
        targets = [issue.week(start + timedelta(weeks=h)) for h in (1, 2, 3)]
        frame = pd.DataFrame({name: np.repeat(0, 30111) for name in p6.OUTPUT_COLUMNS})
        frame = frame.assign(issue_week=issue_week, production_run_id="run",
                             target_week=np.repeat(targets, 10037), model_node_id=np.tile(np.arange(10037), 3),
                             horizon=np.repeat([1, 2, 3], 10037), model_id="w46", model_sha256="sha",
                             p_occurrence=0.2, conditional_count_mean=2, expected_count=0.4, full_q975=4,
                             proxy_id="E0_LAST_AVAILABLE", support_class="SUPPORTED",
                             model_uncertainty_status="NOT_COMPUTED_OPERATIONALLY",
                             p_boot_sd=np.nan, expected_boot_sd=np.nan, warning_flags="PARTIAL_UNCERTAINTY")
        p6.validate_fitted_output(frame, issue_week, "run", "w46", "sha", False)
        with self.assertRaisesRegex(p6.P6Error, "identity"):
            p6.validate_fitted_output(frame, issue_week, "run", "w29", "sha", False)
        frame["expected_count"] = 0.1
        with self.assertRaisesRegex(p6.P6Error, "expected-count"):
            p6.validate_fitted_output(frame, issue_week, "run", "w46", "sha", False)


class IssueReadinessTests(unittest.TestCase):
    def fit(self):
        return SimpleNamespace(data={"instance_id": "STRUCTURED_A3_2026W46", "model": {"sha256": "new"},
                                     "uncertainty": {"parameter": "NOT_COMPUTED_OPERATIONALLY"},
                                     "accepted_at_utc": "2026-12-01T00:00:00Z"})

    @patch.object(issue, "validate_support", return_value={})
    def test_missing_e0_keeps_selected_instance(self, _):
        with TemporaryDirectory() as tmpdir:
            result, bundle = issue.prepare(self.fit(), "2026-W50", tmpdir, tmpdir, False)
        self.assertEqual(result["selected_instance"], "STRUCTURED_A3_2026W46")
        self.assertEqual(result["required_environment_weeks"], ["2026-W49"])
        self.assertEqual(result["missing_environment_products"], issue.ENV_NAMES)
        self.assertEqual(result["forecast_horizons_available"], [])
        self.assertIn("MISSING_E0_PRODUCTS", [item["code"] for item in result["blockers"]])
        self.assertIsNone(bundle)

    @patch.object(issue, "validate_support", return_value={})
    @patch.object(issue, "issue_inventory", return_value=dict.fromkeys(issue.ENV_NAMES, True))
    def test_future_history_cutoff_is_blocked_before_reading(self, *_):
        with TemporaryDirectory() as tmpdir:
            Path(tmpdir, "2026-W50.json").write_text(json.dumps({
                "schema_version": 1, "issue_week": "2026-W50", "environment": dict.fromkeys(issue.ENV_NAMES, {}),
                "observation_history": {"cutoff_week": "2026-W51"}}))
            result, bundle = issue.prepare(self.fit(), "2026-W50", tmpdir, tmpdir, False)
        self.assertIsNone(bundle)
        self.assertIn("cutoff is after issue", result["blockers"][0]["message"])

    def test_calendar_extension_and_distinct_three_week_average(self):
        result = issue.future_calendar("2026-W53", [0, 1], ["2027-W01"])
        np.testing.assert_allclose(result, [[np.sin(2 * np.pi / 52.1775), np.cos(2 * np.pi / 52.1775)]])
        np.testing.assert_equal(issue.environment_proxy([np.array([1.]), np.array([3.]), np.array([8.])],
                                                       "E1_TRAILING3_MEAN"), [4.0])
        with self.assertRaisesRegex(instances.CompatibilityError, "T-1"):
            issue.environment_proxy([], "E0_LAST_AVAILABLE")


if __name__ == "__main__":
    unittest.main()
