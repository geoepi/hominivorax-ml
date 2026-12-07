"""Exercise the experimental history intervention using the P6 causal builder."""

from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd

import p6_issue as p6
from p6_instances import CompatibilityError


class PersistentHistoryTests(TestCase):
    def setUp(self):
        self.fit = SimpleNamespace(data={"history_weeks": {}}, manifest_path=Path("fit.json"))
        self.nodes = pd.DataFrame({"x": [0., 25., 85.], "y": [0., 0., 0.], "lat": [31., 31., 31.]})
        self.labels = ["2020-W49", "2020-W50", "2020-W51", "2020-W52", "2020-W53"]
        self.calendar = pd.DataFrame({"history_index": range(5), "iso_week": self.labels}).iloc[::-1]
        self.source = pd.DataFrame({"iso_week": self.labels[1:] + ["2021-W01"],
                                    "model_node_id": [0, 1, 0, 1, 2],
                                    "revised_domain_membership": [True, True, True, True, True]})
        self.cutoff = "2020-W53"
        self.targets = ["2021-W03", "2021-W04", "2021-W05"]

    def history(self, targets, *, policy=p6.H0_TARGET_RELATIVE, source=None, calendar=None):
        patches = dict(verified=lambda *args: Path("weeks.parquet"),
                       source_path=lambda *args: Path("front.json"),
                       read=lambda *args: {"leakage_audit": {"distance_placeholder_km": 900,
                                                             "recency_placeholder_weeks": 125}})
        with patch.object(p6, "NODE_COUNT", 3), patch.multiple(p6.instances, **patches), patch.object(
                p6.pd, "read_parquet", return_value=self.calendar if calendar is None else calendar):
            return p6.future_history(self.fit, self.nodes, self.source if source is None else source,
                                     self.cutoff, targets, proxy=policy)

    def test_reference_rollover_persists_all_six_columns(self):
        at_reference = self.history(["2021-W01", *self.targets])[0]
        features = self.history(self.targets, policy=p6.H1_LAST_AVAILABLE)
        np.testing.assert_array_equal(features, np.broadcast_to(at_reference, (3, 3, 6)))
        np.testing.assert_allclose(features[0, :, 1], np.log1p([0, 0, 60]))
        np.testing.assert_array_equal(features[0, :, 4], [1, 1, 1])
        np.testing.assert_array_equal(features[0, :, 5], [1, 1, 0])
        np.testing.assert_allclose(features[0, :, 2], np.log1p([1, 1, 125]))

    def test_partial_and_empty_recent_window(self):
        h0 = self.history(self.targets)
        np.testing.assert_array_equal(h0[0, :, 4], [1, 1, 1])
        np.testing.assert_array_equal(h0[-1, :, 4], [0, 0, 0])
        np.testing.assert_allclose(h0[-1, :, 1], np.repeat(np.log1p(900), 3))
        np.testing.assert_allclose(h0[-1, :2, 2], np.repeat(np.log1p(5), 2))

    def test_post_cutoff_records_do_not_enter_either_proxy(self):
        for policy in (p6.H0_TARGET_RELATIVE, p6.H1_LAST_AVAILABLE):
            np.testing.assert_array_equal(self.history(self.targets, policy=policy),
                                          self.history(self.targets, policy=policy, source=self.source.iloc[:-1]))
        assert_empty = self.history(self.targets, policy=p6.H1_LAST_AVAILABLE, source=self.source.iloc[-1:])
        np.testing.assert_allclose(assert_empty[:, :, :3], np.broadcast_to(np.log1p([900, 900, 125]), (3, 3, 3)))
        np.testing.assert_array_equal(assert_empty[:, :, 3:], np.zeros((3, 3, 3)))

    def test_calendar_and_validation(self):
        with self.assertRaises(CompatibilityError):
            self.history(self.targets, policy="unregistered")
        with self.assertRaises(CompatibilityError):
            self.history(self.targets, calendar=self.calendar.drop(index=2))
        with self.assertRaises(CompatibilityError):
            self.history(["2020-W53", *self.targets])
        cal = p6.future_calendar("2020-W53", [0., 1.], self.targets)
        np.testing.assert_allclose(cal[:, 0], np.sin(2 * np.pi * np.array([3, 4, 5]) / p6.CALENDAR_PERIOD))
