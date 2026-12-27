"""Regression tests for tools/trading/portfolio_risk_profile.py (v1.9.0, package RS01).

Small, hand-checkable fixtures only: the annualized volatility and the maximum drawdown are
derived here by hand and compared with the module's figures.
"""
from __future__ import annotations

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import portfolio_risk_profile as profile  # noqa: E402


def points(values, flows=None, start="2024-01-01"):
    """Daily history points from a list of market values (flows default to 0)."""
    from datetime import date, timedelta

    first = date.fromisoformat(start)
    flows = flows or [0.0] * len(values)
    return [{"date": (first + timedelta(days=i)).isoformat(),
             "market_value_eur": value, "flow_eur": flows[i], "dividends_eur": 0.0}
            for i, value in enumerate(values)]


class DailyReturnSeriesTest(unittest.TestCase):
    def test_flows_are_deducted_like_in_portfolio_history_performance(self):
        # Same definition as portfolio_history.performance: (V_t - flow_t + dividends_t) / V_t-1 - 1.
        pts = points([100.0, 110.0, 121.0], flows=[0.0, 1000.0, 0.0])
        self.assertEqual(profile.daily_return_series(pts), [-9.9, 0.10000000000000009])

    def test_missing_value_breaks_the_chain(self):
        pts = points([100.0, None, 121.0])
        self.assertEqual(profile.daily_return_series(pts), [])

    def test_only_trading_days_and_unknown_flows_give_no_return(self):
        # Fri 100, Sat/Sun carried forward, Mon 110: one return of +10 %, not three with two zeros.
        pts = points([100.0, 100.0, 100.0, 110.0], start="2024-01-05")
        self.assertEqual(len(profile.daily_return_series(pts)), 3)
        self.assertAlmostEqual(profile.daily_return_series(pts, {"2024-01-05", "2024-01-08"})[0], 0.1, places=12)
        unknown = points([100.0, 110.0, 121.0], flows=[0.0, None, 0.0])
        self.assertEqual(len(profile.daily_return_series(unknown)), 1)

    def test_a_sale_is_no_drawdown_on_the_flow_adjusted_index(self):
        # half of the depot is sold on day 2 (flow -50): the market value halves, the index does not move
        pts = points([100.0, 50.0, 50.0], flows=[0.0, -50.0, 0.0])
        self.assertAlmostEqual(profile.max_drawdown(pts, window=None)["depth_pct"], -50.0, places=6)
        self.assertFalse(profile.max_drawdown(profile.return_index(pts), window=None)["available"])


class VolatilityTest(unittest.TestCase):
    def test_alternating_returns_match_the_hand_calculation(self):
        # Returns are +10 %, -10 %, +10 %, -10 %: population standard deviation is exactly 0.1.
        values = [100.0, 110.0, 99.0, 108.9, 98.01, 107.811]
        window = 4
        expected = 0.1 * math.sqrt(252) * 100.0
        self.assertAlmostEqual(profile.portfolio_volatility_pct(points(values), window), expected, places=6)

    def test_too_few_days_is_none_not_an_estimate(self):
        self.assertIsNone(profile.portfolio_volatility_pct(points([100.0, 110.0]), window=60))
        self.assertIsNone(profile.portfolio_volatility_pct([]))


class MaxDrawdownTest(unittest.TestCase):
    def test_depth_peak_trough_and_recovery(self):
        pts = points([100.0, 120.0, 60.0, 90.0, 150.0])
        out = profile.max_drawdown(pts, window=None)
        self.assertTrue(out["available"])
        self.assertAlmostEqual(out["depth_pct"], -50.0, places=6)
        self.assertEqual(out["peak_date"], "2024-01-02")
        self.assertEqual(out["trough_date"], "2024-01-03")
        self.assertEqual(out["recovery_date"], "2024-01-05")
        self.assertFalse(out["open"])
        self.assertEqual(out["days_peak_to_trough"], 1)
        self.assertEqual(out["days_trough_to_recovery"], 2)

    def test_open_drawdown_has_no_recovery(self):
        out = profile.max_drawdown(points([100.0, 120.0, 60.0]), window=None)
        self.assertTrue(out["open"])
        self.assertIsNone(out["recovery_date"])
        self.assertIsNone(out["days_trough_to_recovery"])

    def test_monotonic_rise_has_no_drawdown_and_empty_history_is_flagged(self):
        out = profile.max_drawdown(points([100.0, 110.0, 120.0]), window=None)
        self.assertFalse(out["available"])
        self.assertEqual(out["depth_pct"], 0.0)
        self.assertFalse(profile.max_drawdown([], window=None)["available"])

    def test_window_limits_the_series(self):
        pts = points([100.0, 200.0, 50.0, 210.0])
        self.assertAlmostEqual(profile.max_drawdown(pts, window=2)["depth_pct"], 0.0, places=6)
        self.assertAlmostEqual(profile.max_drawdown(pts, window=None)["depth_pct"], -75.0, places=6)


if __name__ == "__main__":
    unittest.main()
