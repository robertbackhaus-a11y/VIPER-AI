# VIPER-AI

![VIPER-AI, local trading assistant](web/static/logo.png)

Version: v1.5.1 — see [CHANGELOG.md](CHANGELOG.md).

VIPER-AI is a local, single-user trading and portfolio analysis platform for Windows and Linux. It keeps a portfolio, its transactions,
market and fundamental data in one SQLite database, evaluates positions and watchlist candidates deterministically, shows everything in a
local web front end and offers the results through an MCP server to any MCP-capable LLM client. Its own reasoning workflow lets a local
language model weigh theses and counter-theses on top of the engine's figures. Python does every calculation, every decision and every
write; the model only interprets. VIPER-AI analyses and simulates only: **it never places an order.**

## Functions

- **Web front end** (the only user interface, no Qt; `viper-ai-start` / `viper-ai start`, in the browser on `http://127.0.0.1:8765/`):
  dashboard with market value, cost basis, results, portfolio history up to MAX and allocation, portfolio and position detail with price
  charts, transactions, planner, watchlist with its actions, master data (gaps, checked corrections, change log), sectors and effective
  exposure, portfolio construction, Intelligence, tasks, transaction import, chat with a local Ollama model, settings.
- **Portfolio analysis:** SELL / TRIM / HOLD / ADD for held positions, watchlist candidate status, strategy suggestion, Swing promotion,
  the portfolio action planner, sector overview and effective exposure through ETFs, candidate discovery and market intelligence.
- **Portfolio construction:** the composition of the total or one depot (allocation, cash, concentration by position and by company
  including ETF holdings, sectors, correlation clusters, ETF overlap, quality and valuation per position) and up to three what-if
  variants side by side, checked with the planner's sector, correlation and capital rules. Simulation only, no ranking, no order.
- **Intelligence / reasoning:** per security observe, data check, quantitative and qualitative analysis, thesis and counter-thesis with
  cited evidence, risk context and a reviewed proposal, stored with its protocol and re-evaluated when prices, news or the position change
  (LangGraph). A proposal is never an order.
- **Import:** canonical CSV or Parqet export, always checked as a dry run first.
- **MCP server:** server-side tool profiles; the profile `read` offers the 19 read-only tools only.
- **Tasks:** seven scheduled data tasks (market data, ECB FX rates, SEC events, news, fundamentals with valuation and automatic gap completion, ETF holdings). VIPER owns their
  definitions; the Windows Task Scheduler and systemd user timers on Linux are only the backends that run them (`viper-ai tasks`).

## Release state

- **Current release: v1.5.1** (Candidate Discovery Fix: the discovery history fetcher uses the constant `WATCHLIST_HISTORY_RANGE` that the market-data module exports; before, every symbol raised `AttributeError` and no symbol delivered market data). The v1.5.1 update requires no migration. Install release tags only, never the moving `main` branch.
- Changes after a release are listed under `[Unreleased]` in the [changelog](CHANGELOG.md).
- Plan and architecture (in German): [ROADMAP.md](ROADMAP.md), [ARCHITECTURE.md](ARCHITECTURE.md).

## Installation

**Windows (standard):** `VIPER-AI-Setup-v1.5.1.exe` from the [release page](https://github.com/robertbackhaus-a11y/VIPER-AI/releases)
(check it against `SHA256SUMS.txt`). It needs no Python and no administrator rights. The installation folder is freely chosen
(default `C:\tools\Viper-AI`) and becomes the runtime root: database, logs, scheduler data, backups and the private files live in it.
The installer brings its own Python runtime and a virtual environment with VIPER-AI and the web front end, creates the start menu entries
(start, stop), optionally a desktop shortcut and the start at logon.

**pip (Windows and Linux, Python 3.12 or newer):**

```powershell
py -3.12 -m venv C:\tools\Viper-AI\.venv
C:\tools\Viper-AI\.venv\Scripts\python.exe -m pip install "VIPER-AI[web] @ git+https://github.com/robertbackhaus-a11y/VIPER-AI.git@v1.5.1"
```

The extra `web` brings the web front end and the reasoning workflow (`fastapi`, `langgraph`, `langgraph-checkpoint-sqlite`). On Linux create the environment with `python3 -m venv` and use `bin/` instead of `Scripts\`. Do not move a pip
environment after it is created: the command starters contain its path.

## Update

**Installer:** run the new `VIPER-AI-Setup-v<version>.exe`; it proposes the folder of the existing installation. It stops the running web
front end, saves the database and `scheduler\tasks.json` to `backup\update-<version>-<time>`, replaces only the program files (`.venv`,
`runtime`) and deploys the scheduled tasks again. It refuses to update while a scheduled task of the installation is running. An earlier pip
installation in the same folder (`<folder>\.venv`) is taken over in place: data, private files, settings and tasks stay, nothing is rebuilt.
Uninstalling removes the program files only; before it, `viper-ai tasks delete --all` removes the scheduled tasks if they are no longer wanted.

**pip:**

```powershell
C:\tools\Viper-AI\.venv\Scripts\python.exe -m pip install --upgrade "VIPER-AI[web] @ git+https://github.com/robertbackhaus-a11y/VIPER-AI.git@v<new version>"
```

Then stop VIPER (`viper-ai stop`) and start it again, restart running MCP processes and run `viper-ai tasks deploy`, so the scheduled tasks
match the installation.

## Runtime data

The database, logs, scheduler data, backups and the private `*_local.json` files are not part of the package. `pip install`, `--upgrade`
and `uninstall` never change them. They live under the runtime root: the installation folder of the Windows installer (marked by `viper-ai-install.json`), otherwise
`C:\tools\Viper-AI` on Windows and `~/.local/share/viper-ai` on Linux; the environment variable `VIPER_TRADING_ROOT` overrides both;
the database is `<root>\data\trading.db`. The default comes from one place (`tools/trading/runtime_paths.py`), so the web front end,
the MCP server, the scheduled tasks and the scripts use the same root and database; an explicit `--db`, `TRADING_DB_PATH` or a database
saved in the settings wins. `viper-ai paths` shows the folders in use.

## Entry points

| Command | Purpose |
|---|---|
| `viper-ai` | `--version`, `list` (all commands), `paths`, `run <Script.py> [args]` |
| `viper-ai-start` / `viper-ai start` | standard start: VIPER in the browser, no console window; a running VIPER is reused |
| `viper-ai stop` | stop the running web front end (`--port`); the same as the Stop button in the web header |
| `viper-ai-web` | the same with a console (`--port`, `--db`, `--no-browser`) |
| `viper-ai-mcp` | MCP server over stdio |
| `viper-ai-orchestrator` | portfolio-wide read-only report |
| `viper-ai-import-transactions` / `viper-ai-import-parqet` | transaction import (dry run by default, `--write` imports) |
| `viper-ai-refresh-etf` | ETF holdings and sector data (dry run by default) |
| `viper-ai tasks list` / `status` / `deploy` / `edit <task>` / `delete <task>` / `restore <task>` / `run <task>` | the seven VIPER tasks: VIPER's definitions, deployed to the Windows Task Scheduler or systemd user timers ([web.en.md, section 7](docs/web.en.md#7-tasks-scheduled-tasks)) |
| `viper-ai-task` | task launcher without a console window |

`viper-ai list` lists the others. `-h` / `--help` of a command only prints its help and never starts a job.

## Start

```powershell
viper-ai --version
viper-ai paths
viper-ai tasks deploy
viper-ai start
```

The scheduled tasks run through the operating system's scheduler; VIPER itself never starts a job on its own. `viper-ai-start --no-browser`
in the Windows startup folder starts the user interface at logon.

![Dashboard with fictional demo data](docs/images/web-dashboard.png)

More views (fictional demo data): [web.en.md, section 8](docs/web.en.md#8-views).
An MCP client starts the server like this; the profile `read` offers the read-only tools only (profiles:
[SECURITY.md](SECURITY.md#mcp-tool-profiles)):

```json
"trading": { "command": "C:\\tools\\Viper-AI\\.venv\\Scripts\\viper-ai-mcp.exe", "args": [],
             "env": { "VIPER_TRADING_ROOT": "C:\\tools\\Viper-AI", "TRADING_TOOL_PROFILE": "read" } }
```

## Documentation

The technical documentation exists in German and English with the same content.

| Topic | English | Deutsch |
|---|---|---|
| Web front end (pages, API, start, calculation basis) | [web.en.md](docs/web.en.md) | [web.de.md](docs/web.de.md) |
| Architecture reference (modules, values, MCP tools, paths, installation, production setup) | [trading-agent-architecture.en.md](docs/trading-agent-architecture.en.md) | [trading-agent-architecture.de.md](docs/trading-agent-architecture.de.md) |
| Queries and examples for the MCP tools | [trading-agent-query-examples.en.md](docs/trading-agent-query-examples.en.md) | [trading-agent-query-examples.de.md](docs/trading-agent-query-examples.de.md) |
| Transaction import (canonical CSV, Parqet) | [trading-import.en.md](docs/trading-import.en.md) | [trading-import.de.md](docs/trading-import.de.md) |
| Swing entry recommendations | [trading-entry-recommendations.en.md](docs/trading-entry-recommendations.en.md) | [trading-entry-recommendations.de.md](docs/trading-entry-recommendations.de.md) |
| Watchlist candidate decision status | [trading-candidate-decision.en.md](docs/trading-candidate-decision.en.md) | [trading-candidate-decision.de.md](docs/trading-candidate-decision.de.md) |
| Watchlist strategy suggestion | [trading-strategy-suggestion.en.md](docs/trading-strategy-suggestion.en.md) | [trading-strategy-suggestion.de.md](docs/trading-strategy-suggestion.de.md) |
| Watchlist-to-Swing promotion | [trading-swing-promotion.en.md](docs/trading-swing-promotion.en.md) | [trading-swing-promotion.de.md](docs/trading-swing-promotion.de.md) |

Configuration and runtime paths: architecture reference, section 6. Production setup, scheduled tasks, the former installation and the
rollback: [section 6.1](docs/trading-agent-architecture.en.md#61-installation-and-update-with-pip). Development rules:
[CONTRIBUTING.md](CONTRIBUTING.md). Security: [SECURITY.md](SECURITY.md).

## License

Apache License 2.0, see [LICENSE](LICENSE).
