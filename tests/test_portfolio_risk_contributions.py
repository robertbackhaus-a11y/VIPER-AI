# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for the RS02 risk-contribution section of tools/trading/portfolio_risk_profile.py.

The central test is hand-checkable: three positions whose daily returns are known exactly, so the
correlation matrix, the annualized volatilities, the capital weights, the component contributions and
the portfolio volatility are all derived here by hand and compared with the module's figures.
The remaining tests only check that a position without price history or without a computable
correlation pair is reported as a data gap instead of being silently dropped or estimated.
"""
from __future__ import annotations

import datetime
import importlib.util
import math
import os
import sqlite3
import sys
import unittest
from dataclasses import replace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import portfolio_risk_profile as profile  # noqa: E402
import strategy_config  # noqa: E402

_DAYS = 25
# The fixture ends today on purpose: analysis_engine.build_portfolio_context treats any
# ``as_of`` before today as a historical state it does not reconstruct, and then reports
# no valuation at all. Ending today keeps the valuation live and the example hand-checkable.
_TODAY = datetime.date.today()
_LAST_DAY = _TODAY.isoformat()


def _schema() -> str:
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "trading", "Initialize-TradingDatabase.py")
    spec = importlib.util.spec_from_file_location("_initdb", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SCHEMA


def _dates(count: int = _DAYS) -> list[str]:
    first = _TODAY - datetime.timedelta(days=count - 1)
    return [(first + datetime.timedelta(days=i)).isoformat() for i in range(count)]


def _db(prices: dict[int, list[float]], snapshot: dict[int, float] | None = None) -> sqlite3.Connection:
    """An in-memory trading database with the given daily closes per security.

    ``positions`` and ``market_snapshot`` carry the capital the valuation needs, so
    ``portfolio_history.holdings`` returns real market values and therefore real weights.
    """
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(_schema())
    dates = _dates()
    for sid, closes in prices.items():
        conn.execute("INSERT INTO security (id, symbol, name, currency, asset_type) VALUES (?, ?, ?, 'EUR', 'stock')",
                     (sid, f"S{sid}", f"Security {sid}"))
        conn.execute("INSERT INTO positions (security_id, shares, avg_cost, remaining_cost_basis, currency, invested_amount, realized_gain) "
                     "VALUES (?, 100, 100.0, 100.0, 'EUR', 100.0, 0)", (sid,))
        # one identical snapshot price per security, so the capital weights are exactly equal
        # and the hand calculation below stays short; the volatility comes from market_data.
        conn.execute("INSERT INTO market_snapshot (security_id, as_of_at, price, previous_close, currency) VALUES (?, ?, ?, ?, 'EUR')",
                     (sid, _LAST_DAY, 100.0, 100.0))
        for trade_date, close in zip(dates, closes):
            conn.execute("INSERT INTO market_data (security_id, trade_date, close, adjusted_close) VALUES (?, ?, ?, ?)",
                         (sid, trade_date, close, close))
    conn.commit()
    return conn


def _config() -> strategy_config.StrategyConfig:
    """The standard strategy, but with a correlation window a short test fixture can fill."""
    return replace(strategy_config.StrategyConfig(),
                   risk=replace(strategy_config.StrategyConfig().risk,
                                correlation_window_days=20, correlation_min_common_days=20))


def _alternating(start: float = 100.0, first_step: float = 0.1) -> list[float]:
    """Closes whose daily returns alternate between +first_step and -first_step."""
    closes = [start]
    for i in range(_DAYS - 1):
        step = first_step if i % 2 == 0 else -first_step
        closes.append(closes[-1] * (1.0 + step))
    return closes


class HandCheckableAggregationTest(unittest.TestCase):
    """Three positions with a known correlation matrix: the weighted risk contributions add up to the portfolio volatility."""

    def setUp(self):
        # S1 and S3 move identically (rho = +1), S2 moves exactly against both (rho = -1).
        # Every position has the same daily return spread (+/-10 %), so sigma_i is identical.
        up = _alternating(first_step=0.1)
        down = _alternating(first_step=-0.1)
        self.conn = _db({1: up, 2: down, 3: list(up)})
        self.out = profile.risk_contributions(self.conn, as_of=_LAST_DAY,
                                              volatility_window=20, config=_config(),
                                              stale_max_age_days=3650)

    def test_fixture_produces_valued_positions(self):
        self.assertEqual(self.out["position_count"], 3)
        weights = [row["weight_pct"] for row in self.out["positions"]]
        self.assertTrue(all(w is not None for w in weights))
        self.assertAlmostEqual(sum(weights), 100.0, places=6)
        self.assertEqual(len(set(round(w, 9) for w in weights)), 1)

    def test_hand_calculation_of_the_three_position_example(self):
        """sigma_i = 10 % daily for every position; rho(1,3) = +1, rho(1,2) = rho(2,3) = -1.

        With equal weights w = 1/3:
            sigma_p^2 = w' cov w = sigma^2 * (sum_i w_i^2 + 2 * sum_{i<j} w_i w_j rho_ij)
                      = sigma^2 * (3 * 1/9 + 2 * (1/9 * 1 + 1/9 * (-1) + 1/9 * (-1)))
                      = sigma^2 * (1/3 - 2/9) = sigma^2 / 9
        so sigma_p = sigma / 3.  S1 and S3 each contribute +sigma_p, S2 contributes -sigma_p
        (it moves against the other two and therefore reduces the portfolio's volatility):
        the contributions add up to sigma_p, their shares of the variance add up to 100 %.
        """
        rows = {row["security_id"]: row for row in self.out["positions"]}
        pairs = {(p["a"], p["b"]): p["correlation"] for p in self.out["correlations"]["pairs"]}
        self.assertEqual(len(pairs), 3)
        for (a, b), rho in pairs.items():
            expected = 1.0 if (a, b) in (("S1", "S3"), ("S3", "S1")) else -1.0
            self.assertAlmostEqual(rho, expected, places=6)

        sigmas = {sid: row["volatility_pct"] for sid, row in rows.items()}
        for sigma in sigmas.values():
            self.assertAlmostEqual(sigma, 0.1 * math.sqrt(252) * 100.0, places=6)

        weights = {sid: row["weight_pct"] / 100.0 for sid, row in rows.items()}
        for w in weights.values():
            self.assertAlmostEqual(w, 1.0 / 3.0, places=9)

        # three off-diagonal pairs: rho(1,3) = +1, rho(1,2) = rho(2,3) = -1
        off_diagonal = 1.0 + (-1.0) + (-1.0)
        sigma_annual = 0.1 * math.sqrt(252)  # the module reports annualized volatilities in percent
        expected_variance = (sigma_annual ** 2) * (3 * (1.0 / 3.0) ** 2 + 2 * (1.0 / 3.0) ** 2 * off_diagonal)
        self.assertAlmostEqual(self.out["portfolio_volatility_pct"], math.sqrt(expected_variance) * 100.0, places=6)
        self.assertAlmostEqual(self.out["portfolio_volatility_pct"], sigma_annual * 100.0 / 3.0, places=6)

        # the defining property of the decomposition: sum_i w_i * (cov w)_i == w' cov w == sigma_p^2
        sigma_p = self.out["portfolio_volatility_pct"]
        contributions = [row["risk_contribution_vol_pct"] for row in self.out["positions"]]
        self.assertAlmostEqual(sum(contributions), sigma_p, places=6)
        self.assertAlmostEqual(sum(row["risk_contribution_pct"] for row in self.out["positions"]), 100.0, places=6)
        for row in self.out["positions"]:
            sign = -1.0 if row["security_id"] == 2 else 1.0
            self.assertAlmostEqual(row["risk_contribution_vol_pct"], sign * sigma_p, places=6)
            self.assertAlmostEqual(row["risk_contribution_pct"], sign * 100.0, places=6)

    def test_weight_and_risk_contribution_are_separate_fields(self):
        for row in self.out["positions"]:
            for field in ("weight_pct", "risk_contribution_pct", "risk_contribution_vol_pct",
                          "marginal_contribution_pct_per_pp", "weight_vs_risk"):
                self.assertIn(field, row)
        self.assertIn("risk_contribution", self.out["method"])
        self.assertIn("weight", self.out["method"])

    def test_aggregation_by_sector_and_strategy_keeps_the_totals(self):
        for key in ("by_sector", "by_strategy"):
            groups = self.out[key]
            self.assertTrue(groups)
            for group in groups:
                self.assertIn("weight_pct", group)
                self.assertIn("risk_contribution_pct", group)
                self.assertIn("risk_contribution_minus_weight_pct", group)
            self.assertAlmostEqual(sum(g["weight_pct"] for g in groups), 100.0, places=3)
            self.assertAlmostEqual(sum(g["risk_contribution_pct"] for g in groups), 100.0, places=3)

    def test_weight_over_risk_statement_is_plain(self):
        for row in self.out["positions"]:
            self.assertIn(row["weight_vs_risk"],
                          ("RISIKOBEITRAG_ENTSPRICHT_GEWICHT", "UEBERGEWICHTET_IM_RISIKO", "UNTERGEWICHTET_IM_RISIKO"))


class DataGapTest(unittest.TestCase):
    def test_position_without_price_history_is_reported_not_estimated(self):
        conn = _db({1: _alternating(), 2: []})
        out = profile.risk_contributions(conn, as_of=_LAST_DAY, volatility_window=20,
                                         config=_config(), stale_max_age_days=3650)
        rows = {row["security_id"]: row for row in out["positions"]}
        self.assertIsNone(rows[2]["volatility_pct"])
        self.assertIsNone(rows[2]["risk_contribution_pct"])
        self.assertIsNotNone(rows[2]["reason"])
        self.assertEqual(out["correlations"]["pairs_unavailable"], 1)
        self.assertTrue(out["correlations"]["unavailable_reasons"])
        self.assertIn("S2", out["data_gaps"]["positions_without_volatility"])
        self.assertIn("S2", out["data_gaps"]["positions_without_complete_covariance"])
        self.assertFalse(out["complete"])
        # a position without history leaves the basis but costs the others nothing: S1 alone carries
        # the whole variance of the basis, and the basis names that it is only part of the total.
        self.assertEqual(out["basis"]["positions"], 1)
        self.assertLess(out["basis"]["weight_of_total_pct"], 100.0)
        self.assertAlmostEqual(rows[1]["risk_contribution_pct"], 100.0, places=6)
        self.assertEqual(rows[1]["correlation_pairs_missing"], 0)

    def test_basis_names_the_positions_the_contributions_refer_to(self):
        conn = _db({1: _alternating(), 2: _alternating(first_step=-0.1)})
        out = profile.risk_contributions(conn, as_of=_LAST_DAY, volatility_window=20,
                                         config=_config(), stale_max_age_days=3650)
        self.assertEqual(out["basis"]["positions"], 2)
        self.assertAlmostEqual(out["basis"]["weight_of_total_pct"], 100.0, places=6)
        self.assertTrue(out["complete"])
        self.assertAlmostEqual(sum(row["risk_contribution_pct"] for row in out["positions"]), 100.0, places=6)


if __name__ == "__main__":
    unittest.main()
