"""Unit tests for the statistics helpers."""

from __future__ import annotations

import math
import unittest

from evoscope.metrics.statistics import (
    bus_factor,
    clamp,
    gini,
    linear_slope,
    lorenz_points,
    median,
    percentile,
    robust_z_scores,
    shares,
)


class GiniTests(unittest.TestCase):
    def test_equal_distribution_is_zero(self):
        self.assertAlmostEqual(gini([5, 5, 5, 5]), 0.0, places=6)

    def test_single_contributor_is_zero(self):
        self.assertEqual(gini([7]), 0.0)

    def test_empty_is_zero(self):
        self.assertEqual(gini([]), 0.0)

    def test_extreme_concentration(self):
        self.assertGreater(gini([100, 1, 1, 1]), 0.7)

    def test_bounds(self):
        for values in ([1, 2, 3, 4], [0, 0, 1], [10, 0, 0]):
            self.assertGreaterEqual(gini(values), 0.0)
            self.assertLessEqual(gini(values), 1.0)


class BusFactorTests(unittest.TestCase):
    def test_half_threshold(self):
        self.assertEqual(bus_factor([11, 10, 1], 0.5), 1)
        self.assertEqual(bus_factor([10, 9, 2], 0.5), 2)
        self.assertEqual(bus_factor([5, 5, 5, 5], 0.5), 2)

    def test_eighty_percent(self):
        self.assertEqual(bus_factor([50, 30, 10, 10], 0.8), 2)

    def test_empty(self):
        self.assertEqual(bus_factor([], 0.5), 0)


class LorenzTests(unittest.TestCase):
    def test_shape(self):
        points = lorenz_points([1, 2, 3, 4])
        self.assertEqual(points[0], [0.0, 0.0])
        self.assertEqual(points[-1], [1.0, 1.0])
        self.assertTrue(all(0 <= x <= 1 and 0 <= y <= 1 for x, y in points))

    def test_equal_distribution_is_diagonal(self):
        points = lorenz_points([5, 5, 5, 5])
        for x, y in points:
            self.assertAlmostEqual(x, y, places=6)

    def test_empty(self):
        self.assertEqual(lorenz_points([]), [[0.0, 0.0], [1.0, 1.0]])


class MiscTests(unittest.TestCase):
    def test_shares(self):
        self.assertAlmostEqual(shares([10, 5, 5], 1), 0.5)
        self.assertAlmostEqual(shares([10, 5, 5], 2), 0.75)
        self.assertEqual(shares([], 3), 0.0)

    def test_median(self):
        self.assertEqual(median([3, 1, 2]), 2)
        self.assertEqual(median([4, 1, 3, 2]), 2.5)
        self.assertEqual(median([]), 0.0)

    def test_percentile(self):
        self.assertEqual(percentile([1, 2, 3, 4, 5], 50), 3)
        self.assertEqual(percentile([1, 2, 3, 4, 5], 0), 1)
        self.assertEqual(percentile([1, 2, 3, 4, 5], 100), 5)

    def test_robust_z(self):
        scores = robust_z_scores([1, 2, 3, 4, 50])
        self.assertEqual(len(scores), 5)
        self.assertGreater(scores[-1], 3.5)
        self.assertEqual(robust_z_scores([]), [])

    def test_robust_z_constant_series(self):
        self.assertEqual(robust_z_scores([3, 3, 3]), [0.0, 0.0, 0.0])

    def test_linear_slope(self):
        self.assertAlmostEqual(linear_slope([0, 1, 2, 3], [0, 2, 4, 6]), 2.0)
        self.assertEqual(linear_slope([1], [2]), 0.0)

    def test_clamp(self):
        self.assertEqual(clamp(120), 100)
        self.assertEqual(clamp(-3), 0)
        self.assertEqual(clamp(42), 42)


if __name__ == "__main__":
    unittest.main()
