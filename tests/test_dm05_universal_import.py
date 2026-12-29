# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""v1.10.0 DM05: universal CSV import - mapping and normalisation in front of the canonical import, with the target values of the milestone.

Number formats are decided per column (0,125 and 0.125 are 0.125; 1.234,56 and 1,234.56 are 1234.56; 1.085 alone has to be chosen), unknown
transaction labels are never guessed, cash movements, corporate actions and reversals are never booked, and a faulty row does not stop the file.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "trading"))
sys.path.insert(0, str(ROOT))

import transaction_import as ti  # noqa: E402
import universal_import as ui  # noqa: E402
from tests.test_dm02_capital_web import migrated_schema  # noqa: E402
from web.app import create_app  # noqa: E402

_TMP = tempfile.TemporaryDirectory(prefix="viper-dm05-")
GERMAN = (
    "Buchungstag;Vorgang;ISIN;WKN;Wertpapier;Stück;Kurs;Betrag;Gebühren;Steuern;Währung;Referenz\n"
    "02.03.2026;Kauf;XA0000000011;;Demo AAA;10;123,456;1.234,56;1,00;0;EUR;R-1\n"
    "03.03.2026;Einzahlung;;;;;;5.000,00;;;EUR;R-2\n"
    "04.03.2026;Kauf Storno;XA0000000011;;Demo AAA;10;123,456;1.234,56;;;EUR;R-3\n"
    "05.03.2026;Umbuchung;XA0000000011;;Demo AAA;1;;;;;EUR;R-4\n"
    "06.03.2026;Verkauf;XX123;;Unbekannt;1;10;10;;;EUR;R-5\n"
    "09.03.2026;Verkauf;;A0DEMO;;4;130,5;;1,00;12,25;EUR;R-6\n"
    "10.03.2026;Dividende;XA0000000011;;Demo AAA;;;8,40;;2,22;EUR;R-7\n"
).encode("cp1252")


class UniversalImportTest(unittest.TestCase):
    def setUp(self):
        self.db = Path(_TMP.name) / f"{self.id().rsplit('.', 1)[-1]}.db"
        shutil.copyfile(migrated_schema(_TMP.name), self.db)
        self.conn = sqlite3.connect(self.db, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("INSERT INTO portfolio(name) VALUES ('Zweitdepot')")
        self.conn.execute("INSERT INTO security(id, symbol, isin, wkn, name, currency) VALUES (1, 'AAA', 'XA0000000011', 'A0DEMO', 'Demo AAA', 'EUR')")
        self.conn.execute("INSERT INTO security(id, symbol, isin, name, currency) VALUES (2, 'BBB', 'XA0000000021', 'Demo BBB', 'USD')")

    def tearDown(self):
        self.conn.close()

    def normalize(self, raw, mapping=None, portfolio_id=1):
        return ui.normalize(raw, mapping or {}, self.conn, portfolio_id)

    def test_number_formats_follow_the_target_values(self):
        for text in ("0,125", "0.125"):
            self.assertEqual(0.125, ui.parse_number(text, ui.column_style([text])["style"]))
        for text in ("1.234,56", "1,234.56", "-1.234,56 €"):
            self.assertEqual(1234.56, ui.parse_number(text, ui.column_style([text])["style"]))
        self.assertEqual("ambiguous", ui.column_style(["1.085", "12"])["style"])  # has to be chosen
        self.assertEqual("comma", ui.column_style(["1.085", "2,50"])["style"])  # another value of the column decides
        self.assertEqual("conflict", ui.column_style(["1,5", "2.5"])["style"])
        self.assertEqual((1085.0, 1.085), (ui.parse_number("1.085", "comma"), ui.parse_number("1.085", "dot")))
        for text, style in (("1.085", ""), ("1,5", "dot"), ("1.23,4", "comma"), ("12a", "dot")):
            with self.assertRaises(ui.UniversalImportError):
                ui.parse_number(text, style)

    def test_german_file_is_mapped_without_guessing_and_a_faulty_row_does_not_stop_it(self):
        info = ui.analyse(GERMAN)
        self.assertEqual(("cp1252", ";", "%d.%m.%Y"), (info["encoding"], info["delimiter"], info["date"]["chosen"]))
        self.assertEqual({"transaction_date": "Buchungstag", "transaction_type": "Vorgang", "shares": "Stück", "amount": "Betrag"},
                         {k: info["mapping"]["columns"][k] for k in ("transaction_date", "transaction_type", "shares", "amount")})
        labels = {x["label"]: (x["chosen"], x["fixed"]) for x in info["labels"]}
        self.assertEqual(("SKIP", True), labels["Einzahlung"])
        self.assertEqual(("SKIP", True), labels["Kauf Storno"])
        self.assertEqual((None, False), labels["Umbuchung"])
        self.assertTrue(any("Umbuchung" in p for p in info["problems"]))
        self.assertEqual([], self.normalize(GERMAN)["canonical"])  # an open decision: no file
        result = self.normalize(GERMAN, {**info["mapping"], "type_map": {**info["mapping"]["type_map"], "Umbuchung": "SKIP", "Einzahlung": "TRANSFERIN"}})
        status = {r["row"]: r["status"] for r in result["rows"]}
        self.assertEqual({2: "ok", 3: "skipped", 4: "skipped", 5: "skipped", 6: "error", 7: "ok", 8: "ok"}, status)  # a deposit is never a delivery
        buy, sell, dividend = result["canonical"]
        self.assertEqual(("2026-03-02", "BUY", "10", "123.456", "1234.56", "1", "R-1"),
                         (buy["transaction_date"], buy["transaction_type"], buy["shares"], buy["price"], buy["amount"], buy["fees"], buy["external_id"]))
        self.assertEqual(("XA0000000011", "522", "12.25"), (sell["isin"], sell["amount"], sell["taxes"]))  # WKN resolved, gross = 4 x 130,5
        self.assertEqual(("DIVIDEND", "8.4", "2.22"), (dividend["transaction_type"], dividend["amount"], dividend["taxes"]))

    def test_exchange_rate_net_amount_and_cost_basis_from_price(self):
        raw = ("date,type,isin,shares,price,amount,fees,fx rate,net,currency\n"
               "2026-03-02,buy,XA0000000021,10,108.50,1085.00,1.00,1.085,1001.00,USD\n"
               "2026-03-03,buy,XA0000000021,10,108.50,,1.00,1.085,1001.00,USD\n"
               "2026-03-04,sell,XA0000000021,5,110.00,550.00,1.00,1.1,600.00,USD\n"
               "2026-03-05,transferin,XA0000000021,3,100.00,,,,,EUR\n"
               "2026-03-06,sell,XA0000000021,1,100.00,100.00,-12.50,,,EUR\n").encode()
        rows = {r["row"]: r for r in self.normalize(raw)["rows"]}
        self.assertEqual(("EUR", "1000", "100"), (rows[2]["values"]["currency"], rows[2]["values"]["amount"], rows[2]["values"]["price"]))
        self.assertIn("Devisenkurs 1 EUR = 1.085 USD", rows[2]["values"]["notes"])
        self.assertEqual("1000", rows[3]["values"]["amount"])  # gross from the net amount (fees in EUR)
        self.assertEqual("error", rows[4]["status"])
        self.assertIn("Nettobetrag 600.00 passt nicht", rows[4]["message"])
        self.assertEqual("300", rows[5]["values"]["amount"])  # empty amount = shares x price, never 0
        self.assertEqual("error", rows[6]["status"])  # a negative fee (refund) is refused, never booked as a positive fee
        self.assertIn("negativ", rows[6]["message"])

    def test_rows_of_another_depot_are_left_and_unknown_securities_are_errors(self):
        raw = ("Datum;Art;Name;Stück;Kurs;Währung;Depot\n"
               "2026-03-02;Kauf;Demo AAA;1;10;EUR;Zweitdepot\n"
               "2026-03-02;Kauf;Demo AAA;2;10;EUR;Main\n"
               "2026-03-02;Kauf;Demo AAA;3;10;EUR;Drittdepot\n"
               "2026-03-02;Kauf;Gibt es nicht;4;10;EUR;Zweitdepot\n").encode()
        rows = [(r["status"], r["message"]) for r in self.normalize(raw, portfolio_id=2)["rows"]]
        self.assertEqual("ok", rows[0][0])
        self.assertEqual("skipped", rows[1][0])
        self.assertEqual(("error", "Depot 'Drittdepot' ist unbekannt"), rows[2])
        self.assertIn("Wertpapier nicht erkannt", rows[3][1])

    def test_import_books_into_the_chosen_depot_and_the_same_file_again_adds_nothing(self):
        info = ui.analyse(GERMAN)
        mapping = {**info["mapping"], "type_map": {**info["mapping"]["type_map"], "Umbuchung": "SKIP"}}
        path = Path(_TMP.name) / "normalized.csv"
        path.write_text(ui.canonical_csv(self.normalize(GERMAN, mapping, portfolio_id=2)["canonical"]), encoding="utf-8")
        options = ti.ImportOptions(portfolio_id=2, strategies=(("XA0000000011", "long_term"),))
        plan = ti.build_import_plan(self.conn, path, adapter=ti.CANONICAL_ADAPTER, options=options)
        result = ti.apply_import_plan(self.conn, plan, expected_plan_token=plan.plan_token)
        self.assertEqual(3, len(result["inserted_transaction_ids"]))
        positions = [tuple(r) for r in self.conn.execute("SELECT portfolio_id, shares FROM portfolio_position WHERE security_id = 1")]
        self.assertEqual([(2, 6.0)], positions)
        again = ti.build_import_plan(self.conn, path, adapter=ti.CANONICAL_ADAPTER, options=options)
        self.assertEqual({ti.CLASS_DUPLICATE}, {r.classification for r in again.records})
        self.assertFalse(ti.CANONICAL_ADAPTER.full_export)  # incremental: a missing row is no deletion
        template = Path(_TMP.name) / "template.csv"
        template.write_text(ui.template_csv(), encoding="utf-8")
        self.assertEqual([None] * 4, [r.error for r in ti.parse_canonical_csv(template)])

    def test_web_flow_needs_a_depot_and_writes_the_canonical_file(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"LOCALAPPDATA": home, "XDG_CONFIG_HOME": home}):
            client = TestClient(create_app(db_path=str(self.db)), base_url="http://127.0.0.1:8765")
            file_id = client.post("/api/import/upload?name=bank.csv", content=GERMAN).json()["file_id"]
            info = client.post("/api/import/universal/analyse", json={"file_id": file_id}).json()
            mapping = {**info["mapping"], "type_map": {**info["mapping"]["type_map"], "Umbuchung": "SKIP"}}
            self.assertEqual(422, client.post("/api/import/universal/normalize", json={"file_id": file_id, "mapping": mapping}).status_code)
            result = client.post("/api/import/universal/normalize", json={"file_id": file_id, "mapping": mapping, "portfolio_id": 2}).json()
            self.assertEqual({"ok": 3, "skipped": 3, "error": 1}, result["counts"])
            written = ti.parse_canonical_csv(ui.Path(home) / ("VIPER-AI" if os.name == "nt" else "viper-ai") / "web-import" / result["canonical_file_id"])
            self.assertEqual(["BUY", "SELL", "DIVIDEND"], [r.transaction_type for r in written])
            self.assertEqual(200, client.post("/api/import/profiles", json={"name": "Musterbank", "mapping": mapping}).status_code)
            again = client.post("/api/import/universal/analyse", json={"file_id": file_id, "profile": "Musterbank"}).json()
            self.assertEqual([], again["problems"])
            self.assertIn("transaction_date;transaction_type", client.get("/api/import/template").text)
        self.assertEqual(0, self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])  # normalising writes nothing


if __name__ == "__main__":
    unittest.main()
