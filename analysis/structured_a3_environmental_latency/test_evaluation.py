"""Focused checks for the prespecified environmental latency evaluation."""
import unittest

import numpy as np
import pandas as pd

from aggregate import bootstrap
from evaluate import PROXIES, proxy_state


class ProxyStateTests(unittest.TestCase):
    def setUp(self):
        self.grids = np.arange(7, dtype=float)[:, None, None] * np.ones((1, 2, 12))
        self.grids[4] = 16
        self.grids[5:] = 1e9

    def test_legacy_and_imposed_delay(self):
        np.testing.assert_array_equal(proxy_state(self.grids, 5, 1, PROXIES["E0-DYNAMIC"]), self.grids[4])
        np.testing.assert_array_equal(proxy_state(self.grids, 5, 2, PROXIES["E0-DYNAMIC"]), self.grids[3])

    def test_equal_and_weighted_means(self):
        shape = self.grids.shape[1:]
        for name, expected in (("E1-DYNAMIC", 7), ("E1W-A", 9.3), ("E1W-B", 10.7), ("E1W-C", 12.0)):
            with self.subTest(proxy=name):
                np.testing.assert_allclose(proxy_state(self.grids, 5, 1, PROXIES[name]), np.full(shape, expected))

    def test_incomplete_or_nonfinite_grid_is_rejected(self):
        weights = PROXIES["E1-DYNAMIC"]
        with self.assertRaisesRegex(ValueError, "Incomplete trailing"):
            proxy_state(self.grids, 2, 1, weights)
        self.grids[2, 1, 4] = np.nan
        with self.assertRaisesRegex(ValueError, "Incomplete or invalid"):
            proxy_state(self.grids, 5, 1, weights)


class BootstrapTests(unittest.TestCase):
    def test_pairing_aligns_target_weeks(self):
        first = pd.Series({"W17": 2.0, "W18": 5.0, "W19": 12.0})
        second = pd.Series({"W19": 11.0, "W17": 1.0, "W18": 4.0})
        self.assertEqual(bootstrap(first, second), {"estimate": 1, "lower": 1, "upper": 1, "target_week_blocks": 3})
        with self.assertRaisesRegex(ValueError, "Paired target weeks differ"):
            bootstrap(first, second.iloc[:2])


if __name__ == "__main__":
    unittest.main()
