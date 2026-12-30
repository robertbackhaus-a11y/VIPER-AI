# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""The API keys of the language model providers, kept outside ``settings.json``.

``settings.json`` holds no secrets (see :mod:`viper_ai.shared.services.settings`); a key typed into the settings form is written to
``credentials.json`` in the same settings folder, with the file permissions of the user only where the platform has them.  A key in the
environment (``OPENAI_API_KEY``, ``ANTHROPIC_API_KEY``, ``BASALT_API_KEY``) wins over the stored one, so an existing installation that
sets its keys as environment variables keeps working unchanged and the stored key is only a fallback.  Nothing here ever returns a key
for display: :func:`status` reports where a key is configured and at most its last four characters.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from . import settings  # read at call time, so a test can point the settings folder elsewhere

PROVIDERS = ("basalt", "openai", "anthropic")
ENV_VAR = {"basalt": "BASALT_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}


def credentials_path() -> Path:
    return settings.app_dir() / "credentials.json"


def _read() -> dict[str, str]:
    """The stored keys; an unreadable or broken file means no stored key (never raises, never rewrites)."""
    path = credentials_path()
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v) for k, v in raw.items() if k in PROVIDERS and isinstance(v, str) and v.strip()}


def _write(keys: dict[str, str]) -> None:
    path = credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(keys, indent=2, ensure_ascii=False), encoding="utf-8")
    try:  # the user's own keys: owner-only where the platform supports it
        os.chmod(tmp, 0o600)
    except (OSError, NotImplementedError):
        pass
    os.replace(tmp, path)


def credential(provider: str) -> tuple[Optional[str], Optional[str]]:
    """``(key, source)`` with ``source`` ``environment``, ``stored`` or ``None``; never raises."""
    if provider not in PROVIDERS:
        return None, None
    env = os.environ.get(ENV_VAR[provider], "").strip()
    if env:
        return env, "environment"
    stored = _read().get(provider, "").strip()
    return (stored, "stored") if stored else (None, None)


def set_key(provider: str, key: str) -> None:
    """Store ``key`` (an empty string removes it); the environment is left alone."""
    if provider not in PROVIDERS:
        raise ValueError(provider)
    keys = _read()
    key = key.strip()
    if key:
        keys[provider] = key
    else:
        keys.pop(provider, None)
    _write(keys)


def remove_key(provider: str) -> bool:
    """Remove the stored key of ``provider``; ``True`` when one was stored."""
    keys = _read()
    if provider not in keys:
        return False
    keys.pop(provider, None)
    _write(keys)
    return True


def status(provider: str) -> dict[str, Any]:
    """Where the key of ``provider`` comes from, never the key itself."""
    key, source = credential(provider)
    masked = f"…{key[-4:]}" if key and len(key) > 4 else ("••••" if key else None)
    return {"provider": provider, "env_var": ENV_VAR.get(provider), "configured": key is not None,
            "source": source, "stored": provider in _read(), "environment": source == "environment", "masked": masked}
