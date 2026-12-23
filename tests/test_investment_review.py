# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""IR02/IR03: the reconstructed historical investment decisions and the development of the investment theses
(read-only, in-memory database)."""

import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "trading"))

import json  # noqa: E402

import investment_review  # noqa: E402


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE security (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT, isin TEXT, wkn TEXT,
            name TEXT, exchange TEXT, currency TEXT, country TEXT, asset_type TEXT, industry TEXT,
            active INTEGER DEFAULT 1, created_at TEXT, updated_at TEXT);
        CREATE TABLE portfolio (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, base_currency TEXT,
            active INTEGER DEFAULT 1);
        CREATE TABLE transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER,
            security_id INTEGER, transaction_type TEXT, transaction_date TEXT, shares REAL,
            price REAL, currency TEXT, amount REAL, fees REAL, taxes REAL, broker TEXT);
        CREATE TABLE fx_rates (id INTEGER PRIMARY KEY AUTOINCREMENT, rate_date TEXT, base_currency TEXT,
            quote_currency TEXT, rate REAL, source TEXT, fetched_at TEXT);
        CREATE TABLE portfolio_position (id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER,
            security_id INTEGER, quantity REAL, avg_cost REAL, currency TEXT,
            shares REAL, remaining_cost_basis REAL, invested_amount REAL, realized_gain REAL,
            first_transaction_at TEXT, last_transaction_at TEXT, transaction_count INTEGER,
            updated_at TEXT);
        CREATE TABLE market_data (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER,
            trade_date TEXT, open REAL, high REAL, low REAL, close REAL, volume REAL, currency TEXT);
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE strategy_assignment (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER,
            portfolio_id INTEGER, strategy_type TEXT, effective_from TEXT, effective_to TEXT,
            source TEXT, rationale TEXT);
        CREATE TABLE swing_campaign (id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER,
            strategy_assignment_id INTEGER, portfolio_id INTEGER, opened_at TEXT, closed_at TEXT,
            status TEXT, original_quantity REAL, reference_avg_cost REAL, reference_currency TEXT,
            source TEXT, rationale TEXT);
        CREATE TABLE swing_campaign_event (id INTEGER PRIMARY KEY AUTOINCREMENT, campaign_id INTEGER,
            event_type TEXT, event_at TEXT, quantity REAL, price REAL, currency TEXT,
            transaction_id INTEGER, source TEXT, notes TEXT);
        CREATE TABLE analysis_case (
            id INTEGER PRIMARY KEY AUTOINCREMENT, security_id INTEGER NOT NULL, portfolio_id INTEGER,
            question TEXT NOT NULL, status TEXT NOT NULL, trigger TEXT NOT NULL DEFAULT 'manual',
            thread_id TEXT NOT NULL UNIQUE, supersedes_id INTEGER, as_of TEXT NOT NULL,
            data_as_of TEXT, model TEXT, action TEXT, engine_action TEXT, confidence TEXT,
            valid_until TEXT, fingerprint_json TEXT, result_json TEXT, error TEXT,
            created_at TEXT NOT NULL, finished_at TEXT);
        CREATE TABLE analysis_step (
            id INTEGER PRIMARY KEY AUTOINCREMENT, case_id INTEGER NOT NULL, node TEXT NOT NULL,
            kind TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, output_json TEXT,
            error TEXT);
    """
    )
    return conn


class InvestmentReviewTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        cur = self.conn.cursor()
        cur.execute("INSERT INTO portfolio (id, name, base_currency) VALUES (1, 'Alpha', 'EUR'), (2, 'Beta', 'EUR')")
        for security_id, symbol, name in ((1, "AAA", "Alpha Corp"), (2, "BBB", "Beta Corp")):
            cur.execute("INSERT INTO security (id, symbol, name, currency, asset_type, industry, active) "
                        "VALUES (?, ?, ?, 'USD', 'stock', 'IND', 1)", (security_id, symbol, name))
        cur.execute("INSERT INTO fx_rates (rate_date, base_currency, quote_currency, rate, source, fetched_at) "
                    "VALUES ('2026-01-01', 'EUR', 'USD', 0.5, 'ECB', '2026-01-01'), "
                    "       ('2026-01-01', 'USD', 'EUR', 2.0, 'ECB', '2026-01-01')")
        cur.execute("INSERT INTO metadata (key, value) VALUES ('portfolio_strategy_schema_version', '1')")
        # AAA in depot 1: buy, top-up, partial sale, full sale, re-entry
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, "
                    "shares, price, currency, amount, fees, taxes) VALUES "
                    "(1, 1, 'BUY', '2026-01-10', 20.0, 100.0, 'USD', 2000.0, 5.0, 0.0), "
                    "(1, 1, 'BUY', '2026-03-02', 10.0, 110.0, 'USD', 1100.0, 0.0, 0.0), "
                    "(1, 1, 'SELL', '2026-06-01', 10.0, 120.0, 'USD', 1200.0, 0.0, 1.0), "
                    "(1, 1, 'SELL', '2026-08-01', 20.0, 130.0, 'USD', 2600.0, 0.0, 0.0), "
                    "(1, 1, 'BUY', '2026-09-01', 5.0, 140.0, 'USD', 700.0, 0.0, 0.0), "
                    "(1, 1, 'DIVIDEND', '2026-07-15', 0.0, 0.0, 'USD', 25.0, 0.0, 0.0)")
        # BBB in depot 2: bought without any preceding analysis -> not assignable
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, "
                    "shares, price, currency, amount) VALUES (2, 2, 'BUY', '2026-02-01', 10.0, 50.0, 'USD', 500.0)")
        # analysis cases for AAA: one before the first buy (BUY), one after the full sale (SELL)
        cur.execute("INSERT INTO analysis_case (id, security_id, portfolio_id, question, status, thread_id, "
                    "as_of, data_as_of, engine_action, action, created_at, finished_at) VALUES "
                    "(1, 1, 1, 'Kaufen?', 'DONE', 't1', '2026-01-05', '2026-01-04', 'BUY', 'BUY', '2026-01-05', '2026-01-05'), "
                    "(2, 1, 1, 'Halten?', 'DONE', 't2', '2026-07-01', '2026-06-30', 'SELL', 'SELL', '2026-07-01', '2026-07-01')")

    def _sequences(self):
        return investment_review.decision_sequences(self.conn)

    def test_decision_sequence_kinds_and_state(self):
        rows = self._sequences()
        aaa = next(r for r in rows if r["symbol"] == "AAA")
        self.assertEqual(aaa["portfolio"], "Alpha")
        self.assertEqual(aaa["state"], "offen")  # the re-entry left an open position
        self.assertEqual(aaa["shares"], 5.0)
        self.assertEqual([e["kind"] for e in aaa["events"]],
                         ["erstkauf", "aufstockung", "teilverkauf", "dividende", "vollstaendiger_verkauf", "wiedereinstieg"])
        self.assertEqual([e["shares_after"] for e in aaa["events"]], [20.0, 30.0, 20.0, 20.0, 0.0, 5.0])
        self.assertEqual(aaa["counts"]["vollstaendiger_verkauf"], 1)
        self.assertEqual(aaa["counts"]["teilverkauf"], 1)
        self.assertEqual(aaa["counts"]["wiedereinstieg"], 1)
        self.assertEqual(aaa["first_decision"], {"date": "2026-01-10", "kind": "erstkauf"})

    def test_recommendation_is_kept_apart_from_the_decision(self):
        aaa = next(r for r in self._sequences() if r["symbol"] == "AAA")
        first, last = aaa["events"][0], aaa["events"][-1]
        # the case before the first buy recommended BUY -> the decision followed it
        self.assertEqual(first["recommendation"]["case"]["engine_action"], "BUY")
        self.assertEqual(first["deviation"], "empfehlung_umgesetzt")
        # the case before the re-entry recommended SELL -> the decision went against it
        self.assertEqual(last["recommendation"]["case"]["engine_action"], "SELL")
        self.assertEqual(last["deviation"], "gegenreichtung")
        # the partial sale after the BUY case went against the recommendation
        self.assertEqual(aaa["events"][2]["deviation"], "gegenreichtung")
        self.assertEqual(aaa["thesis"]["status"], "zugeordnet")
        self.assertEqual(aaa["thesis"]["case_id"], 1)
        self.assertEqual(aaa["thesis"]["later_case_ids"], [2])

    def test_unassignable_transaction_is_reported_not_guessed(self):
        bbb = next(r for r in self._sequences() if r["symbol"] == "BBB")
        self.assertEqual(bbb["thesis"]["status"], investment_review.UNASSIGNABLE)
        self.assertIsNone(bbb["thesis"]["case_id"])
        self.assertIn("Datenlücke", bbb["thesis"]["reason"])
        self.assertEqual(bbb["events"][0]["deviation"], investment_review.UNASSIGNABLE)
        self.assertTrue(any("ohne vorhergehende Analyse" in g for g in bbb["data_gaps"]))

    def test_review_aggregates_and_scopes(self):
        whole = investment_review.review(self.conn)
        self.assertEqual(whole["securities"], 2)
        self.assertEqual(whole["portfolio"], "Gesamt")
        self.assertEqual({r["symbol"] for r in whole["sequences"]}, {"AAA", "BBB"})
        self.assertEqual(len(whole["unassignable"]), 1)
        self.assertEqual(whole["unassignable"][0]["symbol"], "BBB")
        self.assertEqual(whole["deviations"]["gegenreichtung"], 2)
        # erstkauf + aufstockung folgen dem BUY-Case, der vollständige Verkauf dem SELL-Case
        self.assertEqual(whole["deviations"]["empfehlung_umgesetzt"], 3)
        self.assertEqual([l["case_id"] for l in whole["links"]], [1])
        # one depot only
        one = investment_review.review(self.conn, 1)
        self.assertEqual(one["portfolio"], "Alpha")
        self.assertEqual([r["symbol"] for r in one["sequences"]], ["AAA"])
        # a time filter drops the re-entry
        filtered = investment_review.review(self.conn, 1, until="2026-08-31")
        kinds = [e["kind"] for e in filtered["sequences"][0]["events"]]
        self.assertNotIn("wiedereinstieg", kinds)

    def test_find_security_uses_the_alias_index(self):
        found = investment_review.find_security(self.conn, "AAA")
        self.assertEqual([r["security_id"] for r in found], [1])
        self.assertEqual(investment_review.find_security(self.conn, "does-not-exist"), [])

    def test_module_writes_nothing(self):
        before = self.conn.execute("SELECT count(*) FROM transactions").fetchone()[0]
        investment_review.review(self.conn)
        investment_review.decision_sequences(self.conn, 1)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM transactions").fetchone()[0], before)
        self.assertEqual(self.conn.execute("PRAGMA query_only").fetchone()[0], 0)


def _hypothesis_result(thesis: str, assumptions: list[str], action: str = "HOLD") -> str:
    """A stored case result as the engine writes it: the hypothesis block plus the review proposal."""
    return json.dumps({
        "hypothesis": {"thesis": thesis, "counter_thesis": "Gegenthese: " + thesis,
                       "assumptions": assumptions, "evidence_for": [], "evidence_against": [],
                       "uncertainty": [], "data_gaps": []},
        "review": {"action": action},
    })


class ThesisDevelopmentTest(unittest.TestCase):
    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        cur = self.conn.cursor()
        cur.execute("INSERT INTO portfolio (id, name, base_currency) VALUES (1, 'Alpha', 'EUR'), (2, 'Beta', 'EUR')")
        for security_id, symbol in ((1, "AAA"), (2, "BBB")):
            cur.execute("INSERT INTO security (id, symbol, name, currency, asset_type, industry, active) "
                        "VALUES (?, ?, ?, 'USD', 'stock', 'IND', 1)", (security_id, symbol, symbol + " Corp"))
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, "
                    "shares, price, currency, amount) VALUES (1, 1, 'BUY', '2026-01-10', 20.0, 100.0, 'USD', 2000.0), "
                    "(2, 2, 'BUY', '2026-02-01', 10.0, 50.0, 'USD', 500.0)")
        # AAA: the original thesis and one revaluation that supersedes it
        cur.execute("INSERT INTO analysis_case (id, security_id, portfolio_id, question, status, thread_id, "
                    "supersedes_id, as_of, data_as_of, engine_action, action, fingerprint_json, result_json, "
                    "created_at, finished_at) VALUES "
                    "(1, 1, 1, 'Kaufen?', 'DONE', 't1', NULL, '2026-01-05', '2026-01-04', 'BUY', 'BUY', ?, ?, '2026-01-05', '2026-01-05'), "
                    "(2, 1, 1, 'Halten?', 'DONE', 't2', 1, '2026-07-01', '2026-06-30', 'HOLD', 'HOLD', ?, ?, '2026-07-01', '2026-07-01')",
                    (json.dumps({"market_data": "2026-01-02", "news": 1, "events": 0, "shares": 0.0,
                                 "engine_action": "BUY", "fundamentals": 1, "valuation": 1}),
                     _hypothesis_result("Wachstum intakt", ["fundamental:revenue_yoy_growth_pct steigt",
                                                             "valuation:pe_forward bleibt moderat"]),
                     json.dumps({"market_data": "2026-06-30", "news": 5, "events": 0, "shares": 20.0,
                                 "engine_action": "HOLD", "fundamentals": 2, "valuation": 2}),
                     _hypothesis_result("Wachstum intakt, Bewertung hoeher", ["fundamental:revenue_yoy_growth_pct steigt"], "HOLD")))

    def _development(self, symbol="AAA", portfolio_id=None):
        rows = investment_review.thesis_development(self.conn, portfolio_id)
        return next(r for r in rows if r["symbol"] == symbol)

    def test_original_thesis_and_supersedes_chain(self):
        row = self._development()
        self.assertEqual(row["original"]["case_id"], 1)
        self.assertEqual(row["original"]["role"], "urspruengliche These")
        self.assertIsNone(row["original"]["supersedes_id"])
        self.assertEqual(row["original"]["thesis"], "Wachstum intakt")
        self.assertEqual(row["original"]["counter_thesis"], "Gegenthese: Wachstum intakt")
        self.assertEqual([r["case_id"] for r in row["revaluations"]], [2])
        self.assertEqual(row["revaluations"][0]["supersedes_id"], 1)
        self.assertEqual(row["revaluations"][0]["role"], "Neubewertung")
        self.assertEqual(row["status"], "relevant")  # the revaluation changed substantive fingerprint keys

    def test_assumptions_are_marked_verifiable_or_not(self):
        row = self._development()
        self.assertEqual(len(row["assumptions"]), 2)
        for assumption in row["assumptions"]:
            self.assertIn(assumption["status"], ("bestaetigt", "widerlegt", "nicht ueberpruefbar"))
            # the evidence keys an assumption names are not part of the stored fingerprint -> not verifiable from the history
            self.assertEqual(assumption["status"], "nicht ueberpruefbar")
            self.assertTrue(assumption["evidence_keys"])
            self.assertTrue(assumption["missing_keys"])

    def test_missing_intermediate_stand_is_reported_as_data_gap(self):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM analysis_case WHERE id = 2")
        row = self._development()
        self.assertEqual(row["revaluations"], [])
        self.assertIn("kein Zwischenstand: nur der urspruengliche Stand ist vorhanden", row["data_gaps"])
        self.assertEqual(row["portfolio_suitability"]["note"], "kein spaeterer Stand: nicht ueberpruefbar")
        # a security without any finished case has no thesis at all
        bbb = self._development("BBB")
        self.assertEqual(bbb["status"], "keine_these")
        self.assertIsNone(bbb["original"])
        self.assertIn("kein abgeschlossener Analysefall", bbb["data_gaps"][0])

    def test_unchanged_thesis_is_recognised(self):
        cur = self.conn.cursor()
        cur.execute("UPDATE analysis_case SET fingerprint_json = ?, engine_action = 'BUY', action = 'BUY' WHERE id = 2",
                    (json.dumps({"market_data": "2026-01-02", "news": 1, "events": 0, "shares": 0.0,
                                 "engine_action": "BUY", "fundamentals": 1, "valuation": 1}),))
        row = self._development()
        self.assertEqual(row["status"], "unchanged")
        self.assertFalse(row["portfolio_suitability"]["changed"])
        self.assertEqual([c["key"] for c in row["changes"] if c["kind"] == "substantive"], [])

    def test_scoping_and_review_integration(self):
        self.assertEqual([r["symbol"] for r in investment_review.thesis_development(self.conn, 1)], ["AAA"])
        self.assertEqual([r["symbol"] for r in investment_review.thesis_development(self.conn, 2)], ["BBB"])
        whole = investment_review.review(self.conn)
        self.assertEqual({r["symbol"] for r in whole["thesis_development"]}, {"AAA", "BBB"})
        self.assertEqual(len(investment_review.review(self.conn, 1)["thesis_development"]), 1)

    def test_time_filter_drops_later_stands(self):
        row = next(r for r in investment_review.thesis_development(self.conn, 1, until="2026-03-31")
                   if r["symbol"] == "AAA")
        self.assertEqual(row["revaluations"], [])
        self.assertIn("kein Zwischenstand: nur der urspruengliche Stand ist vorhanden", row["data_gaps"])


class PerformanceAttributionTest(unittest.TestCase):
    """IR04: performance and contribution analysis (read-only, in-memory database)."""

    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        cur = self.conn.cursor()
        cur.execute("INSERT INTO portfolio (id, name, base_currency) VALUES (1, 'Alpha', 'EUR'), (2, 'Beta', 'EUR')")
        for security_id, symbol, industry in ((1, "AAA", "Technology"), (2, "BBB", "Healthcare")):
            cur.execute("INSERT INTO security (id, symbol, name, currency, asset_type, industry, active) "
                        "VALUES (?, ?, ?, 'USD', 'stock', ?, 1)", (security_id, symbol, symbol + " Corp", industry))
        # 1 EUR = 2 USD; the resolver only uses a rate that is at most FXConfig.fx_max_age_days
        # old, so every valuation day needs its own ECB rate
        cur.execute("INSERT INTO fx_rates (rate_date, base_currency, quote_currency, rate, source, fetched_at) "
                    "VALUES ('2026-01-01', 'EUR', 'USD', 2.0, 'ECB', '2026-01-01'), "
                    "       ('2026-01-01', 'USD', 'EUR', 0.5, 'ECB', '2026-01-01')")
        cur.executemany("INSERT INTO fx_rates (rate_date, base_currency, quote_currency, rate, source, fetched_at) "
                        "VALUES (?, 'EUR', 'USD', ?, 'ECB', ?)",
                        [(day, 2.0, day) for day in ("2026-01-10", "2026-06-01", "2026-07-15", "2026-09-30")])
        cur.execute("INSERT INTO metadata (key, value) VALUES ('portfolio_strategy_schema_version', '1')")
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, "
                    "shares, price, currency, amount, fees, taxes) VALUES "
                    "(1, 1, 'BUY', '2026-01-10', 20.0, 100.0, 'USD', 2000.0, 0.0, 0.0), "
                    "(1, 1, 'SELL', '2026-06-01', 10.0, 120.0, 'USD', 1200.0, 0.0, 0.0), "
                    "(1, 1, 'DIVIDEND', '2026-07-15', 0.0, 0.0, 'USD', 25.0, 0.0, 0.0), "
                    "(2, 2, 'BUY', '2026-02-01', 10.0, 50.0, 'USD', 500.0, 0.0, 0.0)")
        # stored position accounting of the partial sale (realized) and the remaining shares
        cur.execute("INSERT INTO portfolio_position (portfolio_id, security_id, shares, avg_cost, currency, "
                    "remaining_cost_basis, invested_amount, realized_gain, last_transaction_at) "
                    "VALUES (1, 1, 10.0, 100.0, 'USD', 1000.0, 2000.0, 200.0, '2026-06-01')")
        cur.execute("INSERT INTO strategy_assignment (security_id, portfolio_id, strategy_type, effective_from, source) "
                    "VALUES (1, 1, 'long_term', '2026-01-01', 'test'), (2, 2, 'swing', '2026-01-01', 'test')")
        cur.execute("INSERT INTO market_data (security_id, trade_date, close, currency) VALUES "
                    "(1, '2026-01-09', 98.0, 'USD'), (1, '2026-01-10', 100.0, 'USD'), "
                    "(1, '2026-06-01', 120.0, 'USD'), (1, '2026-09-30', 150.0, 'USD'), "
                    "(2, '2026-02-01', 50.0, 'USD'), (2, '2026-09-30', 55.0, 'USD')")

    def _attribution(self, **kwargs):
        return investment_review.performance_attribution(self.conn, **kwargs)

    def test_realized_partial_sale_and_unrealized_remainder(self):
        row = next(r for r in self._attribution(portfolio_id=1)["positions"] if r["symbol"] == "AAA")
        self.assertEqual(row["realized_eur"], 200.0)
        self.assertEqual(row["cost_basis_eur"], 1000.0)
        self.assertEqual(row["shares_at_decision"], 20.0)
        self.assertEqual(row["decision_date"], "2026-01-10")
        self.assertEqual(row["dividends_eur"], 12.5)  # 25 USD at 2.0 USD/EUR
        self.assertIsNotNone(row["result_eur"])
        self.assertEqual(row["unrealized_eur"], row["result_eur"] - row["realized_eur"])

    def test_currency_effect_is_reported_separately(self):
        row = next(r for r in self._attribution(portfolio_id=1)["positions"] if r["symbol"] == "AAA")
        self.assertIsNotNone(row["fx_effect_eur"])
        self.assertTrue(row["fx_effect_basis"])

    def test_long_term_and_swing_contributions_are_separated(self):
        whole = self._attribution()
        self.assertEqual(whole["by_strategy_summary"]["long_term"]["positions"], 1)
        self.assertEqual(whole["by_strategy_summary"]["swing"]["positions"], 1)
        self.assertEqual([g["group"] for g in whole["by_strategy"]["long_term"]], ["long_term"])
        self.assertEqual([g["group"] for g in whole["by_strategy"]["swing"]], ["swing"])
        self.assertEqual({g["group"] for g in whole["by_sector"]}, {"Technology", "Healthcare"})

    def test_no_look_ahead_valuation(self):
        row = next(r for r in self._attribution(portfolio_id=1, until="2026-06-30")["positions"]
                   if r["symbol"] == "AAA")
        later = next(r for r in self._attribution(portfolio_id=1)["positions"] if r["symbol"] == "AAA")
        self.assertLessEqual(row["price_return_pct_local"], later["price_return_pct_local"])
        self.assertLessEqual(row["result_eur"], later["result_eur"])

    def test_scoping_and_data_gaps(self):
        self.assertEqual([r["symbol"] for r in self._attribution(portfolio_id=1)["positions"]], ["AAA"])
        self.assertEqual({r["symbol"] for r in self._attribution()["positions"]}, {"AAA", "BBB"})
        row = next(r for r in self._attribution(portfolio_id=2)["positions"] if r["symbol"] == "BBB")
        self.assertEqual(row["strategy_bucket"], "swing")
        self.assertTrue(any("keine gespeicherte Position" in g for g in row["data_gaps"]))


def _fingerprint() -> str:
    """A complete stored fingerprint: the analysis had market data, fundamentals and a valuation stand."""
    return json.dumps({"market_data": "2026-01-02", "news": 1, "events": 0, "shares": 0.0,
                       "engine_action": "SELL", "fundamentals": 1, "valuation": 1})


class DecisionQualityTest(unittest.TestCase):
    """IR05: decision quality, kept strictly separate from the later financial result (read-only, in-memory database)."""

    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        cur = self.conn.cursor()
        cur.execute("INSERT INTO portfolio (id, name, base_currency) VALUES (1, 'Alpha', 'EUR'), (2, 'Beta', 'EUR')")
        for security_id, symbol in ((1, "AAA"), (2, "BBB"), (3, "CCC"), (4, "DDD")):
            cur.execute("INSERT INTO security (id, symbol, name, currency, asset_type, industry, active) "
                        "VALUES (?, ?, ?, 'USD', 'stock', 'IND', 1)", (security_id, symbol, symbol + " Corp"))
        cur.execute("INSERT INTO metadata (key, value) VALUES ('portfolio_strategy_schema_version', '1')")
        # three buys that go against the stored engine recommendation (SELL) -> a pattern over three decisions
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, "
                    "shares, price, currency, amount) VALUES "
                    "(1, 1, 'BUY', '2026-01-10', 10.0, 100.0, 'USD', 1000.0), "
                    "(1, 2, 'BUY', '2026-02-10', 10.0, 100.0, 'USD', 1000.0), "
                    "(1, 3, 'BUY', '2026-03-10', 10.0, 100.0, 'USD', 1000.0), "
                    "(2, 2, 'BUY', '2026-02-01', 10.0, 100.0, 'USD', 1000.0), "
                    "(2, 4, 'BUY', '2026-04-01', 10.0, 100.0, 'USD', 1000.0)")
        cur.execute("INSERT INTO analysis_case (id, security_id, portfolio_id, question, status, thread_id, "
                    "as_of, data_as_of, engine_action, action, fingerprint_json, created_at, finished_at) VALUES "
                    "(1, 1, 1, 'Kaufen?', 'DONE', 't1', '2026-01-05', '2026-01-04', 'SELL', 'SELL', ?, "
                    "'2026-01-05', '2026-01-05'), "
                    "(2, 2, 1, 'Kaufen?', 'DONE', 't2', '2026-02-05', '2026-02-04', 'SELL', 'SELL', ?, "
                    "'2026-02-05', '2026-02-05'), "
                    "(3, 3, 1, 'Kaufen?', 'DONE', 't3', '2026-03-05', '2026-03-04', 'SELL', 'SELL', ?, "
                    "'2026-03-05', '2026-03-05')", (_fingerprint(), _fingerprint(), _fingerprint()))
        cur.execute("INSERT INTO strategy_assignment (security_id, portfolio_id, strategy_type, effective_from, source) "
                    "VALUES (1, 1, 'long_term', '2026-01-01', 'test')")

    def _review(self, **kwargs):
        return investment_review.decision_quality_review(self.conn, **kwargs)

    def _decision(self, symbol, date=None):
        rows = [d for d in self._review()["decisions"] if d["symbol"] == symbol]
        return next(d for d in rows if date is None or d["date"] == date)

    def _criterion(self, decision, name):
        return next(c for c in decision["criteria"] if c["criterion"] == name)

    def test_traceable_decision_is_documented_criterion_by_criterion(self):
        decision = self._decision("AAA")
        self.assertEqual(decision["kind"], "erstkauf")
        self.assertEqual(decision["deviation"], "gegenreichtung")  # the engine said SELL, the decision bought
        self.assertEqual(self._criterion(decision, "vorhandene_analyse")["status"], "erfuellt")
        self.assertEqual(self._criterion(decision, "vorhandene_analyse")["beleg"]["case_id"], 1)
        self.assertEqual(self._criterion(decision, "bewertungslage")["status"], "erfuellt")
        self.assertEqual(self._criterion(decision, "abweichung_zu_empfehlung")["status"], "nicht_erfuellt")
        self.assertEqual(self._criterion(decision, "strategiezuordnung")["status"], "erfuellt")
        self.assertEqual(self._criterion(decision, "kampagnenstatus")["status"], "nicht_zutreffbar")
        # every criterion names the stored evidence it was answered from
        for item in decision["criteria"]:
            self.assertIn(item["status"], ("erfuellt", "nicht_erfuellt", "nicht_pruefbar", "nicht_zutreffbar"))
            self.assertIsInstance(item["beleg"], dict)

    def test_untraceable_decision_is_reported_without_a_judgement(self):
        decision = self._decision("DDD")
        self.assertEqual(decision["deviation"], "nicht zuordenbar")
        self.assertEqual(self._criterion(decision, "vorhandene_analyse")["status"], "nicht_erfuellt")
        self.assertEqual(self._criterion(decision, "abweichung_zu_empfehlung")["status"], "nicht_pruefbar")
        self.assertEqual(self._criterion(decision, "bewertungslage")["status"], "nicht_pruefbar")
        # the data gap is named instead of being scored
        self.assertTrue(any("ohne vorhergehende Analyse" in g for g in decision["data_gaps"]))

    def test_recurring_pattern_spans_at_least_three_decisions(self):
        pattern = next(p for p in self._review()["patterns"] if p["pattern"] == "kauf_gegen_empfehlung")
        self.assertEqual(pattern["anzahl"], 3)
        self.assertTrue(pattern["wiederkehrend"])
        self.assertEqual(pattern["von_bis"], ["2026-01-10", "2026-03-10"])
        self.assertEqual([e["date"] for e in pattern["belege"]], ["2026-01-10", "2026-02-10", "2026-03-10"])
        # the same observation seen in fewer decisions is reported as an observation, not as recurring
        single = next(p for p in self._review(until="2026-01-31")["patterns"] if p["pattern"] == "kauf_gegen_empfehlung")
        self.assertEqual(single["anzahl"], 1)
        self.assertFalse(single["wiederkehrend"])
        self.assertEqual(single["von_bis"], ["2026-01-10", "2026-01-10"])

    def test_no_quality_score_and_no_overall_rating(self):
        review = self._review()
        self.assertNotIn("score", review)
        self.assertNotIn("quality_score", review)
        self.assertNotIn("rating", review)
        self.assertNotIn("overall", review)
        for decision in review["decisions"]:
            self.assertNotIn("score", decision)
            self.assertNotIn("quality", decision)
        # the criteria are counted per status, never summed into a value
        self.assertEqual(review["criteria_counts"]["abweichung_zu_empfehlung"]["nicht_erfuellt"], 3)
        self.assertTrue(review["note"])

    def test_scoping_and_time_filter(self):
        self.assertEqual([d["symbol"] for d in self._review(portfolio_id=1)["decisions"]], ["AAA", "BBB", "CCC"])
        self.assertEqual([d["symbol"] for d in self._review(portfolio_id=2)["decisions"]], ["BBB", "DDD"])
        self.assertEqual([d["symbol"] for d in self._review(until="2026-02-28")["decisions"]], ["AAA", "BBB", "BBB"])
        self.assertEqual(len(self._review()["decisions"]), 5)


if __name__ == "__main__":
    unittest.main()
