# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The language of the user interface (setting ``language``: ``de`` or ``en``).

German is the source text and the key of the English table ``en.json`` next to this module; the web serves the same table to the pages
(``/api/i18n``).  A text without an English entry stays German, so a missing translation is never empty.  ``{0}``, ``{1}`` ... in a text are
replaced by the arguments.  The language is one value of this process (single user): the web sets it from the settings when it starts and
when the settings are saved.  Texts are translated where they are used, never at import, so a module constant stays German and its use calls
:func:`T`.  Codes, database values and the broker imports are never translated.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

LANGUAGES = ("de", "en")
_PLACEHOLDER = re.compile(r"\{(\d+)\}")
_language = "de"


def set_language(value: str) -> None:
    global _language
    _language = value if value in LANGUAGES else "de"


def language() -> str:
    return _language


@lru_cache(maxsize=1)
def english() -> dict[str, str]:
    """German text -> English text."""
    return json.loads(Path(__file__).with_name("en.json").read_text(encoding="utf-8"))


def T(text: str, *args: Any) -> str:
    out = english().get(text, text) if _language == "en" else text
    if not args:
        return out
    return _PLACEHOLDER.sub(lambda m: str(args[int(m.group(1))]) if int(m.group(1)) < len(args) else m.group(0), out)


def number(value: float, digits: int = 2) -> str:
    """A number for display: 1.234,56 (de) or 1,234.56 (en)."""
    text = f"{value:,.{digits}f}"
    return text if _language == "en" else text.replace(",", "§").replace(".", ",").replace("§", ".")


def parse_number(text: str) -> float:
    """A number typed into a form: decimal comma (de, a dot is accepted too) or decimal point with optional thousands commas (en)."""
    text = text.strip()
    return float(text.replace(",", "") if _language == "en" else text.replace(",", "."))


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def day(value: Any) -> str:
    """A date (or the date of a time) for display: 29.12.2026 (de) or 29 Dec 2026 (en)."""
    return f"{value.day:02d} {_MONTHS[value.month - 1]} {value.year}" if _language == "en" else value.strftime("%d.%m.%Y")


def stamp(value: Any, seconds: bool = False, year: bool = True) -> str:
    """A time for display: day (without the year if ``year`` is false) and 24-hour time."""
    clock = value.strftime("%H:%M:%S" if seconds else "%H:%M")
    if year:
        return f"{day(value)} {clock}"
    return f"{value.day:02d} {_MONTHS[value.month - 1]} {clock}" if _language == "en" else f"{value.strftime('%d.%m.')} {clock}"


class Texts(dict):
    """A module constant code -> German text whose lookups give the text of the current language (translated when used, not at import)."""

    def __getitem__(self, key: Any) -> str:
        return T(super().__getitem__(key))

    def get(self, key: Any, default: Any = None) -> Any:
        return self[key] if key in self else default

    def values(self):  # type: ignore[override]
        return [T(v) for v in super().values()]

    def items(self):  # type: ignore[override]
        return [(k, T(v)) for k, v in super().items()]


def texts(items: Any) -> list[str]:
    """A module constant list of German texts (table headers) in the current language."""
    return [T(item) for item in items]


def answer_language() -> str:
    """The last line of a system prompt of the language model: its answers come in the language of the user interface.  Stored analyses keep the
    language they were written in."""
    return "Antworte auf Deutsch." if _language == "de" else "Answer in English: every free text of your answer is English."
