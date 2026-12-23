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
from datetime import date, timedelta  # noqa: E402
from unittest import mock  # noqa: E402

import investment_review  # noqa: E402
import portfolio_history  # noqa: E402
import portfolio_scope  # noqa: E402
import sector_assignment  # noqa: E402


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
    def _prepare(self) -> sqlite3.Connection:
        """The fixture of this class as a connection of its own (other test classes build on it)."""
        self.addCleanup = lambda *a, **k: None
        self.setUp()
        return self.conn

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
        self.assertEqual(last["deviation"], "gegenrichtung")
        # the partial sale after the BUY case went against the recommendation
        self.assertEqual(aaa["events"][2]["deviation"], "gegenrichtung")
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
        self.assertEqual(whole["deviations"]["gegenrichtung"], 2)
        self.assertNotIn("thesis_development", whole)  # IR03 is a block of the cockpit, not repeated in the IR02 view
        # erstkauf + aufstockung folgen dem BUY-Case, der vollständige Verkauf dem SELL-Case
        self.assertEqual(whole["deviations"]["empfehlung_umgesetzt"], 3)
        self.assertEqual([l["case_id"] for l in whole["links"]], [1])
        self.assertEqual(whole["links"][0]["analysis"], "#/analysis/1")  # the route opens a CASE, not a security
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
    def _prepare(self) -> sqlite3.Connection:
        """The fixture of this class as a connection of its own (other test classes build on it)."""
        self.addCleanup = lambda *a, **k: None
        self.setUp()
        return self.conn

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
        self.assertEqual({r["symbol"] for r in investment_review.thesis_development(self.conn)}, {"AAA", "BBB"})
        self.assertEqual([r["symbol"] for r in investment_review.thesis_development(self.conn, security_id=2)], ["BBB"])

    def test_time_filter_drops_later_stands(self):
        row = next(r for r in investment_review.thesis_development(self.conn, 1, until="2026-03-31")
                   if r["symbol"] == "AAA")
        self.assertEqual(row["revaluations"], [])
        self.assertIn("kein Zwischenstand: nur der urspruengliche Stand ist vorhanden", row["data_gaps"])


def _weekdays(start: str, end: str) -> list[str]:
    """The weekdays from ``start`` to ``end`` (the days a price bar or an ECB rate is published)."""
    day, last, out = date.fromisoformat(start), date.fromisoformat(end), []
    while day <= last:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


class PerformanceAttributionTest(unittest.TestCase):
    """IR04 against hand-derived target values (read-only, in-memory database).

    AAA in depot Alpha, priced in USD, ECB rate constant 1 EUR = 2 USD:
      Sat 10.01. BUY 20 for 2,000 USD = 1,000 EUR (no price bar that day)
      Mon 01.06. SELL 10 for 1,200 USD = 600 EUR
      Wed 15.07. DIVIDEND 25 USD = 12.50 EUR (no price bar that day: holiday gap)
      Wed 30.09. close 150 USD -> 10 x 150 / 2 = 750 EUR
    result = 750 - (1,000 - 600) + 12.50 = 362.50 EUR; cost basis 1,000 -> 500 EUR (average cost, half sold);
    unrealized = 750 - 500 = 250 EUR; currency effect 0 (constant rate);
    TWR = 1.2 (sale day: 1,200 / 1,000) x 612.5 / 600 x 750 / 600 - 1 = 53.125 %.
    """

    def _prepare(self) -> sqlite3.Connection:
        """The fixture of this class as a connection of its own (other test classes build on it)."""
        self.addCleanup = lambda *a, **k: None
        self.setUp()
        return self.conn

    def setUp(self):
        self.conn = _db()
        self.addCleanup(self.conn.close)
        cur = self.conn.cursor()
        cur.execute("INSERT INTO portfolio (id, name, base_currency) VALUES (1, 'Alpha', 'EUR'), (2, 'Beta', 'EUR')")
        for security_id, symbol in ((1, "AAA"), (2, "BBB")):
            cur.execute("INSERT INTO security (id, symbol, name, currency, asset_type, industry, active) "
                        "VALUES (?, ?, ?, 'USD', 'stock', 'industry-text-is-not-the-sector', 1)", (security_id, symbol, symbol + " Corp"))
        days = _weekdays("2026-01-02", "2026-09-30")
        cur.executemany("INSERT INTO fx_rates (rate_date, base_currency, quote_currency, rate, source, fetched_at) "
                        "VALUES (?, 'EUR', 'USD', 2.0, 'ECB', ?)", [(d, d) for d in days])
        cur.execute("INSERT INTO metadata (key, value) VALUES ('portfolio_strategy_schema_version', '1')")
        cur.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, "
                    "shares, price, currency, amount, fees, taxes) VALUES "
                    "(1, 1, 'BUY', '2026-01-10', 20.0, 100.0, 'USD', 2000.0, 0.0, 0.0), "
                    "(1, 1, 'SELL', '2026-06-01', 10.0, 120.0, 'USD', 1200.0, 0.0, 0.0), "
                    "(1, 1, 'DIVIDEND', '2026-07-15', 0.0, 0.0, 'USD', 25.0, 0.0, 0.0), "
                    "(2, 2, 'BUY', '2026-02-01', 10.0, 50.0, 'USD', 500.0, 0.0, 0.0)")
        # the broker's stored accounting of the partial sale: realized gain 200 USD (in USD, not EUR)
        cur.execute("INSERT INTO portfolio_position (portfolio_id, security_id, shares, avg_cost, currency, "
                    "remaining_cost_basis, invested_amount, realized_gain, last_transaction_at) "
                    "VALUES (1, 1, 10.0, 100.0, 'USD', 1000.0, 2000.0, 200.0, '2026-07-15')")
        cur.execute("INSERT INTO strategy_assignment (security_id, portfolio_id, strategy_type, effective_from, source) "
                    "VALUES (1, 1, 'long_term', '2026-01-01', 'test'), (2, 2, 'swing', '2026-01-01', 'test')")
        bars = []
        for d in days:
            if d != "2026-07-15":
                bars.append((1, d, 150.0 if d == "2026-09-30" else 120.0 if d >= "2026-06-01" else 100.0))
            bars.append((2, d, 55.0 if d == "2026-09-30" else 50.0))
        cur.executemany("INSERT INTO market_data (security_id, trade_date, close, currency) VALUES (?, ?, ?, 'USD')", bars)
        layers = sector_assignment.Layers({"AAA": "Technologie", "BBB": "Gesundheit"}, {}, ("Technologie", "Gesundheit"), False)
        patcher = mock.patch.object(investment_review, "_sector_layers", return_value=(layers, None))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _row(self, symbol="AAA", **kwargs):
        kwargs.setdefault("until", "2026-09-30")
        return next(r for r in investment_review.performance_attribution(self.conn, **kwargs)["positions"] if r["symbol"] == symbol)

    def test_result_cost_basis_and_unrealized_in_eur(self):
        row = self._row(portfolio_id=1)
        self.assertEqual(row["decision_date"], "2026-01-10")
        self.assertEqual(row["result_eur"], 362.5)  # the dividend on a day without a price bar is included
        self.assertEqual(row["dividends_eur"], 12.5)
        self.assertEqual(row["cost_basis_eur"], 500.0)  # 2,000 USD at 2.0, half sold at average cost (not 1,000 USD shown as EUR)
        self.assertEqual(row["market_value_eur"], 750.0)
        self.assertEqual(row["unrealized_eur"], 250.0)
        self.assertEqual(row["twr_pct"], 53.125)
        self.assertEqual(row["price_return_pct_local"], 50.0)  # from the first close after the purchase (100) to 150

    def test_realized_gain_in_foreign_currency_is_not_reported_as_eur(self):
        row = self._row(portfolio_id=1)
        self.assertIsNone(row["realized_eur"])
        self.assertEqual((row["realized_local"], row["realized_currency"]), (200.0, "USD"))
        self.assertTrue(any("nur in USD gespeichert" in g for g in row["data_gaps"]))

    def test_constant_rate_has_no_currency_effect(self):
        row = self._row(portfolio_id=1)
        self.assertEqual(row["fx_effect_eur"], 0.0)
        self.assertIn("Einstiegskurs", row["fx_effect_basis"])

    def test_changing_rate_currency_effect_on_the_open_remainder(self):
        """BBB: bought at 2.0 USD/EUR (500 USD = 250 EUR); the rate falls to 1.6 while the price stays 50 USD -> the whole
        unrealized result is currency: 10 x 50 / 1.6 = 312.50 EUR, effect 312.50 - 500 x 250/500 = 62.50 EUR."""
        self.conn.execute("UPDATE market_data SET close = 50.0 WHERE security_id = 2")
        self.conn.execute("UPDATE fx_rates SET rate = 1.6 WHERE rate_date >= '2026-09-01'")
        row = self._row("BBB", portfolio_id=2)
        self.assertEqual(row["cost_basis_eur"], 250.0)  # historical rate of the purchase, not today's
        self.assertEqual(row["market_value_eur"], 312.5)
        self.assertEqual(row["fx_effect_eur"], 62.5)
        self.assertEqual(row["unrealized_eur"], 62.5)
        self.assertEqual(row["price_return_pct_local"], 0.0)

    def test_purchase_on_a_sunday_is_valued(self):
        row = self._row("BBB", portfolio_id=2)  # bought Sunday 01.02.: 10 x 55 / 2 - 250 = 25 EUR
        self.assertEqual(row["result_eur"], 25.0)

    def test_missing_rate_makes_the_result_unknown_and_says_why(self):
        self.conn.execute("DELETE FROM fx_rates WHERE rate_date BETWEEN '2026-05-20' AND '2026-06-05'")
        row = self._row(portfolio_id=1)
        self.assertIsNone(row["result_eur"])
        self.assertTrue(any("Ergebnis nicht berechenbar" in g for g in row["data_gaps"]))

    def test_consolidated_view_keeps_each_depot_apart(self):
        """AAA also bought in depot Beta: each depot row carries only its own stored realized gain and cost basis."""
        self.conn.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, shares, price, currency, "
                          "amount, fees, taxes) VALUES (2, 1, 'BUY', '2026-02-02', 5.0, 100.0, 'USD', 500.0, 0.0, 0.0)")
        self.conn.execute("UPDATE portfolio_position SET currency = 'EUR', realized_gain = 100.0 WHERE portfolio_id = 1")
        self.conn.execute("INSERT INTO portfolio_position (portfolio_id, security_id, shares, currency, remaining_cost_basis, realized_gain, "
                          "last_transaction_at) VALUES (2, 1, 5.0, 'EUR', 250.0, 0.0, '2026-02-02')")
        rows = {r["portfolio"]: r for r in investment_review.performance_attribution(self.conn, until="2026-09-30")["positions"]
                if r["symbol"] == "AAA"}
        self.assertEqual((rows["Alpha"]["realized_eur"], rows["Alpha"]["cost_basis_eur"]), (100.0, 500.0))
        self.assertEqual((rows["Beta"]["realized_eur"], rows["Beta"]["cost_basis_eur"]), (0.0, 250.0))
        summary = investment_review.performance_attribution(self.conn, until="2026-09-30")["by_strategy_summary"]
        self.assertEqual(summary["long_term"]["realized_eur"], 100.0)  # not 2 x the sum over both depots

    def test_long_term_and_swing_and_sector_from_the_sector_map(self):
        whole = investment_review.performance_attribution(self.conn, until="2026-09-30")
        self.assertEqual(whole["by_strategy_summary"]["long_term"]["positions"], 1)
        self.assertEqual(whole["by_strategy_summary"]["swing"]["positions"], 1)
        self.assertEqual(whole["by_strategy_summary"]["long_term"]["result_eur"], 362.5)
        self.assertEqual({g["group"] for g in whole["by_sector"]}, {"Technologie", "Gesundheit"})  # sector map, not security.industry

    def test_no_look_ahead_valuation(self):
        row = self._row(portfolio_id=1, until="2026-06-30")  # 10 x 120 / 2 = 600 EUR on 30.06.: 600 + 600 - 1,000 = 200 EUR
        self.assertEqual(row["result_eur"], 200.0)
        self.assertEqual(row["dividends_eur"], 0.0)
        self.assertEqual(row["price_return_pct_local"], 20.0)
        self.assertIsNone(row["realized_eur"])  # the stored realized gain also contains the later transactions

    def test_review_matches_the_depot_history(self):
        """The position's result equals the depot history of the same position: one calculation, also with fees and taxes."""
        self.conn.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, shares, price, currency, "
                          "amount, fees, taxes) VALUES (2, 2, 'SELL', '2026-09-30', 10.0, 55.0, 'USD', 550.0, 4.0, 6.0)")
        row = self._row("BBB", portfolio_id=2)
        self.assertEqual(row["state"], "abgeschlossen")
        self.assertEqual(row["result_eur"], 20.0)  # (550 - 4 - 6) / 2 - 250 = 20 EUR: fees and taxes are part of the flow
        portfolio_scope.scope(self.conn, 2)
        history = portfolio_history.portfolio_history(self.conn, "2026-09-30")
        depot = portfolio_history.performance([{"date": "2026-01-31", "market_value_eur": 0.0, "flow_eur": 0.0, "dividends_eur": 0.0}]
                                              + history["points"], "2026-01-31", "2026-09-30")
        self.assertEqual(depot["result_eur"], row["result_eur"])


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
        self.assertEqual(decision["deviation"], "gegenrichtung")  # the engine said SELL, the decision bought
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
        # the data gap is named instead of being scored (the sequence-level gaps stay on the decision sequence, not on every decision)
        self.assertIn("keine Analyse vor der Transaktion", self._criterion(decision, "vorhandene_analyse")["beleg"]["reason"])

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


class PositionReconstructionTest(unittest.TestCase):
    """IR02 position replay against hand-derived target values: the complete history decides, never the window or the limit."""

    def setUp(self):
        self.conn = InvestmentReviewTest("setUp")._prepare()
        self.addCleanup(self.conn.close)

    def _aaa(self, portfolio_id=None, **kwargs):
        return next(r for r in investment_review.decision_sequences(self.conn, portfolio_id, **kwargs)
                    if r["symbol"] == "AAA" and r["portfolio_id"] == (portfolio_id or 1))

    def test_time_window_does_not_change_the_position(self):
        """Window from 01.04.: the position of 30 shares exists before it; partial sale 30 -> 20, dividend, full sale 20 -> 0,
        re-entry 0 -> 5 (the audit reproduction reported -25 shares and 'abgeschlossen')."""
        row = self._aaa(since="2026-04-01")
        self.assertEqual((row["state"], row["shares"], row["shares_at_window_start"]), ("offen", 5.0, 30.0))
        self.assertEqual([(e["kind"], e["shares_after"]) for e in row["events"]],
                         [("teilverkauf", 20.0), ("dividende", 20.0), ("vollstaendiger_verkauf", 0.0), ("wiedereinstieg", 5.0)])
        self.assertEqual(row["first_decision"], {"date": "2026-01-10", "kind": "erstkauf"})

    def test_limit_counts_securities_not_transactions(self):
        rows = investment_review.decision_sequences(self.conn, limit=1)
        self.assertEqual([(r["symbol"], r["state"], r["shares"]) for r in rows], [("AAA", "offen", 5.0)])
        self.assertEqual(len(rows[0]["events"]), 6)  # the history of the reported security is complete

    def test_position_held_through_the_window_is_reported(self):
        row = self._aaa(since="2026-03-10", until="2026-05-31")  # no transaction in the window, 30 shares held
        self.assertEqual((row["state"], row["shares"], row["events"]), ("offen", 30.0, []))

    def test_transfer_in_counts_as_position(self):
        """TRANSFERIN 10, SELL 4 -> partial sale, 6 shares left (the audit reproduction: 'vollstaendiger_verkauf', -4)."""
        self.conn.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, shares, price, currency, amount) "
                          "VALUES (2, 1, 'TRANSFERIN', '2026-03-01', 10.0, 0.0, 'USD', 1000.0), (2, 1, 'SELL', '2026-04-01', 4.0, 120.0, 'USD', 480.0)")
        row = self._aaa(2)
        self.assertEqual([(e["kind"], e["shares_after"]) for e in row["events"]], [("transfer", 10.0), ("teilverkauf", 6.0)])
        self.assertEqual((row["state"], row["shares"], row["cost_basis_local"]), ("offen", 6.0, 600.0))

    def test_transfer_out_ends_the_position_without_a_sale(self):
        self.conn.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, shares, currency, amount) "
                          "VALUES (1, 1, 'TRANSFEROUT', '2026-10-01', 5.0, 'USD', 700.0)")
        row = self._aaa(1)
        self.assertEqual((row["state"], row["shares"], row["events"][-1]["kind"]), ("uebertragen", 0.0, "transfer"))

    def test_split_adjusts_the_replayed_quantity(self):
        """A 2:1 split on 01.05. doubles the 30 shares bought before it: partial sale of 10 (post-split) leaves 50."""
        self.conn.executescript("""
            CREATE TABLE corporate_action (id INTEGER PRIMARY KEY, security_id INTEGER, action_type TEXT, effective_date TEXT,
                ratio_numerator REAL, ratio_denominator REAL, source TEXT, source_reference TEXT, notes TEXT);
            INSERT INTO corporate_action VALUES (1, 1, 'STOCK_SPLIT', '2026-05-01', 2, 1, 'test', NULL, NULL);
            INSERT INTO metadata (key, value) VALUES ('corporate_action_schema_version', '1');
            DELETE FROM transactions WHERE security_id = 1 AND transaction_date > '2026-06-01';
        """)
        row = self._aaa(1)
        self.assertEqual([(e["kind"], e["shares_after"]) for e in row["events"]], [("erstkauf", 40.0), ("aufstockung", 60.0), ("teilverkauf", 50.0)])
        self.assertEqual(row["events"][0]["split_factor"], 2.0)

    def test_sale_without_position_is_a_data_gap_not_a_negative_holding(self):
        self.conn.execute("INSERT INTO transactions (portfolio_id, security_id, transaction_type, transaction_date, shares, price, currency, amount) "
                          "VALUES (2, 1, 'SELL', '2026-04-01', 4.0, 120.0, 'USD', 480.0)")
        row = self._aaa(2)
        self.assertEqual((row["events"][0]["kind"], row["shares"], row["state"]), ("verkauf_ohne_bestand", 0.0, "ohne_position"))
        self.assertTrue(any("ohne rekonstruierbaren Bestand" in g for g in row["data_gaps"]))


class AnalysisCaseStatusTest(unittest.TestCase):
    """IR02/IR05: only finished cases that were available on the decision day, of the same depot (or depot-neutral), are a decision basis."""

    def setUp(self):
        self.conn = InvestmentReviewTest("setUp")._prepare()
        self.addCleanup(self.conn.close)

    def _reentry(self):
        aaa = next(r for r in investment_review.decision_sequences(self.conn, 1) if r["symbol"] == "AAA")
        return aaa["events"][-1]  # re-entry on 01.09.

    def test_failed_and_running_cases_are_no_basis(self):
        self.conn.execute("INSERT INTO analysis_case (id, security_id, portfolio_id, question, status, thread_id, as_of, engine_action, created_at) "
                          "VALUES (3, 1, 1, 'x', 'FAILED', 't3', '2026-08-20', 'BUY', '2026-08-20'), "
                          "       (4, 1, 1, 'y', 'RUNNING', 't4', '2026-08-25', 'BUY', '2026-08-25')")
        event = self._reentry()
        self.assertEqual(event["recommendation"]["case"]["id"], 2)  # the last FINISHED case (SELL, 01.07.), not the failed/running ones
        self.assertEqual(event["deviation"], "gegenrichtung")

    def test_only_unfinished_cases_mean_no_analysis(self):
        self.conn.execute("DELETE FROM analysis_case")
        self.conn.execute("INSERT INTO analysis_case (id, security_id, portfolio_id, question, status, thread_id, as_of, engine_action, created_at) "
                          "VALUES (3, 1, 1, 'x', 'FAILED', 't3', '2026-01-05', 'BUY', '2026-01-05')")
        decision = next(d for d in investment_review.decision_quality(self.conn, 1) if d["kind"] == "erstkauf")
        criterion = next(c for c in decision["criteria"] if c["criterion"] == "vorhandene_analyse")
        self.assertEqual(criterion["status"], "nicht_erfuellt")
        self.assertIn("FAILED", criterion["beleg"]["reason"])

    def test_case_finished_after_the_decision_is_not_available(self):
        self.conn.execute("UPDATE analysis_case SET finished_at = '2026-09-05' WHERE id = 2")  # analysed 01.07., finished after the re-entry
        self.assertEqual(self._reentry()["recommendation"]["case"]["id"], 1)

    def test_latest_case_of_another_depot_does_not_hide_the_depots_own(self):
        self.conn.execute("INSERT INTO analysis_case (id, security_id, portfolio_id, question, status, thread_id, as_of, engine_action, "
                          "created_at, finished_at) VALUES (3, 1, 2, 'z', 'DONE', 't3', '2026-08-25', 'BUY', '2026-08-25', '2026-08-25')")
        event = self._reentry()
        self.assertTrue(event["recommendation"]["assignable"])
        self.assertEqual(event["recommendation"]["case"]["id"], 2)

    def test_depot_neutral_case_is_marked(self):
        self.conn.execute("UPDATE analysis_case SET portfolio_id = NULL WHERE id = 2")
        self.assertIn("depotneutral", self._reentry()["recommendation"]["reason"])


class AssumptionStatusTest(unittest.TestCase):
    """IR03: an assumption is never reported as confirmed or refuted without a rule that could decide it."""

    def setUp(self):
        self.conn = ThesisDevelopmentTest("setUp")._prepare()
        self.addCleanup(self.conn.close)

    def test_unbacked_assumption_is_not_confirmed(self):
        self.conn.execute("UPDATE analysis_case SET result_json = ? WHERE id = 1",
                          (_hypothesis_result("These", ["Management liefert die Margenwende"]),))
        row = next(r for r in investment_review.thesis_development(self.conn) if r["symbol"] == "AAA")
        self.assertEqual(row["assumptions"][0]["status"], "nicht ueberpruefbar")  # was 'bestaetigt' in v1.7.0
        self.assertIn("unbelegte Annahme", row["assumptions"][0]["reason"])
        pattern = next(p for p in investment_review.recurring_patterns(self.conn) if p["pattern"] == "annahme_ohne_evidenzschluessel")
        self.assertEqual(pattern["anzahl"], 1)

    def test_backed_assumption_shows_the_stored_evidence_of_both_stands(self):
        original = json.loads(_hypothesis_result("These", ["fundamental:revenue_yoy_growth_pct steigt"]))
        original["evidence"] = {"fundamental:revenue_yoy_growth_pct": "revenue_yoy_growth_pct = 12.0"}
        later = json.loads(_hypothesis_result("These", []))
        later["evidence"] = {"fundamental:revenue_yoy_growth_pct": "revenue_yoy_growth_pct = 4.0"}
        self.conn.execute("UPDATE analysis_case SET result_json = ? WHERE id = 1", (json.dumps(original),))
        self.conn.execute("UPDATE analysis_case SET result_json = ? WHERE id = 2", (json.dumps(later),))
        assumption = next(r for r in investment_review.thesis_development(self.conn) if r["symbol"] == "AAA")["assumptions"][0]
        self.assertEqual(assumption["status"], "nicht ueberpruefbar")  # a lower value is no automatic refutation
        self.assertEqual(assumption["evidence"], [{"key": "fundamental:revenue_yoy_growth_pct", "original": "revenue_yoy_growth_pct = 12.0",
                                                   "latest": "revenue_yoy_growth_pct = 4.0"}])
        self.assertEqual(assumption["missing_keys"], [])


class DepotHistoryCurrencyTest(unittest.TestCase):
    """F-16: amounts in another currency enter the depot history at the ECB rate of the transaction day, or are reported as unknown."""

    def setUp(self):
        self.conn = PerformanceAttributionTest("setUp")._prepare()
        self.addCleanup(self.conn.close)
        portfolio_scope.scope(self.conn, 1)

    def test_flows_and_cost_basis_are_converted_at_the_transaction_day(self):
        points = {p["date"]: p for p in portfolio_history.portfolio_history(self.conn, "2026-09-30")["points"]}
        self.assertEqual(points["2026-01-10"]["flow_eur"], 1000.0)  # 2,000 USD at 2.0, not 2,000 "EUR"
        self.assertEqual(points["2026-06-01"]["flow_eur"], -600.0)
        self.assertEqual(points["2026-07-15"]["dividends_eur"], 12.5)
        self.assertEqual(points["2026-09-30"]["invested_eur"], 500.0)

    def test_missing_rate_is_unknown_not_unconverted(self):
        self.conn.execute("DELETE FROM fx_rates WHERE rate_date BETWEEN '2026-01-01' AND '2026-01-12'")
        history = portfolio_history.portfolio_history(self.conn, "2026-01-20")
        first = history["points"][0]
        self.assertIsNone(first["flow_eur"])
        self.assertIsNone(first["invested_eur"])
        self.assertEqual(first["fx_missing"], ["AAA"])
        self.assertEqual(history["unconverted_transactions"], 1)


class ReviewCockpitTest(unittest.TestCase):
    """IR06: one thesis development per call, references instead of copies, links to case ids."""

    def setUp(self):
        self.conn = InvestmentReviewTest("setUp")._prepare()
        self.addCleanup(self.conn.close)

    def test_blocks_are_computed_once_and_not_repeated(self):
        import review_cockpit

        with mock.patch.object(investment_review, "thesis_development", wraps=investment_review.thesis_development) as theses:
            result = review_cockpit.cockpit(self.conn)
        self.assertEqual(theses.call_count, 1)
        self.assertEqual(set(result["deviations"]), {"counts", "rows"})  # criteria and patterns stay in the quality block
        links = {l["symbol"]: l for l in result["links"]}
        self.assertEqual((links["AAA"]["case_ids"], links["AAA"]["analysis"]), ([1, 2], "#/analysis/2"))
        self.assertEqual(links["BBB"]["analysis"], "#/intelligence")
        strategy = result["decisions"][0]["events"][0]["strategy"]
        self.assertIsInstance(strategy["campaign_events"], int)  # counted, not copied per event
        self.assertEqual([r["symbol"] for r in review_cockpit.cockpit(self.conn, security_id=2)["decisions"]], ["BBB"])


if __name__ == "__main__":
    unittest.main()
