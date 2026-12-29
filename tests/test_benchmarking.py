# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0
"""Benchmark acceptance on the USD, dividend and partial sale fixture from IR04."""

import math
import sqlite3
import tempfile
from pathlib import Path
import unittest

from tests import test_investment_review as review
import benchmarking as bm


def component(sid, weight=100, kind="price"):
    return {"id": sid, "weight": weight, "kind": kind}


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.conn = review.PerformanceAttributionTest()._prepare()
        self.addCleanup(self.conn.close)
        self.conn.execute("ALTER TABLE market_data ADD COLUMN adjusted_close REAL")
        self.conn.execute("ALTER TABLE market_data ADD COLUMN source_id INTEGER")

    def test_scopes_and_cash_flows(self):
        conn = self.conn
        bm.save(conn, 1, "2026-01-12", [component(1)])
        bm.save(conn, 2, "2026-01-12", [component(2)])
        self.assertFalse(bm.compare(conn)["available"])
        bm.save(conn, None, "2026-01-12", [component(1, 60), component(2, 40)])
        self.assertEqual(len(bm.history(conn)[0]["components"]), 2)
        bm.portfolio_scope.scope(conn, 2)
        self.assertEqual(bm.history(conn)[0]["components"], [dict(component(2), symbol="BBB")])
        self.assertEqual(bm.compare(conn, "MAX")["start"], "2026-02-02")  # first buy on a Sunday
        bm.portfolio_scope.scope(conn, 1)
        early = bm.compare(conn, "custom", "2026-01-12", "2026-06-03")
        self.assertEqual(early["spread_pp"], 0)
        self.assertEqual(early["portfolio_pct"], 20)
        result = bm.compare(conn, "MAX", detail=True)
        self.assertEqual(result["portfolio_pct"], 53.125)
        self.assertEqual(result["spread_pp"], 3.125)
        self.assertEqual(result["dividends_eur"], 12.5)
        self.assertEqual(result["net_flows_eur"], -600)
        self.assertEqual(result["contributions"]["symbol"][0]["result_eur"], 362.5)
        conn.execute("DELETE FROM market_data WHERE security_id=1 AND trade_date='2026-06-03'")
        self.assertFalse(bm.compare(conn, "custom", "2026-01-12", "2026-06-03")["available"])

    def test_switch_and_rebalancing(self):
        conn = self.conn
        days = ["2026-01-12", "2026-01-13", "2026-01-14"]
        for day, close in zip(days, [100, 110, 110]):
            conn.execute("UPDATE market_data SET close=? WHERE trade_date=? AND security_id=1", (close, day))
        conn.execute("UPDATE market_data SET adjusted_close=CASE WHEN trade_date=? THEN 60 ELSE 50 END WHERE security_id=2", (days[-1],))
        bm.save(conn, None, days[0], [component(1, 50), component(2, 50, "adjusted")])
        self.assertAlmostEqual(bm.compare(conn, "custom", days[0], days[-1])["benchmark_pct"], 15.5)
        bm.save(conn, None, days[1], [component(2, kind="adjusted")])
        self.assertAlmostEqual(bm.compare(conn, "custom", days[0], days[-1])["benchmark_pct"], 26)
        with self.assertRaises(ValueError):
            bm.save(conn, None, days[1], [component(1)])
        self.assertFalse(bm.compare(conn, "custom", "2026-01-11", days[-1])["available"])

    def test_reference_holiday_and_weekend_assignment(self):
        conn = self.conn
        days = ["2026-01-12", "2026-01-13", "2026-01-14"]
        for day, close in zip(days, [100, 120, 130]):
            conn.execute("UPDATE market_data SET close=? WHERE trade_date=? AND security_id=1", (close, day))
        conn.execute("UPDATE market_data SET close=50 WHERE security_id=2")
        conn.execute("DELETE FROM market_data WHERE security_id=2 AND trade_date=?", (days[1],))
        bm.save(conn, None, "2026-01-11", [component(2)])  # a Sunday
        result = bm.compare(conn, "custom", days[0], days[-1], detail=True)
        self.assertTrue(result["available"], result.get("reason"))
        self.assertEqual([p["date"] for p in result["series"]], [days[0], days[-1]])
        self.assertEqual(result["skipped_sessions"], 1)
        self.assertEqual(result["benchmark_pct"], 0)
        self.assertTrue(bm.compare(conn, "MAX")["available"])

    def test_web_and_read_tool(self):
        from fastapi.testclient import TestClient
        from web.app import PORTFOLIO_HEADER, create_app

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            db = Path(folder) / "benchmark.db"
            dest = sqlite3.connect(db)
            self.conn.backup(dest)
            dest.close()
            app = create_app(str(db))
            with TestClient(app, base_url="http://127.0.0.1:8765") as client:
                headers = {PORTFOLIO_HEADER: "1"}
                payload = {"since": "2026-01-12", "components": [component(1)]}
                self.assertEqual(client.post("/api/benchmarks", json=payload, headers=headers).status_code, 200)
                self.assertEqual(client.post("/api/benchmarks", json=payload, headers=headers).status_code, 422)
                result = client.get("/api/benchmark?period=MAX", headers=headers).json()
                compact = client.post("/api/read/get_benchmark", json={"period": "MAX"}, headers=headers).json()["result"]
                self.assertEqual(compact["spread_pp"], result["spread_pp"])
                self.assertNotIn("series", compact)
                self.assertFalse(client.get("/api/benchmark").json()["available"])

    def test_matched_risk(self):
        rows = [{"date": f"2026-01-{i+1:02d}", "portfolio": 100 * (0.98 if i % 2 else 1),
                 "benchmark": 100 * (0.99 if i % 2 else 1)} for i in range(21)]
        r = bm.metrics(rows)
        self.assertAlmostEqual(r["portfolio"]["drawdown_pct"], -2)
        self.assertEqual(r["portfolio"]["recovery_days"], 1)
        self.assertAlmostEqual(r["tracking_pct"], (.01 + 1/49 - 1/99) / 2 * math.sqrt(252) * 100)
        self.assertAlmostEqual(r["beta"], (.02 + 1/49) / (.01 + 1/99))
