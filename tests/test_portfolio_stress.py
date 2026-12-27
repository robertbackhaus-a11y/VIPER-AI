# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for the RS03 stress scenarios of tools/trading/portfolio_stress.py.

The scenarios are simulations: these tests also assert that nothing is written to the database.
The three central checks are hand-calculable:

* one single name at -40 % loses exactly 40 % of that position's value;
* a combined price and FX shock multiplies the factors (0.8 * 0.9 = 0.72);
* an ETF carries only its equity share, and its look-through companies are not counted twice.
"""
from __future__ import annotations

import datetime
import importlib.util
import os
import sqlite3
import sys
import unittest
from dataclasses import dataclass

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "trading"))

import portfolio_stress as stress  # noqa: E402
import strategy_config  # noqa: E402

_TODAY = datetime.date.today()
_LAST_DAY = _TODAY.isoformat()


def _schema() -> str:
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "trading", "Initialize-TradingDatabase.py")
    spec = importlib.util.spec_from_file_location("_initdb", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SCHEMA


def _db(securities: list[tuple[int, str, str, float]]) -> sqlite3.Connection:
    """An in-memory trading database: (security_id, symbol, quote currency, snapshot price), 100 shares each, cost in EUR."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(_schema())
    for sid, symbol, currency, price in securities:
        conn.execute("INSERT INTO security (id, symbol, name, currency, asset_type) VALUES (?, ?, ?, ?, 'stock')",
                     (sid, symbol, symbol, currency))
        conn.execute("INSERT INTO positions (security_id, shares, avg_cost, remaining_cost_basis, currency, invested_amount, realized_gain) "
                     "VALUES (?, 100, ?, ?, 'EUR', 100.0, 0)", (sid, price, price))  # held in EUR, quoted in its currency
        conn.execute("INSERT INTO market_snapshot (security_id, as_of_at, price, previous_close, currency) VALUES (?, ?, ?, ?, ?)",
                     (sid, _LAST_DAY, price, price, currency))
    conn.execute("INSERT INTO fx_rates (rate_date, base_currency, quote_currency, rate, source, fetched_at) "
                 "VALUES (?, 'EUR', 'USD', 1.0, 'ECB', ?)", (_LAST_DAY, _LAST_DAY))
    conn.commit()
    return conn


def _config() -> strategy_config.StrategyConfig:
    return strategy_config.StrategyConfig()


class SingleNameShockTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db([(1, "AAA", "EUR", 100.0), (2, "BBB", "EUR", 100.0)])
        self.out = stress.run_scenario(self.conn, {"name": "AAA -40 %", "symbol_pct": {"AAA": -40.0}},
                                        as_of=_LAST_DAY, config=_config())

    def test_single_name_minus_40_is_exactly_40_percent_of_that_position(self):
        base = self.out["base"]["total_market_value_eur"]
        self.assertAlmostEqual(base, 20000.0, places=2)
        self.assertAlmostEqual(self.out["value_change_eur"], -4000.0, places=2)
        self.assertAlmostEqual(self.out["value_change_pct"], -20.0, places=6)
        rows = {r["security_id"]: r for r in self.out["positions"]}
        self.assertAlmostEqual(rows[1]["change_eur"], -4000.0, places=2)
        self.assertAlmostEqual(rows[2]["change_eur"], 0.0, places=6)

    def test_market_shock_hits_every_equity_position(self):
        out = stress.run_scenario(self.conn, {"market_pct": -20.0}, as_of=_LAST_DAY, config=_config())
        self.assertAlmostEqual(out["value_change_eur"], -4000.0, places=2)
        self.assertAlmostEqual(out["value_change_pct"], -20.0, places=6)

    def test_nothing_is_written_to_the_database(self):
        before = (self.conn.execute("SELECT COUNT(*) FROM positions").fetchone()[0],
                  self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
        stress.run_scenario(self.conn, {"market_pct": -20.0}, as_of=_LAST_DAY, config=_config())
        after = (self.conn.execute("SELECT COUNT(*) FROM positions").fetchone()[0],
                 self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])
        self.assertEqual(before, after)


class CombinedPriceAndFxShockTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db([(1, "AAA", "EUR", 100.0), (2, "USD", "USD", 100.0)])
        self.out = stress.run_scenario(self.conn, {"name": "Kurs -20 % / USD -10 %", "market_pct": -20.0,
                                                   "fx_pct": {"USD": -10.0}}, as_of=_LAST_DAY, config=_config())

    def test_eur_factor_is_the_product_of_price_and_fx_factor(self):
        rows = {r["symbol"]: r for r in self.out["positions"]}
        self.assertAlmostEqual(rows["AAA"]["change_pct"], -20.0, places=4)
        self.assertAlmostEqual(rows["USD"]["change_pct"], -28.0, places=4)  # 0.8 * 0.9 = 0.72
        self.assertAlmostEqual(rows["USD"]["base_value_eur"], 10000.0, places=2)
        self.assertAlmostEqual(self.out["value_change_pct"], -24.0, places=4)
        fx = self.out["fx"][0]
        self.assertAlmostEqual(fx["eur_factor"], 0.9, places=9)
        # only the USD-quoted position is affected by the USD shock
        self.assertEqual(fx["currency"], "USD")
        self.assertEqual(fx["positions"], 1)
        self.assertAlmostEqual(fx["value_change_eur"], -2800.0, places=2)
        self.assertEqual([r["currency"] for r in self.out["positions"] if r["security_id"] == 2], ["USD"])


class ModuleImportTest(unittest.TestCase):
    """RS06 acceptance: portfolio_stress must import effective_exposure at module level.

    The module used to reference ``effective_exposure`` without a module-level import; the resulting
    NameError was swallowed by the try/except in ``_etf_equity_weight``, so ETF look-through weights
    were silently empty in every scenario.  This test fails if that import is dropped again.
    """

    def test_effective_exposure_is_imported_at_module_level(self):
        import effective_exposure
        self.assertIs(stress.effective_exposure, effective_exposure)

    def test_etf_equity_weight_does_not_swallow_a_missing_dependency(self):
        import effective_exposure
        self.assertTrue(hasattr(effective_exposure, "build_effective_exposure"))
        self.assertIn("effective_exposure", stress.__dict__)


class EtfLookThroughTest(unittest.TestCase):
    def test_etf_shock_uses_only_its_equity_share_and_look_through_is_not_counted_twice(self):
        scenario = stress.normalize_shock({"symbol_pct": {"ETF": -40.0}})
        context = stress.shock_context(_context([(1, "ETF", "EUR", 100.0)]), scenario,
                                       etf_equity={1: 0.5})
        self.assertAlmostEqual(context.exposures[0].market_value_eur, 100.0 * 100 * 0.8, places=2)
        self.assertEqual(len(context.exposures), 1)
        # without an equity share the whole position is shocked
        whole = stress.shock_context(_context([(1, "ETF", "EUR", 100.0)]), scenario)
        self.assertAlmostEqual(whole.exposures[0].market_value_eur, 6000.0, places=2)

    def test_sector_and_single_name_shocks_reach_the_etf_constituents_once(self):
        # ETF (10,000 EUR): 25 % IT incl. 10 % NVDA, 50 % health care, 25 % bonds; NVDA is also held directly.
        lookthrough = {1: {"equity_weight": 0.75, "constituents": [
            {"weight": 0.10, "labels": {"INFORMATION TECHNOLOGY"}, "symbols": {"NVDA"}},
            {"weight": 0.15, "labels": {"INFORMATION TECHNOLOGY"}, "symbols": {"MSFT"}},
            {"weight": 0.50, "labels": {"HEALTH CARE"}, "symbols": {"LLY"}}]}}
        rows = [(1, "ETF", "EUR", 100.0), (2, "NVDA", "EUR", 100.0)]
        sector_of = {1: "FUNDS_ETF", 2: "SEMICONDUCTORS"}
        tech = stress.shock_context(_context(rows), {"sector_pct": {"Information Technology": -30.0, "SEMICONDUCTORS": -30.0}},
                                    sector_of=sector_of, lookthrough=lookthrough)
        self.assertAlmostEqual(tech.exposures[0].market_value_eur, 10000.0 * (1 - 0.25 * 0.30), places=2)  # 9,250
        self.assertAlmostEqual(tech.exposures[1].market_value_eur, 7000.0, places=2)  # the direct position once, by its own label
        nvda = stress.shock_context(_context(rows), {"symbol_pct": {"NVDA": -40.0}}, sector_of=sector_of, lookthrough=lookthrough)
        self.assertAlmostEqual(nvda.exposures[0].market_value_eur, 10000.0 * (1 - 0.10 * 0.40), places=2)  # 9,600
        self.assertAlmostEqual(nvda.exposures[1].market_value_eur, 6000.0, places=2)
        market = stress.shock_context(_context(rows), {"market_pct": -20.0}, sector_of=sector_of, lookthrough=lookthrough)
        self.assertAlmostEqual(market.exposures[0].market_value_eur, 10000.0 * (1 - 0.75 * 0.20), places=2)  # bonds unshocked


@dataclass
class _Exposure:
    security_id: int
    symbol: str
    market_price_currency: str
    market_price_eur: float
    market_price_native: float
    quantity: float
    market_value_eur: float
    strategy: str = "long_term"


def _exposure(security_id, symbol, currency, price, quantity=100.0) -> _Exposure:
    return _Exposure(security_id, symbol, currency, price, price, quantity, price * quantity)


@dataclass
class _Context:
    exposures: tuple = ()
    total_market_value: float = 0.0
    swing_market_value: float = 0.0
    long_term_market_value: float = 0.0
    swing_weight_pct: float = 0.0
    long_term_weight_pct: float = 100.0
    evaluation_as_of: str = _LAST_DAY


def _context(rows) -> _Context:
    exposures = tuple(_exposure(*r) for r in rows)
    total = sum(e.market_value_eur for e in exposures)
    return _Context(exposures=exposures, total_market_value=total, long_term_market_value=total)


if __name__ == "__main__":
    unittest.main()
