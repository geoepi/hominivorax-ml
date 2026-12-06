"""Synthetic regressions at the shared P6 shadow and production interfaces."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd

import p6_issue as p6
import p6_production as production
import p6_shadow_contract as contract
from p6_shadow_outcomes import link


class ShadowIntegrationTests(TestCase):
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
