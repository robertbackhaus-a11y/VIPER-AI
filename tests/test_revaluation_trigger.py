# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IM05: Neubewertungs-Trigger gegen eine synthetische Datenbank.

Belegt:
  (a) eine fundamentale Veränderung erzeugt einen Auslöser,
  (b) eine reine Kurs-/Marktdatenaktualisierung erzeugt keinen,
  (c) ein Lauf legt einen Fall mit dokumentiertem ``trigger`` und ``supersedes_id`` an.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "trading"))

import analysis_store  # noqa: E402
import fundamental_monitor  # noqa: E402
import monitoring_cockpit  # noqa: E402
import revaluation_trigger  # noqa: E402
import thesis_monitor  # noqa: E402
import strategy_config  # noqa: E402


def _base_schema() -> str:
    """The real trading schema (Initialize-TradingDatabase.SCHEMA), so the snapshot path
    of ``fundamental_monitor`` finds every table it reads."""
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "tools" / "trading" / "Initialize-TradingDatabase.py"
    spec = importlib.util.spec_from_file_location("_initdb_schema", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SCHEMA


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript(_base_schema())
    conn.execute("INSERT INTO data_sources(id, name, source_type) VALUES (1, 'synthetic', 'test')")
    conn.execute("INSERT INTO security(id, symbol, name) VALUES (1, 'MSFT', 'Microsoft'), (2, 'ROG.SW', 'Sonova')")
    conn.executescript(analysis_store.SCHEMA_SQL)
    return conn


class RevaluationTriggerTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        self.conn.execute("INSERT INTO positions(security_id, shares) VALUES (1, 10.0)")

    def _finish_case(self, security_id=1, as_of="2026-01-15", fingerprint=None):
        case_id = analysis_store.create_case(self.conn, security_id=security_id, question="These?", thread_id="t",
                                             as_of=as_of, model="test")
        analysis_store.finish_case(self.conn, case_id, status="DONE", result={}, data_as_of=as_of,
                                   action="HOLD", engine_action="HOLD", confidence="medium", valid_until=None,
                                   fingerprint=fingerprint)
        return case_id

    def _fundamentals(self, security_id, period_end, revenue, net_income, filing_date=None):
        # filing_date steuert die Sichtbarkeit der Zeile zum Analysestand (analysis_engine._FUNDAMENTAL_VISIBLE_SQL)
        self.conn.execute("INSERT INTO fundamentals(security_id, period_end, period_type, currency, source_id, "
                         "filing_date, revenue, net_income) VALUES (?, ?, 'annual', 'EUR', 1, ?, ?, ?)",
                         (security_id, period_end, filing_date, revenue, net_income))

    def test_fundamental_change_creates_a_trigger(self):
        """(a) Umsatz/Ergebnis gegenüber dem letzten Analysestand ist ein Anlass."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0, "2026-01-10")
        self._fundamentals(1, "2026-06-30", 180.0, 40.0, "2026-07-10")
        found = revaluation_trigger.security_triggers(self.conn, 1)
        self.assertTrue(found["revaluate"], found["note"])
        self.assertIn("fundamental", found["kinds"])
        revenue = [t for t in found["triggers"] if t["subject"] == "revenue"]
        self.assertTrue(revenue)
        self.assertEqual((100.0, 180.0), (revenue[0]["before"], revenue[0]["after"]))
        self.assertIsNotNone(revenue[0]["threshold_pct"])

    def test_pure_price_change_creates_no_trigger(self):
        """(b) Nur neue Kursdaten sind keine fachlich relevante Veränderung."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0)
        self._fundamentals(1, "2026-06-30", 100.0, 20.0)
        for day in ("2026-07-01", "2026-07-02", "2026-07-03"):
            self.conn.execute("INSERT INTO market_data(security_id, trade_date, close) VALUES (1, ?, 100.0)", (day,))
        found = revaluation_trigger.security_triggers(self.conn, 1)
        self.assertFalse(found["revaluate"], found["triggers"])
        self.assertEqual([], revaluation_trigger.triggers(self.conn))

    def test_unchanged_fundamentals_create_no_trigger(self):
        """(b) Gleiche Fundamentaldaten ohne neue Ereignisse: kein Anlass."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0)
        self._fundamentals(1, "2026-06-30", 100.0, 20.0)
        self.assertFalse(revaluation_trigger.security_triggers(self.conn, 1)["revaluate"])

    def test_small_change_below_threshold_creates_no_trigger(self):
        """Eine minimale Umsatzänderung unterhalb des Schwellwerts ist kein Anlass."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0)
        self._fundamentals(1, "2026-06-30", 100.1, 20.0)
        self.assertFalse(revaluation_trigger.security_triggers(self.conn, 1)["revaluate"])

    def test_high_threshold_config_suppresses_the_trigger(self):
        """Der Schwellwert kommt aus strategy_config und wirkt."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0, "2026-01-10")
        self._fundamentals(1, "2026-06-30", 180.0, 40.0, "2026-07-10")
        strict = strategy_config.StrategyConfig(revaluation=strategy_config.RevaluationConfig(fundamental_change_pct=110.0))
        self.assertFalse(revaluation_trigger.security_triggers(self.conn, 1, config=strict)["revaluate"])

    def test_case_documents_trigger_and_supersedes_id(self):
        """(c) Ein Lauf schreibt den dokumentierten Anlass und den vorherigen Fall in analysis_case."""
        previous = self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0, "2026-01-10")
        self._fundamentals(1, "2026-06-30", 180.0, 40.0, "2026-07-10")
        label = revaluation_trigger.trigger_text(self.conn, 1)
        self.assertTrue(label.startswith("revaluation:"), label)
        case_id = analysis_store.create_case(self.conn, security_id=1, question="Neubewertung?", thread_id="t2",
                                             as_of="2026-07-03", model="test", trigger=label, supersedes_id=previous)
        case = analysis_store.get_case(self.conn, case_id)
        self.assertEqual(label, case["trigger"])
        self.assertEqual(previous, case["supersedes_id"])

    def test_manual_label_without_trigger(self):
        """Ohne Anlass bleibt der Anlass des Falls ``manual``."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0)
        self.assertEqual("manual", revaluation_trigger.trigger_text(self.conn, 1))

    def test_summary_counts_kinds(self):
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0, "2026-01-10")
        self._fundamentals(1, "2026-06-30", 180.0, 40.0, "2026-07-10")
        self.conn.execute("INSERT INTO news(id, security_id, published_at, title, url, publisher) "
                         "VALUES (1, 1, '2026-07-01', 'Guidance gesenkt', 'http://x/1', 'Reuters')")
        summary = revaluation_trigger.summary(self.conn)
        self.assertGreaterEqual(summary["securities"], 1)
        self.assertGreaterEqual(summary["by_kind"].get("fundamental", 0), 1)

    def test_passed_comparisons_are_not_computed_again(self):
        """F-14: the monitoring cockpit hands its IM01/IM02 rows to the triggers; the summary is counted from the trigger rows."""
        self._finish_case()
        self._fundamentals(1, "2025-12-31", 100.0, 20.0, "2026-01-10")
        self._fundamentals(1, "2026-06-30", 180.0, 40.0, "2026-07-10")
        expected = revaluation_trigger.triggers(self.conn)
        thesis_rows, fundamental_rows = thesis_monitor.compare_all(self.conn), fundamental_monitor.compare_all(self.conn)
        with mock.patch.object(revaluation_trigger.thesis_monitor, "compare_security", side_effect=AssertionError("computed again")), \
                mock.patch.object(revaluation_trigger.fundamental_monitor, "compare_security", side_effect=AssertionError("computed again")):
            rows = revaluation_trigger.triggers(self.conn, thesis_rows=thesis_rows, fundamental_rows=fundamental_rows)
        self.assertEqual([(r["security_id"], r["kinds"]) for r in rows], [(r["security_id"], r["kinds"]) for r in expected])
        self.assertEqual(revaluation_trigger.summarize(rows), revaluation_trigger.summary(self.conn))

    def test_intelligence_links_open_the_case(self):
        """F-13: the route #/analysis/<id> opens a case; without a case the link goes to the intelligence overview."""
        links = monitoring_cockpit.intelligence_links([{"security_id": 1, "symbol": "MSFT", "last_case": {"id": 7, "status": "DONE"}},
                                                       {"security_id": 2, "symbol": "ROG.SW", "last_case": None}])
        self.assertEqual([(l["case_id"], l["analysis"]) for l in links], [(7, "#/analysis/7"), (None, "#/intelligence")])


if __name__ == "__main__":
    unittest.main()
