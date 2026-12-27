# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Regression tests for the RS04 historical stress phases of tools/trading/historical_stress_phases.py.

The two views must stay clearly separated and nothing may be invented for a missing history:

* view (a) ``actual_development`` replays the stored transactions and stored closes and names the gaps;
* view (b) ``hypothetical_on_current_holdings`` applies the stored window returns to today's holdings;
* a window without stored prices is reported as not reconstructible -- no substitute price, no reconstruction.
"""
from __future__ import annotations

import importlib.util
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

import historical_stress_phases as hsp  # noqa: E402
import portfolio_scope  # noqa: E402

MIGRATIONS = ("CapitalState", "CorporateActions", "FXRates", "StrategyAssignments", "SwingLifecycle",
              "CandidatePromotions", "AnalysisCases", "SecurityMasterAudit", "ValuationMetrics",
              "FundamentalsCompletion", "FundamentalsResearch", "Portfolios", "PortfolioCash",
              "PortfolioStrategies", "DropSecuritySector", "DepotStrategy")
_TMP = tempfile.TemporaryDirectory(prefix="viper-rs04-")
_SCHEMA_PATH: Path | None = None
_TODAY = "2026-12-24"


def _build_schema() -> Path:
    global _SCHEMA_PATH
    if _SCHEMA_PATH is None:
        path = Path(_TMP.name) / "schema.db"
        env = {**os.environ, "VIPER_TRADING_ROOT": _TMP.name}
        subprocess.run([sys.executable, str(TRADING / "Initialize-TradingDatabase.py"),
                        "--db-path", str(path)], check=True, capture_output=True, env=env)
        for name in MIGRATIONS:
            subprocess.run([sys.executable, str(TRADING / f"Migrate-Trading{name}.py"),
                            "--db-path", str(path), "--write"], check=True, capture_output=True, env=env)
        _SCHEMA_PATH = path
    return _SCHEMA_PATH


def _db(name: str) -> sqlite3.Connection:
    path = Path(_TMP.name) / f"{name}.db"
    shutil.copyfile(_build_schema(), path)
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("INSERT INTO portfolio(name) VALUES ('Test Depot')")  # id 1
    for sid, symbol, currency in ((1, "AAA", "EUR"), (2, "USDNAME", "USD")):
        conn.execute("INSERT INTO security(id, symbol, name, currency, asset_type) VALUES (?, ?, ?, ?, 'stock')",
                     (sid, symbol, symbol, currency))
        conn.execute("INSERT INTO market_snapshot(security_id, as_of_at, price, previous_close, currency) "
                     "VALUES (?, ?, 100.0, 100.0, ?)", (sid, _TODAY, currency))
    for day in ("2020-03-02", "2020-03-31", _TODAY):  # FX must exist at or before the window end
        conn.execute("INSERT INTO fx_rates(rate_date, base_currency, quote_currency, rate, source, fetched_at) "
                     "VALUES (?, 'EUR', 'USD', 1.0, 'ECB', ?)", (day, day))
    conn.commit()
    return conn


def _bars(conn: sqlite3.Connection, security_id: int, rows: list[tuple[str, float]]) -> None:
    for trade_date, close in rows:
        conn.execute("INSERT INTO market_data(security_id, trade_date, close, currency, fetched_at) "
                     "VALUES (?, ?, ?, 'EUR', ?)", (security_id, trade_date, close, _TODAY))
    conn.commit()


def _position(conn: sqlite3.Connection, security_id: int, shares: float = 100.0,
              cost: float = 10000.0, currency: str = "EUR") -> None:
    conn.execute("INSERT INTO portfolio_position(portfolio_id, security_id, shares, remaining_cost_basis, "
                 "realized_gain, currency, invested_amount) VALUES (1, ?, ?, ?, 0, ?, ?)",
                 (security_id, shares, cost, currency, cost))
    conn.commit()


class ViewSeparationTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db(self.id().rsplit(".", 1)[-1])
        _position(self.conn, 1, currency="EUR")
        _position(self.conn, 2)  # held in EUR, quoted in USD
        _bars(self.conn, 1, [("2020-03-02", 100.0), ("2020-03-31", 120.0)])
        _bars(self.conn, 2, [("2020-03-02", 50.0), ("2020-03-31", 40.0)])

    def tearDown(self):
        self.conn.close()

    def test_the_two_views_are_distinctly_named(self):
        out = hsp.stress_phases(self.conn, None)
        self.assertIn("actual_development", out["views"])
        self.assertIn("hypothetical_on_current_holdings", out["views"])
        self.assertNotEqual(out["views"]["actual_development"],
                            out["views"]["hypothetical_on_current_holdings"])
        self.assertEqual(sorted(p["key"] for p in out["phases"]),
                         sorted(p["key"] for p in hsp.PHASE_PRESETS))

    def test_hypothetical_view_uses_the_stored_window_return(self):
        # a series that starts inside the window only shows part of the phase: named, not used
        partial = {r["symbol"]: r for r in hsp.hypothetical_on_current_holdings(self.conn, "2020-01-01", "2020-06-30")["positions"]}
        self.assertIsNone(partial["AAA"]["return_local_pct"])
        self.assertIn("Teilfenster", partial["AAA"]["gap"])
        out = hsp.hypothetical_on_current_holdings(self.conn, "2020-03-01", "2020-03-31")
        rows = {r["symbol"]: r for r in out["positions"]}
        self.assertAlmostEqual(out["covered_value_pct"], 100.0, places=4)
        self.assertAlmostEqual(rows["AAA"]["return_local_pct"], 20.0, places=4)
        self.assertAlmostEqual(rows["USDNAME"]["return_local_pct"], -20.0, places=4)
        # today's value 10000 EUR grown by the stored return
        self.assertAlmostEqual(rows["AAA"]["hypothetical_value_today_eur"], 12000.0, places=2)
        self.assertAlmostEqual(rows["USDNAME"]["hypothetical_change_eur"], -2000.0, places=2)

    def test_missing_history_is_named_and_never_filled(self):
        out = hsp.hypothetical_on_current_holdings(self.conn, "2008-01-01", "2009-03-31")
        rows = {r["symbol"]: r for r in out["positions"]}
        self.assertEqual(rows["AAA"]["bars_in_window"], 0)
        self.assertEqual(rows["AAA"]["gap"], "keine gespeicherten Kurse im Zeitraum")
        self.assertIsNone(rows["AAA"]["return_local_pct"])
        self.assertIsNone(rows["AAA"]["hypothetical_value_today_eur"])
        self.assertEqual(out["gap_positions"], 2)
        self.assertIsNone(out["hypothetical_value_today_eur"])

    def test_actual_view_reports_the_reconstructability_of_the_window(self):
        out = hsp.actual_development(self.conn, "2008-01-01", "2009-03-31")
        self.assertEqual(out["view"], "actual_development")
        self.assertEqual(out["reconstructable"], "no")
        self.assertTrue(out["reason"])
        out2 = hsp.actual_development(self.conn, "2020-01-01", "2020-06-30")
        self.assertEqual(out2["view"], "actual_development")
        self.assertGreaterEqual(out2["days"], 0)

    def test_nothing_is_written_to_the_database(self):
        before = (self.conn.execute("SELECT COUNT(*) FROM portfolio_position").fetchone()[0],
                  self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0],
                  self.conn.execute("SELECT COUNT(*) FROM market_data").fetchone()[0])
        hsp.stress_phases(self.conn, None)
        hsp.data_coverage(self.conn, "2020-01-01", "2020-06-30")
        after = (self.conn.execute("SELECT COUNT(*) FROM portfolio_position").fetchone()[0],
                 self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0],
                 self.conn.execute("SELECT COUNT(*) FROM market_data").fetchone()[0])
        self.assertEqual(before, after)

    def test_single_depot_and_total_portfolio_use_the_same_module(self):
        total = hsp.stress_phases(self.conn, None)
        scoped = hsp.stress_phases(self.conn, 1)
        self.assertEqual(total["views"], scoped["views"])
        self.assertEqual(len(total["phases"]), len(scoped["phases"]))
        self.assertIsNone(portfolio_scope.current(self.conn))

    def test_free_window_is_checked(self):
        with self.assertRaises(ValueError):
            hsp.phase_window("2020-06-30", "2020-01-01")
        self.assertEqual(hsp.phase_window("2020-01-01", "2020-06-30"),
                         {"start": "2020-01-01", "end": "2020-06-30"})
        # a free window that every position covers is fully reconstructable
        phase = hsp.stress_phases(self.conn, None, phases=[{"key": "frei", "start": "2020-03-01", "end": "2020-03-31"}])["phases"][0]
        self.assertEqual(phase["reconstructable"], "yes")
        self.assertEqual(phase["coverage"]["covered_positions"], 2)


class RiskCockpitPayloadTest(unittest.TestCase):
    """The real payload of get_risk_scenarios reaches the page: presets, an own scenario and a free window, through the view model."""

    def test_page_and_compact_answer_from_the_real_payload(self):
        import json
        import risk_cockpit
        sys.path.insert(0, str(TRADING.parents[1]))
        from viper_ai.shared.viewmodels import risk as vm_risk
        conn = _db("cockpit")
        _position(conn, 1, currency="EUR")
        _position(conn, 2)  # held in EUR, quoted in USD
        _bars(conn, 1, [("2020-03-02", 100.0), ("2020-03-31", 120.0)])
        _bars(conn, 2, [("2020-03-02", 50.0), ("2020-03-31", 40.0)])
        own = json.dumps([{"name": "Eigen", "market_pct": -10, "fx_pct": {"USD": -10}}])
        payload = risk_cockpit.build(conn, None, scenarios=own, phase_start="2020-03-01", phase_end="2020-03-31", detail=True)
        vm = vm_risk.build_risk_view(payload).as_dict()
        self.assertTrue(vm["available"], vm["error"])
        scenarios = {row[0]: row for row in vm["scenarios"]["rows"]}
        self.assertEqual(len(scenarios), len(payload["preset_keys"]) + 1)
        # market -10 % on both positions, USD -10 % on the USD one: 10000 * 0.9 + 10000 * 0.9 * 0.9 = 17100 of 20000
        self.assertEqual(scenarios["Eigen"][3], "-2.900 €")
        self.assertEqual(scenarios["Eigen"][4], "-14,5 %")
        free = next(row for row in vm["phases"]["rows"] if row[0].startswith("Freier Zeitraum"))
        self.assertEqual(free[2], "vollständig")
        self.assertEqual(free[3], "2/2 · 100 %")
        self.assertNotIn(vm_risk.DASH, vm["kpis"][0]["value"])
        compact = json.dumps(risk_cockpit.compact(payload), default=str)
        self.assertLess(len(compact), 40000)
        conn.close()


if __name__ == "__main__":
    unittest.main()
