# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The Watchlist table: the key figures of ``watchlist_metrics`` (risk rank, valuation, debt), the target entry price and the table through the web
endpoint.  Synthetic database built from the migrations, no network, no LLM."""

from __future__ import annotations

import math
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRADING = ROOT / "tools" / "trading"
sys.path.insert(0, str(TRADING))
sys.path.insert(0, str(ROOT))

import watchlist_admin  # noqa: E402
import watchlist_metrics  # noqa: E402
import watchlist_view  # noqa: E402

MIGRATIONS = ("CapitalState", "CorporateActions", "FXRates", "StrategyAssignments", "SwingLifecycle", "CandidatePromotions", "AnalysisCases", "SecurityMasterAudit",
              "ValuationMetrics", "FundamentalsCompletion", "FundamentalsResearch", "Portfolios", "PortfolioCash", "PortfolioStrategies", "DropSecuritySector",
              "DepotStrategy")
_TMP = tempfile.TemporaryDirectory(prefix="viper-watchlist-")
TODAY = date.today().isoformat()


def migrated_schema(folder: str) -> Path:
    path = Path(folder) / "schema.db"
    if not path.exists():
        env = {**os.environ, "VIPER_TRADING_ROOT": folder}
        subprocess.run([sys.executable, str(TRADING / "Initialize-TradingDatabase.py"), "--db-path", str(path)], check=True, capture_output=True, env=env)
        for name in MIGRATIONS:
            subprocess.run([sys.executable, str(TRADING / f"Migrate-Trading{name}.py"), "--db-path", str(path), "--write"], check=True, capture_output=True, env=env)
    return path


def fill(conn: sqlite3.Connection, stocks: int, *, days: int = 300, extra: bool = True) -> None:
    """``stocks`` stocks with ``days`` prices each, the daily swing growing with the id (id 1 calmest); with ``extra`` an ETF, a short history and
    the valuation cases (loss, net cash, negative FCF, a bank, no valuation)."""
    yahoo = conn.execute("SELECT id FROM data_sources WHERE name = 'Yahoo Finance'").fetchone()[0]
    calc = conn.execute("SELECT id FROM data_sources WHERE name = 'VIPER_CALCULATED'").fetchone()[0]
    start = date.today() - timedelta(days=days)

    def security(sid: int, asset_type: str = "stock", industry: str | None = None, prices: int = days, swing: float = 0.01) -> None:
        conn.execute("INSERT INTO security(id, symbol, isin, name, currency, asset_type, industry) VALUES (?, ?, ?, ?, 'USD', ?, ?)",
                     (sid, f"S{sid}", f"US{sid:09d}0", f"Firma {sid}", asset_type, industry))
        conn.execute("INSERT INTO watchlist(security_id, status) VALUES (?, 'WATCH')", (sid,))
        price = 100.0
        for day in range(prices):
            price *= 1 + (swing if day % 2 else -swing)
            conn.execute("INSERT INTO market_data(security_id, source_id, trade_date, close, adjusted_close, currency) VALUES (?, ?, ?, ?, ?, 'USD')",
                         (sid, yahoo, (start + timedelta(days=day)).isoformat(), round(price, 4), round(price * 0.9, 4)))

    def valuation(sid: int, **values) -> None:
        row = {"pe_ttm": 20.0, "fcf_yield_pct": 5.0, "net_income_ttm": 10.0, "total_debt": 100.0, "cash": 20.0, "free_cash_flow_ttm": 40.0, **values}
        conn.execute("INSERT INTO valuation_metrics(security_id, as_of_date, price_currency, pe_ttm, fcf_yield_pct, net_income_ttm, total_debt, cash, free_cash_flow_ttm,"
                     " source_id, calculated_at) VALUES (?, ?, 'USD', ?, ?, ?, ?, ?, ?, ?, ?)",
                     (sid, TODAY, row["pe_ttm"], row["fcf_yield_pct"], row["net_income_ttm"], row["total_debt"], row["cash"], row["free_cash_flow_ttm"], calc, TODAY))

    for sid in range(1, stocks + 1):
        security(sid, swing=0.002 * sid)
        valuation(sid)
    if extra:
        security(901, asset_type="ETF", swing=0.001)
        security(902, prices=100)
        security(903, industry="Banks - Diversified")
        valuation(903)
        security(904)
        valuation(904, pe_ttm=None, net_income_ttm=-5.0)
        security(905)
        valuation(905, total_debt=10.0, cash=20.0)
        security(906)
        valuation(906, free_cash_flow_ttm=-5.0, fcf_yield_pct=None)
        security(907)  # no valuation row


class WatchlistTableTest(unittest.TestCase):
    def setUp(self):
        self.db = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.db"
        shutil.copyfile(migrated_schema(_TMP.name), self.db)
        self.conn = sqlite3.connect(self.db, isolation_level=None)
        self.addCleanup(self.conn.close)

    def metrics(self):
        ids = [r[0] for r in self.conn.execute("SELECT security_id FROM watchlist")]
        return watchlist_metrics.compute(self.conn, ids, TODAY)

    def test_risk_rank_over_the_stocks_of_the_whole_watchlist(self):
        fill(self.conn, 25)
        m = self.metrics()
        rated = [sid for sid, item in m.items() if item["risk"] is not None]
        self.assertEqual(30, len(rated), "25 stocks + bank, loss, net cash, negative FCF, no valuation; not the ETF, not the short history")
        self.assertEqual(round(100 / 30), m[1]["risk"], "the calmest stock gets place 1")
        self.assertEqual(100, max(m[sid]["risk"] for sid in rated))
        self.assertEqual((None, "ETF"), (m[901]["risk"], m[901]["na"]["risk"]))
        self.assertEqual((None, None, "VOL_HISTORY"), (m[902]["risk"], m[902]["volatility_pct"], m[902]["na"]["risk"]))
        self.assertIsNotNone(m[902]["to_high_pct"], "100 prices are enough for the distance to the high")
        self.assertLessEqual(m[1]["to_high_pct"], 0)

    def test_fewer_than_20_stocks_show_only_the_volatility(self):
        fill(self.conn, 10, extra=False)
        m = self.metrics()
        self.assertTrue(all(i["risk"] is None and i["na"]["risk"] == "FEW_STOCKS" and i["volatility_pct"] for i in m.values()))

    def test_price_is_the_unadjusted_close_with_date_and_currency(self):
        fill(self.conn, 1, extra=False)
        close, day = self.conn.execute("SELECT close, trade_date FROM market_data WHERE security_id = 1 ORDER BY trade_date DESC LIMIT 1").fetchone()
        item = self.metrics()[1]
        self.assertEqual((close, day, "USD"), (item["price"], item["price_date"], item["price_currency"]))

    def test_valuation_cases(self):
        fill(self.conn, 1)
        m = self.metrics()
        self.assertEqual((20.0, 5.0, 2.0, TODAY), (m[1]["pe"], m[1]["fcf_yield_pct"], m[1]["debt_years"], m[1]["valuation_date"]))
        self.assertEqual((None, "LOSS"), (m[904]["pe"], m[904]["na"]["pe"]))
        self.assertEqual((None, "NET_CASH"), (m[905]["debt_years"], m[905]["na"]["debt_years"]))
        self.assertEqual((None, "NO_FCF", "NO_FCF_YIELD"), (m[906]["debt_years"], m[906]["na"]["debt_years"], m[906]["na"]["fcf_yield_pct"]))
        self.assertEqual((None, "FINANCIAL"), (m[903]["debt_years"], m[903]["na"]["debt_years"]))
        self.assertEqual(20.0, m[903]["pe"], "a bank keeps its P/E")
        self.assertEqual({"pe": "NO_VALUATION", "fcf_yield_pct": "NO_VALUATION", "debt_years": "NO_VALUATION"},
                         {k: m[907]["na"][k] for k in ("pe", "fcf_yield_pct", "debt_years")})

    def test_target_entry_set_change_clear_and_invalid(self):
        fill(self.conn, 1, extra=False)
        before = self.conn.execute("SELECT status, priority, notes FROM watchlist WHERE security_id = 1").fetchone()
        r = watchlist_admin.set_watchlist_target_entry(self.conn, 1, "12,5")
        self.assertEqual(("TARGET_ENTRY_SET", True, 12.5), (r["result"], r["changed"], r["target_entry"]))
        self.assertEqual("TARGET_ENTRY_SET", watchlist_admin.set_watchlist_target_entry(self.conn, 1, 13.25)["result"])
        self.assertFalse(watchlist_admin.set_watchlist_target_entry(self.conn, 1, "13.25")["changed"])
        for bad in (0, -1, "abc", float("nan"), math.inf, True, [1]):
            self.assertEqual("INVALID_TARGET_ENTRY", watchlist_admin.set_watchlist_target_entry(self.conn, 1, bad)["result"], bad)
        self.assertEqual(13.25, self.conn.execute("SELECT target_entry FROM watchlist WHERE security_id = 1").fetchone()[0])
        self.assertEqual("NOT_FOUND", watchlist_admin.set_watchlist_target_entry(self.conn, 99, 5)["result"])
        self.assertTrue(watchlist_admin.set_watchlist_target_entry(self.conn, 1, None)["changed"])
        self.assertEqual((None, *before), self.conn.execute("SELECT target_entry, status, priority, notes FROM watchlist WHERE security_id = 1").fetchone())

    def test_100_entries_arrive_complete_in_pages_below_the_size_budget(self):
        fill(self.conn, 93)
        self.conn.execute("UPDATE watchlist SET target_entry = 50.0, priority = 3")
        rows = watchlist_view.load_rows(self.conn, TODAY)
        view = watchlist_view.build_watchlist(rows=rows, ranking=[], decisions=[], engine={}, mi=None, metrics=self.metrics())
        seen, offset = [], 0
        while offset is not None:
            answer = watchlist_view.query_watchlist(view, limit=200, table=True, offset=offset)
            self.assertLess(len(watchlist_view._text(answer)), watchlist_view.RESPONSE_CHAR_BUDGET)
            seen += [r["security_id"] for r in answer["rows"]]
            offset = answer["next_offset"]
        self.assertEqual(sorted(r["security_id"] for r in rows), sorted(seen))
        self.assertEqual(100, len(set(seen)))


if __name__ == "__main__":
    unittest.main()
