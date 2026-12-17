# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The two rules of the portfolio history performance (``tools/trading/portfolio_history.py``): external cash flows are not return, and a day
without a market value makes the period unknown instead of estimated.  Pure functions, no database."""

from __future__ import annotations

import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import portfolio_history  # noqa: E402


def _points(spec):
    return [{"date": day, "market_value_eur": value, "invested_eur": value, "positions": 1,
             "flow_eur": flow, "dividends_eur": dividends} for day, value, flow, dividends in spec]


class PerformanceRulesTest(unittest.TestCase):
    def test_buy_is_a_flow_not_a_return(self):
        """Value 100 -> 1100 only because of a buy of 1000: no return, no result, the flow is reported separately."""
        result = portfolio_history.performance(_points([("2024-01-01", 100.0, 0.0, 0.0), ("2024-01-02", 1100.0, 1000.0, 0.0)]),
                                              "2024-01-01", "2024-01-02")
        self.assertTrue(result["available"])
        self.assertEqual(0.0, result["twr_pct"])
        self.assertEqual(0.0, result["result_eur"])
        self.assertEqual(1000.0, result["net_flows_eur"])
        self.assertEqual(1000.0, result["value_change_eur"])

    def test_sell_is_a_flow_not_a_return(self):
        """Value 1100 -> 100 because 1000 was taken out: no return, the outflow is reported separately."""
        result = portfolio_history.performance(_points([("2024-01-01", 1100.0, 0.0, 0.0), ("2024-01-02", 100.0, -1000.0, 0.0)]),
                                              "2024-01-01", "2024-01-02")
        self.assertTrue(result["available"])
        self.assertEqual(0.0, result["twr_pct"])
        self.assertEqual(0.0, result["result_eur"])
        self.assertEqual(-1000.0, result["net_flows_eur"])

    def test_dividend_is_income_not_price_return(self):
        """Flat prices with a dividend: the dividend is income, it is not a price gain."""
        result = portfolio_history.performance(_points([("2024-01-01", 100.0, 0.0, 0.0), ("2024-01-02", 100.0, 0.0, 5.0)]),
                                              "2024-01-01", "2024-01-02")
        self.assertEqual(5.0, result["dividends_eur"])
        self.assertEqual(5.0, result["result_eur"])
        self.assertEqual(round((105.0 / 100.0 - 1.0) * 100.0, 4), result["twr_pct"])

    def test_gap_makes_the_period_unknown(self):
        """A day without a market value is never bridged: the period says why it is not calculable."""
        result = portfolio_history.performance(_points([("2024-01-01", 100.0, 0.0, 0.0), ("2024-01-02", None, 0.0, 0.0),
                                                        ("2024-01-03", 130.0, 0.0, 0.0)]), "2024-01-01", "2024-01-03")
        self.assertFalse(result["available"])
        self.assertIn("2024-01-02", result["reason"])
        self.assertNotIn("twr_pct", result)

    def test_period_before_the_first_valued_day_is_refused(self):
        """A period that starts before the first fully valued day is reported as not calculable with a reason; MAX starts there."""
        found = {q["period"]: q for q in portfolio_history.periods(_points([("2024-01-01", 100.0, 0.0, 0.0),
                                                                           ("2024-06-01", 120.0, 0.0, 0.0),
                                                                           ("2026-12-17", 150.0, 0.0, 0.0)]),
                                                                  datetime.date(2026, 12, 17))}
        self.assertFalse(found["3J"]["available"])
        self.assertIn("2024-01-01", found["3J"]["reason"])
        self.assertFalse(found["5J"]["available"])
        self.assertTrue(found["MAX"]["available"])
        self.assertEqual("2024-01-01", found["MAX"]["start"])


if __name__ == "__main__":
    unittest.main()
