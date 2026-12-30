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

    def test_definitions_default_and_targeted_delete(self):
        conn = self.conn
        bm.save(conn, None, "2026-01-12", [component(1)])
        bm.save(conn, None, "2026-01-13", [component(2)])
        world = bm.create_definition(conn, "Welt", [component(1, 60), component(2, 40)])
        self.assertEqual([c["symbol"] for c in world["components"]], ["AAA", "BBB"])
        with self.assertRaises(ValueError):
            bm.create_definition(conn, "Welt", [component(1)])
        self.assertEqual(bm.update_definition(conn, world["id"], name="Welt 60/40")["name"], "Welt 60/40")
        self.assertEqual(bm.set_default(conn, 1, world["id"])["id"], world["id"])
        self.assertIsNone(bm.default(conn, 2))  # a standard benchmark is never shared implicitly
        bm.delete_assignment(conn, None, "2026-01-12")
        self.assertEqual([a["since"] for a in bm.history(conn)], ["2026-01-13"])
        with self.assertRaises(ValueError):
            bm.delete_assignment(conn, None, "2026-01-12")
        bm.delete_definition(conn, world["id"])
        self.assertEqual(bm.definitions(conn), [])
        self.assertIsNone(bm.default(conn, 1))
        self.assertEqual([a["since"] for a in bm.history(conn)], ["2026-01-13"])  # history kept

    def test_temporary_comparison_keeps_the_stored_history(self):
        conn = self.conn
        bm.save(conn, None, "2026-01-12", [component(1)])
        other = bm.create_definition(conn, "Nur BBB", [component(2)])
        stored = bm.history(conn)
        result = bm.compare(conn, "MAX", definition_id=other["id"])
        self.assertTrue(result["available"], result.get("reason"))
        self.assertEqual(result["temporary"]["id"], other["id"])
        self.assertIsNone(result["active"])
        self.assertEqual(bm.history(conn), stored)
        self.assertIsNone(bm.default(conn))
        with self.assertRaises(ValueError):
            bm.compare(conn, "MAX", definition_id=999999)

    def test_total_standard_and_clearing_on_a_fresh_database(self):
        conn = self.conn
        bm.clear_default(conn, None)  # no benchmark table yet: clearing must not fail
        world = bm.create_definition(conn, "Welt", [component(1)])
        self.assertEqual(bm.set_default(conn, None, world["id"])["id"], world["id"])
        self.assertEqual(bm.default(conn)["id"], world["id"])  # the total (scope 0) is found again
        self.assertIsNone(bm.default(conn, 1))
        bm.clear_default(conn, None)
        self.assertIsNone(bm.default(conn))

    def test_invalid_input_names_the_problem(self):
        cases = [([{"id": 0, "weight": 100, "kind": "price"}], "Wertpapier wählen"),
                 ([component(1, 50), component(1, 50)], "mehrfach"),
                 ([{"id": 1, "weight": None, "kind": "price"}], "Gewicht"),
                 ([component(1, 60)], "100 %")]
        for components, text in cases:
            with self.assertRaisesRegex(ValueError, text):
                bm.create_definition(self.conn, "X", components)
        with self.assertRaisesRegex(ValueError, "Name fehlt"):
            bm.update_definition(self.conn, bm.create_definition(self.conn, "Y", [component(1)])["id"], name=5)

    def test_migration_runs_twice_and_finds_a_renamed_standard(self):
        import importlib.util
        path = Path(__file__).resolve().parent.parent / "tools" / "trading" / "Migrate-TradingBenchmarkDefinitions.py"
        spec = importlib.util.spec_from_file_location("_migrate_benchmarks", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        conn = self.conn
        conn.execute("ALTER TABLE metadata ADD COLUMN updated_at TEXT")  # the production schema has it
        conn.execute("INSERT INTO security (id, symbol, isin, name, asset_type) "
                     "VALUES (91,'SPPW','IE00BFY0GT14','SPDR MSCI World UCITS ETF','etf')")
        conn.execute("INSERT INTO market_data (security_id, trade_date, close, adjusted_close, currency) "
                     "SELECT 91, trade_date, close, close, currency FROM market_data WHERE security_id=1")
        conn.commit()
        first = migration.apply_migration(conn)
        standard = first["standard_benchmark"]
        bm.update_definition(conn, standard["id"], name="Welt (Ersatz)")  # renamed by the user
        second = migration.apply_migration(conn)
        self.assertEqual(second["standard_benchmark"]["id"], standard["id"])
        self.assertEqual(second["after"]["definitions"], 1)
        self.assertEqual(second["after"]["feature_version"], "1")

    def test_seed_standard_marks_the_substitute(self):
        conn = self.conn
        self.assertIsNone(bm.seed_standard(conn))  # no MSCI series in the fixture
        conn.execute("INSERT INTO security (id, symbol, isin, name, asset_type) "
                     "VALUES (91,'SPPW','IE00BFY0GT14','SPDR MSCI World UCITS ETF','etf')")
        self.assertIsNone(bm.seed_standard(conn))  # an ETF without adjusted quotes is no reference
        conn.execute("INSERT INTO market_data (security_id, trade_date, close, adjusted_close, currency) "
                      "SELECT 91, trade_date, close, close, currency FROM market_data WHERE security_id=1")
        etf = bm.seed_standard(conn)
        self.assertTrue(etf["substitute"])
        self.assertEqual(etf["components"][0]["symbol"], "SPPW")
        self.assertEqual(etf["components"][0]["kind"], "adjusted")
        bm.save(conn, None, "2026-01-12", [component(1)])
        self.assertEqual([a["since"] for a in bm.history(conn)], ["2026-01-12"])  # assignment untouched

    def test_web_benchmark_management(self):
        from fastapi.testclient import TestClient
        from web.app import PORTFOLIO_HEADER, create_app

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
            db = Path(folder) / "benchmark-web.db"
            dest = sqlite3.connect(db)
            self.conn.backup(dest)
            dest.close()
            app = create_app(str(db))
            with TestClient(app, base_url="http://127.0.0.1:8765") as client:
                headers = {PORTFOLIO_HEADER: "1"}
                payload = {"since": "2026-01-12", "components": [component(1)]}
                self.assertEqual(client.post("/api/benchmarks", json=payload, headers=headers).status_code, 200)
                created = client.post("/api/benchmark-definitions",
                                      json={"name": "Welt", "components": [component(1, 60), component(2, 40)]},
                                      headers=headers).json()
                self.assertTrue(created["ok"], created)
                did = created["definition"]["id"]
                renamed = client.put(f"/api/benchmark-definitions/{did}", json={"name": "Welt 60/40"}, headers=headers)
                self.assertEqual(renamed.json()["definition"]["name"], "Welt 60/40")
                standard = client.post("/api/benchmark-default", json={"benchmark_id": did}, headers=headers).json()
                self.assertEqual(standard["default"]["id"], did)
                compared = client.get(f"/api/benchmark?period=MAX&benchmark={did}", headers=headers).json()
                self.assertTrue(compared["available"], compared.get("message"))
                self.assertEqual(compared["temporary"]["id"], did)
                listed = client.get("/api/benchmarks", headers=headers).json()
                self.assertEqual([d["id"] for d in listed["definitions"]], [did])
                self.assertEqual(listed["default"]["id"], did)
                self.assertEqual(len(listed["history"]), 1)
                self.assertEqual(client.request("DELETE", "/api/benchmark-assignments",
                                               json={"since": "2026-01-12"}, headers=headers).json()["ok"], True)
                self.assertEqual(client.delete(f"/api/benchmark-definitions/{did}", headers=headers).json()["ok"], True)
                after = client.get("/api/benchmarks", headers=headers).json()
                self.assertEqual(after["definitions"], [])
                self.assertIsNone(after["default"])
                self.assertEqual(after["history"], [])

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
