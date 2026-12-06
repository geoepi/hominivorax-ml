"""Synthetic regressions at the shared P6 shadow and production interfaces."""

from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd

import p6_issue as p6
import p6_production as production
import p6_shadow as shadow_runner
import p6_shadow_contract as contract
from p6_shadow_outcomes import link


class ShadowIntegrationTests(TestCase):
    def test_portfolio_schema_and_common_complete_week(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "data" / "production"
            manifest = {
                "status": "success", "profile": "production", "output_root": directory,
                "product_ids": list(p6.ENV_NAMES), "portfolio_inventory_start": "2022-01-01",
                "portfolio_inventory_end": "2026-11-22", "source_git_commit": "abc",
                "installed_git_commit": "abc",
            }
            self.assertEqual(shadow_runner.portfolio_identity(manifest, root, "2026-W47"), "abc")
            with self.assertRaises(contract.ShadowBlock):
                shadow_runner.portfolio_identity(manifest, root, "2026-W48")
            with self.assertRaises(contract.ShadowBlock):
                shadow_runner.portfolio_identity({**manifest, "product_ids": []}, root, "2026-W47")

    def test_prospective_commitment_and_late_issue_block(self):
        timing = contract.IssueTime("2026-W50")
        fit = SimpleNamespace()
        report = {"model": {"model_id": "fixture", "code_git_sha": "fixture-commit"}, "environment_receipt": {"sha256": "env"},
                  "history_receipt": {"sha256": "obs"}, "predictor_sha256": "pred",
                  "eligible_horizons": [1, 2], "blockers": [], "environment_reference_week": "2026-W47",
                  "shadow_readiness": {}}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            selector = root / "active.yaml"
            args = SimpleNamespace(root=root, issue_week=timing.label, action="plan", atlas_config=selector)
            registry = root / "registry"
            with patch.object(shadow_runner, "ATLAS_SELECTOR", selector), patch.object(
                shadow_runner.subprocess, "run", return_value=SimpleNamespace(stdout="")
            ), patch.object(
                shadow_runner, "assess", side_effect=lambda *args, **kwargs: (dict(report, blockers=[]), fit, (), None)
            ), patch.object(shadow_runner, "write_predictions", return_value={"run_id": "fixture-run"}) as predict:
                with patch.object(contract, "now", return_value=timing.timestamp - timedelta(hours=2)):
                    self.assertEqual(shadow_runner.execute_locked(args, timing, False, registry), 0)
                    self.assertFalse(predict.called)
                prior = shadow_runner.latest_commitment(registry)
                args.prior_commitment_sha256 = contract.sha(prior)
                report["model"] = {**report["model"], "code_git_sha": "successor-commit"}
                with patch.object(contract, "now", return_value=timing.timestamp - timedelta(hours=1, minutes=1)):
                    self.assertEqual(shadow_runner.execute_locked(args, timing, False, registry), 0)
                successor = shadow_runner.latest_commitment(registry)
                self.assertEqual(contract.read(successor)["prior_commitment"], contract.record(prior))
                args.expected_commitment_sha256 = contract.sha(successor)
                args.action = "issue"
                with patch.object(contract, "now", return_value=timing.timestamp + timedelta(weeks=1)):
                    self.assertEqual(shadow_runner.execute_locked(args, timing, False, registry), 2)
                    self.assertFalse(predict.called)
                with patch.object(contract, "now", return_value=timing.timestamp - timedelta(hours=1)):
                    self.assertEqual(shadow_runner.execute_locked(args, timing, False, registry), 0)
                    self.assertTrue(predict.called)
                with patch.object(contract, "now", return_value=timing.timestamp + timedelta(seconds=2)):
                    self.assertEqual(shadow_runner.execute_locked(args, timing, False, registry), 2)
            registered = contract.read(registry / "registered.json")
            self.assertEqual(registered["product_classification"], contract.CLASSIFICATION)
            self.assertEqual(registered["status"], "DYNAMIC_SHADOW_FORECAST_REGISTERED")
            self.assertTrue(registered["generation_before_nominal_issue"])
            self.assertEqual(registered["nominal_issue_timestamp_utc"], "2026-12-07T00:00:00Z")
            self.assertEqual(registered["forecast_generation_started_at_utc"], "2026-12-06T23:00:00Z")
            self.assertEqual(registered["registered_at_utc"], "2026-12-06T23:00:00Z")
            self.assertEqual(registered["hours_before_nominal_issue_at_registration"], 1)
            self.assertEqual(registered["lead_hours_at_registration"], {"2026-W51": 169, "2026-W52": 337})
            self.assertEqual(len(list((registry / "attempts").glob("*.json"))), 5)

    def test_output_contract_rejects_shadow_in_production(self):
        nodes = np.arange(p6.NODE_COUNT)
        frame = pd.DataFrame({
            "canonical_node_id": np.tile(nodes, 2), "model_node_id": np.tile(nodes, 2),
            "issue_week": "2026-W50", "target_week": np.repeat(["2026-W51", "2026-W52"], len(nodes)),
            "horizon": np.repeat([1, 2], len(nodes)), "p_occurrence": 0.2, "conditional_count_mean": 2.0,
            "expected_count": 0.4, "full_q025": 0, "full_q975": 3, "novelty_knn_distance": 0.5,
            "support_class": "SUPPORTED", "p_boot_sd": np.nan, "expected_boot_sd": np.nan,
            "model_uncertainty_status": "NOT_COMPUTED_OPERATIONALLY", "model_id": "fixture",
            "model_sha256": "fixture-sha", "proxy_id": contract.PROXY, "warning_flags": "PARTIAL_UNCERTAINTY",
        })
        frame = production.add_metadata(frame, "fixture-run", [], "replay")
        args = (frame, "2026-W50", "fixture-run", "fixture", "fixture-sha", True)
        production.validate_fitted_output(*args, horizons=(1, 2), proxy_id=contract.PROXY)
        with self.assertRaises(production.P6Error):
            production.validate_fitted_output(*args)
        frame.loc[0, "expected_count"] = 0.5
        with self.assertRaises(production.P6Error):
            production.validate_fitted_output(*args, horizons=(1, 2), proxy_id=contract.PROXY)

    def test_incomplete_reference_and_history_leave_production_defaults_in_force(self):
        fit = SimpleNamespace(data={"instance_id": "fixture", "model": {"sha256": "identity"},
                                    "uncertainty": {}, "accepted_at_utc": "2026-11-16T00:00:00Z"})
        with TemporaryDirectory() as directory, patch.object(p6, "validate_support", return_value={}):
            root = Path(directory)
            report, bundle = p6.prepare(fit, "2026-W50", root, root, False)
            shadow, shadow_bundle = p6.prepare(fit, "2026-W50", root, root, False,
                                               reference="2026-W47", horizons=(1, 2))
        self.assertIsNone(bundle)
        self.assertIsNone(shadow_bundle)
        self.assertEqual(report["required_environment_weeks"], ["2026-W49"])
        self.assertEqual(report["target_weeks"], ["2026-W51", "2026-W52", "2026-W53"])
        self.assertEqual(shadow["required_environment_weeks"], ["2026-W47"])
        self.assertEqual(shadow["target_weeks"], ["2026-W51", "2026-W52"])
        self.assertEqual(len(shadow["missing_environment_products"]), 12)

    def test_outcomes_link_only_declared_reporting_scope_and_canonical_nodes(self):
        forecasts = pd.DataFrame({"target_week": ["2026-W51", "2026-W51", "2026-W52"],
                                  "horizon": [1, 1, 2], "model_node_id": [0, 1, 0]})
        observations = pd.DataFrame({"iso_week": ["2026-W51", "2026-W51", "2026-W51", "2026-W52"],
                                     "model_node_id": [0, 0, 1, 0],
                                     "revised_domain_membership": [True, True, False, True]})
        matched = link(forecasts, observations, "2026-W51")
        self.assertEqual(matched["reported_count"].tolist(), [2, 0])
        self.assertEqual(len(forecasts), 3)
        self.assertEqual(link(forecasts, observations, "2026-W52")["reported_count"].tolist(), [2, 0, 1])
        with self.assertRaises(contract.ShadowBlock):
            link(pd.concat([forecasts, forecasts]), observations, "2026-W51")
