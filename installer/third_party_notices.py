# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Writes THIRD-PARTY-NOTICES.txt for the Windows installer.

Run with the staged virtual environment's interpreter: ``python -I third_party_notices.py <runtime dir> <output>``.
It lists the bundled CPython runtime and every installed distribution except VIPER-AI itself, with version, declared
license and the full text of each license file the distribution ships.
"""

from __future__ import annotations

import platform
import re
import sys
from importlib import metadata
from pathlib import Path

_LICENSE_NAME = re.compile(r"(^|/)(licen[cs]e|copying|notice|authors|copyright)[^/]*$", re.IGNORECASE)
_RULE = "=" * 78


def _declared(meta) -> str:
    expression = meta.get("License-Expression")
    if expression:
        return expression
    text = (meta.get("License") or "").strip()
    classifiers = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    if text and len(text) <= 200 and "\n" not in text:
        return text + (f" ({', '.join(classifiers)})" if classifiers else "")
    return ", ".join(classifiers) or ("see license text below" if text else "not declared")


def _license_files(dist) -> list[tuple[str, str]]:
    found = []
    for file in dist.files or []:
        name = str(file).replace("\\", "/")
        if ".dist-info/" in name and _LICENSE_NAME.search(name):
            try:
                found.append((name.split(".dist-info/", 1)[1], Path(dist.locate_file(file)).read_text(encoding="utf-8", errors="replace")))
            except OSError:
                pass
    return found


def main(runtime: Path, output: Path) -> int:
    dists = sorted((d for d in metadata.distributions() if (d.metadata["Name"] or "").lower() != "viper-ai"),
                   key=lambda d: d.metadata["Name"].lower())
    parts = ["VIPER-AI - THIRD-PARTY NOTICES", "",
             "VIPER-AI is licensed under the Apache License 2.0 (LICENSE.txt). The installer also contains the third-party",
             "components listed below, each under its own license terms, reproduced or named here.", "",
             "Contents:", f"  - Python {platform.python_version()} runtime (CPython, Python Software Foundation)",
             "  - Microsoft Visual C++ runtime libraries (vcruntime140.dll, vcruntime140_1.dll)"]
    parts += [f"  - {d.metadata['Name']} {d.version} - {_declared(d.metadata)}" for d in dists]
    parts += ["", _RULE, f"Python {platform.python_version()} (runtime\\)", _RULE, ""]
    parts.append((runtime / "LICENSE.txt").read_text(encoding="utf-8", errors="replace").strip())
    parts += ["", _RULE, "Microsoft Visual C++ runtime libraries", _RULE, "",
              "runtime\\vcruntime140.dll and runtime\\vcruntime140_1.dll are part of the Microsoft Visual C++ Redistributable,",
              "distributed with the CPython runtime under the Microsoft Visual Studio redistribution terms.", ""]
    missing = []
    for dist in dists:
        meta = dist.metadata
        parts += [_RULE, f"{meta['Name']} {dist.version}", _RULE, f"License: {_declared(meta)}"]
        for key in ("Author", "Author-email", "Home-page"):
            if meta.get(key):
                parts.append(f"{key}: {meta[key]}")
        for url in meta.get_all("Project-URL") or []:
            parts.append(f"Project-URL: {url}")
        texts = _license_files(dist)
        if not texts and meta.get("License") and len(meta["License"].strip()) > 200:
            texts = [("License (from package metadata)", meta["License"])]
        if not texts:
            missing.append(meta["Name"])
            parts.append("No license file is shipped with this distribution; its license is the one named above.")
        for name, text in texts:
            parts += ["", f"--- {name} ---", "", text.strip()]
        parts.append("")
    text = "\r\n".join("\n".join(parts).splitlines()) + "\r\n"
    output.write_bytes(("\ufeff" + text).encode("utf-8"))  # UTF-8 with BOM and CRLF
    print(f"  {len(dists)} distributions, {output.stat().st_size // 1024} KB"
          + (f"; without license file: {', '.join(missing)}" if missing else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
