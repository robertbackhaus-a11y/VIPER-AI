# Copyright (C) 2026 Robert Backhaus
# SPDX-License-Identifier: Apache-2.0

"""Where the runtime data of VIPER-AI lives, independent of where the code was installed.

Two layouts run the same code:

* the deployed copy (``C:\\tools\\trading\\app``, written by ``deploy\\Deploy-TradingAgent.ps1``) and the repository checkout (``tools\\trading``): the private files sit in the
  ``universe`` folder next to the code, exactly as before;
* the pip installation (``site-packages\\viper_ai\\app``): the code folder belongs to pip and is replaced on every upgrade, so nothing private may live there.  The private files are
  then read from and written to the runtime root instead: ``<trading root>\\app\\universe`` (the same files the deployed copy uses) and ``<trading root>\\app\\data``.

The trading root is ``C:\\tools\\Viper-AI`` on Windows and ``$XDG_DATA_HOME/viper-ai`` (``~/.local/share/viper-ai``) elsewhere, unless the environment variable
``VIPER_TRADING_ROOT`` names another folder (it must be absolute: a relative root would depend on the working directory of whoever starts a script, for example the
scheduler).  An installation made by the Windows installer is its own root: the installer writes the marker ``viper-ai-install.json`` into the chosen folder, next to
its ``.venv``, and every process of that environment (web, MCP server, scheduled tasks, scripts) finds it through ``sys.prefix``; ``VIPER_TRADING_ROOT`` still wins.  This module is the only place that knows the default: the web front end, the MCP server, the
scheduled tasks and every script derive their paths from it.  Every default runtime path is derived from the root: the database ``<root>\\data\\trading.db``
(:func:`default_db_path`), the data folder with reports and caches (:func:`data_dir`) and the logs (:func:`logs_dir`).  An explicit ``--db`` / ``--db-path`` of a script,
``TRADING_DB_PATH`` of the MCP server and a path saved in the web settings always win over the default.  The task definitions edited in VIPER live in
``<root>/scheduler/tasks.json`` (:func:`tasks_file`), the settings of the web front end in the per-user settings folder (:func:`settings_dir`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Optional, Union

TRADING_ROOT_ENV = "VIPER_TRADING_ROOT"
INSTALL_MARKER = "viper-ai-install.json"  # written by the Windows installer into the installation folder (= the runtime root)
IS_WINDOWS = os.name == "nt"
WINDOWS_DEFAULT_ROOT = r"C:\tools\Viper-AI"


def _xdg(variable: str, fallback: str) -> Path:
    configured = os.environ.get(variable, "").strip()
    return Path(configured) if configured and Path(configured).is_absolute() else Path.home() / fallback


def default_trading_root() -> Path:
    """The root without ``VIPER_TRADING_ROOT``: ``C:\\tools\\Viper-AI`` on Windows, ``$XDG_DATA_HOME/viper-ai`` elsewhere."""
    return Path(WINDOWS_DEFAULT_ROOT) if IS_WINDOWS else _xdg("XDG_DATA_HOME", ".local/share") / "viper-ai"


DEFAULT_TRADING_ROOT = default_trading_root()
CODE_DIR = Path(__file__).resolve().parent
PACKAGED_UNIVERSE = CODE_DIR / "universe"
PACKAGE_NAME = "viper_ai"


def installation_root() -> Optional[Path]:
    """The folder of an installer installation this interpreter belongs to (``<folder>\\.venv`` with ``<folder>\\viper-ai-install.json``), else ``None``."""
    folder = Path(sys.prefix).resolve().parent
    return folder if (folder / INSTALL_MARKER).is_file() else None


def root_without_environment() -> Path:
    """The root a process of this installation uses when ``VIPER_TRADING_ROOT`` is not set: the installer folder, else the default."""
    return installation_root() or DEFAULT_TRADING_ROOT


def trading_root() -> Path:
    """The runtime root (database, logs, scheduler, private files)."""
    configured = os.environ.get(TRADING_ROOT_ENV, "").strip()
    if not configured:
        return root_without_environment()
    root = Path(configured)
    if not root.is_absolute():
        raise ValueError(f"{TRADING_ROOT_ENV} must be an absolute path, got {configured!r}")
    return root


def data_dir() -> Path:
    """``<root>\\data``: the database, the reports (candidate discovery, market intelligence), caches and audits."""
    return trading_root() / "data"


def default_db_path() -> Path:
    """``<root>\\data\\trading.db``: the database every script uses unless it is given ``--db`` / ``--db-path``."""
    return data_dir() / "trading.db"


def logs_dir() -> Path:
    """``<root>\\logs``: the logs of the scheduled tasks."""
    return trading_root() / "logs"


def scheduler_dir() -> Path:
    """``<root>\\scheduler``: VIPER's own state of the scheduled tasks."""
    return trading_root() / "scheduler"


def tasks_file() -> Path:
    """``<root>\\scheduler\\tasks.json``: the changes made in VIPER to the built-in task definitions (schedule, enabled, deleted)."""
    return scheduler_dir() / "tasks.json"


def settings_dir() -> Path:
    """The per-user settings folder of the web front end: ``%LOCALAPPDATA%\\VIPER-AI`` on Windows, ``$XDG_CONFIG_HOME/viper-ai`` elsewhere."""
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "VIPER-AI"
    return _xdg("XDG_CONFIG_HOME", ".config") / "viper-ai"


def legacy_settings_dir() -> Path:
    """The settings folder used up to October 2026 (``%LOCALAPPDATA%\\TradingAgentGui``); only read when :func:`settings_dir` has no settings yet."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "TradingAgentGui"


def is_installed_package(code_dir: Path = CODE_DIR) -> bool:
    """True when this code runs from the pip installation (``viper_ai/app``), not from the deployed copy or the repository."""
    return code_dir.name == "app" and code_dir.parent.name == PACKAGE_NAME and (code_dir.parent / "__init__.py").is_file()


def private_universe_dir() -> Path:
    """The folder of the private universe files (``sector_map_local.json``, ``etf_lookthrough_local.json``, ``etf_holdings_local.json``)."""
    return trading_root() / "app" / "universe" if is_installed_package() else PACKAGED_UNIVERSE


def private_data_dir() -> Path:
    """The folder of private hand-maintained data next to the code (``bae_systems_snapshot.json``)."""
    return trading_root() / "app" / "data" if is_installed_package() else CODE_DIR / "data"


def private_file(directory: Union[str, Path], name: str) -> Path:
    """``directory / name``; only when ``directory`` is the packaged universe folder of a pip installation, the private file of the runtime root instead."""
    folder = Path(directory)
    if is_installed_package() and folder.resolve() == PACKAGED_UNIVERSE:
        return private_universe_dir() / name
    return folder / name
