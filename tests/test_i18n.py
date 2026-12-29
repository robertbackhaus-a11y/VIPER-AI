# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""English interface (v1.12.0): every literal text passed to ``T`` in the Python and JavaScript sources has an entry in
``viper_ai/shared/en.json`` with the same placeholders, and numbers and dates follow the chosen language.  No database."""

from __future__ import annotations

import ast
import json
import re
import unittest
from datetime import date
from pathlib import Path

from viper_ai.shared import i18n

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"\{\d+\}")
JS_CALL = re.compile(r"\bT\(\s*\"((?:[^\"\\]|\\.)*)\"")


def python_keys() -> dict[str, str]:
    keys = {}
    for folder in ("viper_ai", "web", "tools/trading"):
        for path in sorted((ROOT / folder).rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "T" and node.args
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                    keys.setdefault(node.args[0].value, str(path.relative_to(ROOT)))
    return keys


def js_keys() -> dict[str, str]:
    keys = {}
    for path in sorted((ROOT / "web" / "static" / "js").glob("*.js")):
        for match in JS_CALL.finditer(path.read_text(encoding="utf-8")):
            keys.setdefault(json.loads(f'"{match.group(1)}"'), str(path.relative_to(ROOT)))
    return keys


class EnglishTexts(unittest.TestCase):
    def setUp(self):
        self.english = i18n.english()

    def test_every_text_has_an_english_entry(self):
        missing = {text: where for text, where in {**python_keys(), **js_keys()}.items() if text not in self.english}
        self.assertEqual(missing, {})

    def test_placeholders_match(self):
        wrong = [german for german, english in self.english.items()
                 if sorted(PLACEHOLDER.findall(german)) != sorted(PLACEHOLDER.findall(english))]
        self.assertEqual(wrong, [])


class Formats(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("de")

    def test_german(self):
        i18n.set_language("de")
        self.assertEqual((i18n.number(1234.5), i18n.day(date(2026, 12, 29)), i18n.parse_number("1234,5")), ("1.234,50", "29.12.2026", 1234.5))
        self.assertEqual(i18n.T("Gebühren"), "Gebühren")

    def test_english(self):
        i18n.set_language("en")
        self.assertEqual((i18n.number(1234.5), i18n.day(date(2026, 12, 29)), i18n.parse_number("1,234.5")), ("1,234.50", "29 Dec 2026", 1234.5))
        self.assertEqual(i18n.T("Wertpapier {0} unbekannt", "ABC"), "Security ABC unknown")


if __name__ == "__main__":
    unittest.main()
