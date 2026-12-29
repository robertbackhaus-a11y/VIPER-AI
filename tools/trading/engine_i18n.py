# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Translation of the engine's display texts (v1.12.0): ``T`` and ``Texts`` of ``viper_ai.shared.i18n`` when the package is installed.

The engine also runs without the package (deploy folder, MCP server of an older installation); then every text stays German.
"""

from __future__ import annotations

import re
from typing import Any

try:
    from viper_ai.shared.i18n import T, Texts
except ImportError:  # engine without the viper_ai package: German only
    _PLACEHOLDER = re.compile(r"\{(\d+)\}")

    def T(text: str, *args: Any) -> str:
        if not args:
            return text
        return _PLACEHOLDER.sub(lambda m: str(args[int(m.group(1))]) if int(m.group(1)) < len(args) else m.group(0), text)

    Texts = dict

__all__ = ["T", "Texts"]
