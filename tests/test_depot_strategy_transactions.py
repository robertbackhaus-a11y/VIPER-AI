# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""v1.8.0: depot strategy (PM02) and manual transactions (PM03) against the real schema (Initialize + every migration, temporary database).

Expected values are worked out by hand in the comments (average-cost model of ``transaction_import.apply_cost_basis``).
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TRADING = Path(__file__).resolve().parents[1] / "tools" / "trading"
sys.path.insert(0, str(TRADING))

import depot_strategy  # noqa: E402
import manual_transactions as mt  # noqa: E402
import portfolio_construction  # noqa: E402
import portfolio_history  # noqa: E402
import portfolio_scope  # noqa: E402
from strategy_config import StrategyConfig  # noqa: E402

MIGRATIONS = ("CapitalState", "CorporateActions", "FXRates", "StrategyAssignments", "SwingLifecycle", "CandidatePromotions", "AnalysisCases", "SecurityMasterAudit",
              "ValuationMetrics", "FundamentalsCompletion", "FundamentalsResearch", "Portfolios", "PortfolioCash", "PortfolioStrategies", "DropSecuritySector",
              "DepotStrategy")
_SCHEMA: Path | None = None
_TMP = tempfile.TemporaryDirectory(prefix="viper-v180-")


def _schema() -> Path:
    """The current schema, built once: Initialize-TradingDatabase plus every migration (each a dry run by default, applied with --write)."""
    global _SCHEMA
    if _SCHEMA is None:
        path = Path(_TMP.name) / "schema.db"
        env = {**os.environ, "VIPER_TRADING_ROOT": _TMP.name}
        subprocess.run([sys.executable, str(TRADING / "Initialize-TradingDatabase.py"), "--db-path", str(path)], check=True, capture_output=True, env=env)
        for name in MIGRATIONS:
            subprocess.run([sys.executable, str(TRADING / f"Migrate-Trading{name}.py"), "--db-path", str(path), "--write"], check=True, capture_output=True, env=env)
        _SCHEMA = path
    return _SCHEMA


def _db(name: str) -> sqlite3.Connection:
    path = Path(_TMP.name) / f"{name}.db"
    shutil.copyfile(_schema(), path)
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("INSERT INTO portfolio(name) VALUES ('Zweites Depot')")  # id 2 next to the default depot 1
    for sid, symbol, isin, currency in ((1, "AAA", "XA0000000011", "EUR"), (2, "UUU", "XA0000000029", "USD")):
        conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (?, ?, ?, ?, ?)", (sid, symbol, isin, f"Test {symbol}", currency))
    return conn


def _position(conn, pid, sid):
    return conn.execute("SELECT shares, remaining_cost_basis, realized_gain, invested_amount FROM portfolio_position WHERE portfolio_id = ? AND security_id = ?",
                        (pid, sid)).fetchone()


class ManualTransactionTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db(self.id().rsplit(".", 1)[-1])

    def tearDown(self):
        self.conn.close()

    def book(self, **values):
        return mt.create(self.conn, {"portfolio_id": 1, "security_id": 1, "currency": "EUR", "strategy": "long_term", **values})

    def test_buy_partial_sell_dividend_correction_full_sell(self):
        c = self.conn
        first = self.book(transaction_type="BUY", trade_date="2026-01-05", shares=10, price=100, fees=5)
        self.book(transaction_type="BUY", trade_date="2026-02-02", shares=10, price=120, fees=5)
        # 20 shares, basis 1005 + 1205 = 2210, average 110.5
        self.assertAlmostEqual(_position(c, 1, 1)["remaining_cost_basis"], 2210.0, places=6)
        preview = mt.preview(c, {"portfolio_id": 1, "security_id": 1, "transaction_type": "SELL", "trade_date": "2026-03-02", "shares": 5, "price": 130, "currency": "EUR",
                                 "fees": 5, "kapest": 10, "soli": 0.55})
        self.assertAlmostEqual(preview["booking"]["net"], 634.45)  # 650 - 5 - 10.55
        self.assertAlmostEqual(preview["realized_gain"], 92.5)  # 650 - 5 - 5 x 110.5
        self.assertAlmostEqual(_position(c, 1, 1)["shares"], 20.0)  # the preview wrote nothing
        sale = self.book(transaction_type="SELL", trade_date="2026-03-02", shares=5, price=130, fees=5, kapest=10, soli=0.55, net=634.45)
        p = _position(c, 1, 1)
        self.assertAlmostEqual(p["shares"], 15.0)
        self.assertAlmostEqual(p["remaining_cost_basis"], 1657.5, places=6)  # 2210 - 552.5
        self.assertAlmostEqual(p["realized_gain"], 92.5)
        self.book(transaction_type="DIVIDEND", trade_date="2026-04-01", gross=30, kapest=7.5, soli=0.41)
        self.assertAlmostEqual(mt._dividends(c, 1, 1), 22.09)  # 30 - 7.91
        self.assertAlmostEqual(_position(c, 1, 1)["shares"], 15.0)  # a dividend changes no shares

        # correction of the first buy: 100 -> 90 per share; basis 905 + 1205 = 2110, average 105.5; the sale removes 527.5 -> result 117.5 (+25)
        mt.correct(c, first["transaction_id"], {"price": 90, "gross": None, "net": None}, write=True)
        p = _position(c, 1, 1)
        self.assertAlmostEqual(p["remaining_cost_basis"], 1582.5, places=6)
        self.assertAlmostEqual(p["realized_gain"], 117.5)
        self.assertEqual(mt._notes(c.execute("SELECT notes FROM transactions WHERE id = ?", (sale["transaction_id"],)).fetchone()[0])["realized_gain"], 117.5)

        self.book(transaction_type="SELL", trade_date="2026-05-04", shares=15, price=140, fees=5)  # 2100 - 5 - 1582.5 = 512.5
        p = _position(c, 1, 1)
        self.assertEqual(p["shares"], 0.0)
        self.assertAlmostEqual(p["realized_gain"], 630.0)  # 117.5 + 512.5
        self.assertEqual(len(portfolio_history.transactions(c)), 5)

    def test_foreign_currency_transfer_and_cancellation(self):
        c = self.conn
        c.execute("INSERT INTO portfolio_capital_state(as_of, base_currency, cash_available, source, quality, portfolio_id) VALUES ('2026-01-01', 'EUR', 10000, 't', 'available', 1)")
        # 10 x 110 USD at 1 EUR = 1.10 USD -> 1000 EUR gross, + 5 EUR fees = 1005 EUR basis; cash 10000 - 1005
        r = mt.create(c, {"portfolio_id": 1, "security_id": 2, "transaction_type": "BUY", "trade_date": "2026-01-05", "shares": 10, "price": 110, "currency": "USD",
                          "fx_rate": 1.10, "fees": 5, "adjust_cash": True, "strategy": "long_term"})
        row = c.execute("SELECT amount, currency, notes FROM transactions WHERE id = ?", (r["transaction_id"],)).fetchone()
        self.assertEqual((row["amount"], row["currency"]), (1000.0, "EUR"))
        self.assertEqual(mt._notes(row["notes"])["gross_trade"], 1100.0)
        self.assertAlmostEqual(r["cash"]["cash_available"], 8995.0)
        with self.assertRaises(mt.ManualTransactionError):  # the position is kept in EUR: a USD booking without rate would mix currencies
            mt.preview(c, {"portfolio_id": 1, "security_id": 2, "transaction_type": "BUY", "trade_date": "2026-01-06", "shares": 1, "price": 110, "currency": "USD"})
        with self.assertRaises(mt.ManualTransactionError):  # net amount does not match gross + fees
            mt.preview(c, {"portfolio_id": 1, "security_id": 2, "transaction_type": "BUY", "trade_date": "2026-01-06", "shares": 1, "price": 110, "currency": "USD",
                           "fx_rate": 1.1, "fees": 1, "net": 120})
        with self.assertRaises(mt.ManualTransactionError):  # more shares than held
            mt.preview(c, {"portfolio_id": 1, "security_id": 2, "transaction_type": "SELL", "trade_date": "2026-01-07", "shares": 11, "price": 110, "currency": "USD", "fx_rate": 1.1})

        # 4 of 10 shares to depot 2 at the average cost: 4 x 100.5 = 402
        t = mt.create(c, {"portfolio_id": 1, "target_portfolio_id": 2, "security_id": 2, "transaction_type": "TRANSFER", "trade_date": "2026-02-02", "shares": 4})
        self.assertAlmostEqual(t["cost_basis"], 402.0)
        self.assertAlmostEqual(_position(c, 1, 2)["remaining_cost_basis"], 603.0, places=6)
        self.assertAlmostEqual(_position(c, 2, 2)["remaining_cost_basis"], 402.0, places=6)
        self.assertEqual(_position(c, 2, 2)["invested_amount"], 0.0)  # a transfer is no purchase
        mt.cancel(c, t["target"]["transaction_id"], write=True)  # the counterpart goes with it
        self.assertAlmostEqual(_position(c, 1, 2)["shares"], 10.0)
        self.assertEqual(_position(c, 2, 2)["shares"], 0.0)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 1)


class DepotStrategyTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db(self.id().rsplit(".", 1)[-1])

    def tearDown(self):
        self.conn.close()

    def test_standard_own_and_consolidated(self):
        c = self.conn
        self.assertEqual(depot_strategy.config_for(c, 1), StrategyConfig())  # no row: exactly the previous standard
        self.assertEqual(depot_strategy.config_for(c, None), StrategyConfig())
        depot_strategy.save(c, 1, {"investment_goal": "Altersvorsorge", "long_term_min_pct": 0.9, "long_term_max_pct": 1.0, "swing_min_pct": 0.0, "swing_max_pct": 0.1,
                                   "minimum_cash_reserve": 5000, "max_security_weight": 0.15, "max_add_count": 0})
        cfg = depot_strategy.config_for(c, 1)
        self.assertEqual((cfg.portfolio.long_term_min_pct, cfg.sizing.minimum_cash_reserve, cfg.sizing.max_security_weight), (0.9, 5000.0, 0.15))
        self.assertEqual(depot_strategy.config_for(c, 2), StrategyConfig())  # the other depot keeps the standard
        with self.assertRaises(depot_strategy.DepotStrategyError):
            depot_strategy.save(c, 2, {"swing_min_pct": 0.5, "swing_max_pct": 0.3})
        # market values 3000 (depot 1) and 1000 (depot 2) -> weights 0.75 / 0.25
        c.execute("INSERT INTO market_snapshot(security_id, price, currency) VALUES (1, 100, 'EUR')")
        for pid, shares in ((1, 30), (2, 10)):
            c.execute("INSERT INTO portfolio_position(portfolio_id, security_id, shares, remaining_cost_basis, currency) VALUES (?, 1, ?, ?, 'EUR')", (pid, shares, shares * 90))
        total = depot_strategy.config_for(c, None)
        self.assertEqual(total.sizing.minimum_cash_reserve, 15000.0)  # 5000 + standard 10000
        self.assertAlmostEqual(total.sizing.max_security_weight, 0.1625)  # 0.75 x 0.15 + 0.25 x 0.20
        self.assertEqual(total.sizing.max_add_count, 0)  # the smallest
        with portfolio_scope.scoped(c, 1):  # the construction (and with it planner, monitoring, review) reads the depot's frame
            targets = portfolio_construction.build_composition(c)["allocation"]["targets_pct"]
        self.assertEqual([round(v) for v in targets["long_term"]], [90, 100])


if __name__ == "__main__":
    unittest.main()
