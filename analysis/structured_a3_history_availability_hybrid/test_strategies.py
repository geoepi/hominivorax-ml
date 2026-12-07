import unittest
import numpy as np
import pandas as pd
from strategies import (attenuate, attenuation, dated_history, hybrid,
                        inverse_hurdle, state_age)
from stage_a import p6


class Strategies(unittest.TestCase):
    def test_rollover(self):
        np.testing.assert_array_equal(state_age("2026-W52", ["2026-W53", "2027-W01"]), [0, 1])

    def test_recency_not_placeholder(self):
        h1 = np.zeros((2, 2, 6))
        h1[:, 0, 5] = 1
        h1[:, :, 2] = np.log1p([2, 99])
        h2 = hybrid(h1, [0, 3])
        np.testing.assert_array_equal(h2[:, :, [0,1,3,4,5]], h1[:, :, [0,1,3,4,5]])
        np.testing.assert_array_equal(h2[:, 1, 2], h1[:, 1, 2])
        np.testing.assert_allclose(h2[:, 0, 2], np.log1p([2, 5]))

    def test_hurdle_and_link_endpoints(self):
        left, right = np.array([[0., 1.], [-100., -100.]]), np.array([[4., 6.], [4., 6.]])
        np.testing.assert_array_equal(attenuate(left, right, 0), left)
        np.testing.assert_array_equal(attenuate(left, right, 1), right)
        x = attenuate(left, right, [0.25, 0.5])
        p, cond, mu = inverse_hurdle(x)
        z = np.zeros((len(x), 0))
        for i, (occ, count) in enumerate(x):
            expected = p6.fullfit.predict({"occurrence_beta":np.array([occ]), "count_beta":np.array([count])}, z[[i]])
            np.testing.assert_allclose([p[i], cond[i], mu[i]], [v[0] for v in expected], atol=1e-10)
        for name in ("H3-A", "H3-B", "H3-C"):
            self.assertTrue(np.all(np.diff(attenuation(np.arange(7), name)) < 0))

    def test_partial_week_and_future_dates(self):
        before = pd.Timestamp("2026-12-06T21:25:00Z")
        frame = pd.DataFrame({"date": ["2026-12-03"], "iso_week": ["2026-W49"]})
        self.assertEqual(len(dated_history(frame, before)), 1)
        for date in ("2026-12-06", "2026-12-07"):
            frame["date"] = date
            with self.assertRaises(ValueError):
                dated_history(frame, before)
