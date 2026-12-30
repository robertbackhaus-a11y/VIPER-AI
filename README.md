# VIPER-AI

![VIPER-AI](web/static/logo.png)

**Local Investment Decision Support Platform**

Research investments. Understand your portfolio. Compare alternatives. Make your own decisions.

[![Release](https://img.shields.io/github/v/release/robertbackhaus-a11y/VIPER-AI)](https://github.com/robertbackhaus-a11y/VIPER-AI/releases/latest)
[![License](https://img.shields.io/github/license/robertbackhaus-a11y/VIPER-AI)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](pyproject.toml)
![Platforms](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-slategray)

[Download for Windows](https://github.com/robertbackhaus-a11y/VIPER-AI/releases/latest) · [Getting started](#getting-started) · [Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md)

VIPER-AI combines portfolio accounting, fundamental research, market analysis, portfolio construction and AI-assisted reasoning in a local, single-user application. It helps investors understand what they own, evaluate individual investments and explore changes to their portfolios before making a decision.

The financial calculations and rule-based signals come from a deterministic Python engine. Language models interpret the evidence, discuss competing investment theses and explain trade-offs. They do not replace the calculations.

**VIPER-AI is not an autonomous trader. It does not place or execute orders.**

## What can you do with VIPER-AI?

| Investment question | Capability |
| --- | --- |
| How did my portfolio do against a benchmark I chose? | Dated benchmarks per depot and consolidated, time-weighted EUR comparison, risk figures ([handbook](docs/handbook/en/benchmark.md)) |
| How has my portfolio performed? | Multi-portfolio dashboard, historical market values, cash flows, dividends and time-weighted returns |
| How healthy is a business and how is it valued? | Historical fundamentals, financial ratios, trends, current valuation and qualified point-in-time historical multiples |
| Does an investment fit my portfolio? | Side-by-side decision support covering company quality, valuation, portfolio fit and the separate engine signal |
| What would a portfolio change look like? | Compare up to three hypothetical variants against the current composition, with cash, allocation and risk implications |
| Where are my concentrations? | Direct and ETF-derived company exposure, sector look-through, return-correlation clusters and ETF overlap |
| Which candidates merit further research? | Rule-based watchlist evaluation, candidate discovery, strategy suggestions and market intelligence |
| What is the evidence for or against my thesis? | Intelligence analyses with quantitative and qualitative evidence, thesis, counter-thesis and review |
| What changed since my last investment decision? | Monitoring cockpit: theses, fundamentals and valuation, portfolio exposure, corporate events and open revaluations against the last analysed stand |
| How good were my past investment decisions? | Investment review: reconstructed decisions, thesis development, performance contribution and decision quality against the information available at the time |
| What is each depot meant to achieve? | Investment strategy per depot: goal, horizon, principles, long-term/swing corridors, cash reserve and limits, used by planner, construction, decision support, monitoring, review, Intelligence and chat |
| How much risk does my portfolio carry and what happens under stress? | Risk & scenarios: annualised volatility, maximum drawdown, risk contribution per position, currency exposure, freely configurable price/sector/FX stress scenarios, historical stress phases and deviations from the depot strategy |

## Portfolio management

Manage individual portfolios and a consolidated view in one database. Cash, strategy assignments and positions can be scoped to each portfolio.

- Dashboard and position details with historical prices and transaction markers.
- Portfolio history from one month to MAX, where the source data supports it.
- Cost basis, realised and unrealised results, invested capital, dividend income and net flows.
- Time-weighted return with explicit treatment of cash flows and unavailable valuations.
- Transaction import from canonical CSV and Parqet exports, with validation before writing.
- Manual recording, correction and cancellation of executed buys, sells, dividends and depot transfers, with fees, taxes (KapESt, Soli, KiSt, withholding tax), exchange rate and a preview of the financial effect before saving.
- An investment strategy per depot; the consolidated view composes the strategies of the depots.

![Portfolio dashboard using sanitized demo data](docs/images/web-dashboard.png)

*Screenshots use an isolated, sanitized demo copy: held securities remain visible, while quantities, prices, valuations, cash flows and fundamentals are fictional.*

![Portfolio overview](docs/images/web-portfolio.png)

![Position detail](docs/images/web-position.png)

## Investment research and decision support

VIPER separates three investment perspectives rather than combining them into an opaque universal score.

| Perspective | What VIPER examines |
| --- | --- |
| **Company quality** | Revenue and earnings history, margins, cash conversion where meaningful, net debt, ROE and share-count development |
| **Valuation** | Available valuation multiples and historical multiples where filing dates and contemporary market prices allow a reproducible calculation |
| **Portfolio fit** | Existing position, strategy allocation, cash, concentration and known portfolio constraints |

The decision support view compares up to five user-selected securities using these perspectives. The existing position and swing-oriented engine action is displayed separately. Missing or insufficient data remains visible; it is not replaced with invented figures or a generic verdict.

## Portfolio construction

Evaluate your current portfolio and explore alternative allocations without committing a transaction.

- View the composition of a single portfolio or the consolidated portfolio.
- Identify concentration in individual securities and underlying companies, including ETF holdings.
- Examine sector exposure, correlation clusters, and overlap between ETFs.
- Add hypothetical purchases, sales, partial sales and cash changes.
- Compare up to three alternatives with the current portfolio, including differences in allocation and breached constraints.

Scenarios are evaluated in memory. They do not modify holdings, cash records or transaction history. There is no automatic ranking of scenarios.

The existing portfolio action planner complements this view with sequential capital allocation: purchases are sized against remaining capital and the applicable rules rather than calculated independently. The chat defaults to available cash; external funding must be explicitly requested and enabled.

## Investment monitoring

One read-only view answers what changed since the last analysis instead of repeating what is already known.

- Investment theses with their change against the last finished Intelligence case (fingerprint and staleness of the existing reasoning pipeline).
- Fundamental and valuation findings: revenue, earnings, margins, cash flow, debt and share count against the last analysed stand, with data quality, publication time and comparability made visible.
- Portfolio exposure: position weights, concentration, sectors, effective exposure and correlation clusters, scoped to a single depot or the consolidated portfolio.
- Corporate events attributed to the affected positions, watchlist candidates and theses, without duplicate messages and without a second news pipeline.
- Open revaluations with their concrete trigger: only a materially relevant change starts a new LLM run, not every daily price update.

The findings are deterministic Python results; the language model interprets them in the existing Intelligence analysis and is reachable through the same MCP tools and the local chat.

![Monitoring cockpit](docs/images/web-monitoring.png)

## Investment review

One read-only view answers how good the decisions were that were actually made, separated from how they turned out financially.

- Reconstructed investment decisions from the complete transaction history of each depot and security (split-adjusted, transfers included), with the recommendation of the engine and the Intelligence case shown separately from the executed transaction.
- Thesis development: original thesis, counter-thesis and later revaluations, with each assumption next to the stored evidence of both dates; an assumption is never marked confirmed or refuted automatically.
- Performance and contribution per investment since the documented decision, from the depot history of that position (fees, taxes and foreign currencies at the rate of the transaction day), with realised and unrealised results, net dividends and the currency effect of the open remainder kept apart; a figure that cannot be determined is shown as unavailable with the reason.
- Decision quality against the information available at the decision time, not against the later price outcome.
- Recurring patterns and possible systematic weaknesses as observations, without an artificial quality score and without automatic changes to the strategy.

Closed and open investments are covered, individual portfolios and the consolidated portfolio consistently, with a direct link to the original Intelligence analysis. Historical gaps and missing references stay visible.

![Investment review](docs/images/web-review.png)

## Risk & scenarios

One read-only view shows how much risk the selected portfolio carries and what a defined shock would do to it.

- Risk profile: annualised volatility of the portfolio and of each position, maximum drawdown and recovery duration, concentration by position, company and sector, currency exposure from the data actually available.
- Risk contribution per position (its share of the portfolio variance from weight, volatility and the available correlations), aggregated by sector and strategy, kept apart from the capital weight.
- Freely configurable stress scenarios: whole equity market, single sector, single security, a currency against EUR, and combinations; sector and single-security shocks reach ETFs through their constituents. Each scenario shows the projected value of the invested assets, the absolute and relative change, the effect per position, the resulting allocation and new findings against the depot strategy.
- Historical stress phases (2008, 2020, 2022 and a free date range) from the stored price and FX history, with the actual depot development kept apart from the returns of that time applied to today's holdings; missing history is named, never replaced.
- Deviations from the individual depot strategy, for a single depot and for the consolidated portfolio.

Scenarios are simulations, not forecasts. They do not change holdings, transactions or cash values. There is no Monte-Carlo engine, no VaR model and no second risk engine: the calculations reuse `portfolio_history`, `portfolio_risk`, `effective_exposure`, `portfolio_construction` and `depot_strategy`.

![Risk & scenarios](docs/images/web-risk-scenarios.png)

## Intelligence and AI

VIPER is useful without a language model. Its accounting, valuation, risk analysis and scenario calculations are implemented in Python.

For deeper research, the built-in Intelligence workflow uses a language model: local through Ollama or Basalt, or optionally OpenAI or Anthropic (chosen in the settings):

1. Gather the security, market, fundamental and portfolio context.
2. Check the available data and collect evidence.
3. Examine quantitative and qualitative findings.
4. Develop and challenge the investment thesis.
5. Produce a reviewed proposal with its evidence and analysis history.

The local chat can query the same analytical functions. External MCP-capable clients can connect to VIPER's MCP server; the `read` profile exposes 25 read-only tools in v1.13.0.

The model is configurable. VIPER does not require Qwen4 or REAPER-AI.

![Investment decision support](docs/images/web-decision-support.png)

![Investment monitoring: theses, changes since the last analysis, exposure, events](docs/images/web-monitoring.png)

![Investment review: reconstructed decisions, thesis development, contribution and decision quality](docs/images/web-review.png)

![Portfolio construction](docs/images/web-construction.png)

![Sector exposure and ETF look-through](docs/images/web-sectors.png)

![Planner / actions](docs/images/web-planner.png)

![Intelligence workflow](docs/images/web-intelligence.png)

![Tasks](docs/images/web-tasks.png)

*All screenshots use the sanitized demo copy described above. See the [web documentation](docs/web.en.md) for all views and workflows.*

## Architecture

```mermaid
flowchart TD
    W["Local browser · FastAPI"] --> F["VIPER domain engine / tool facade"]
    M["External MCP client"] --> F
    I["Intelligence · LangGraph / Ollama, Basalt, OpenAI or Anthropic"] --> F
    F --> E["Accounting · research · valuation · risk · scenarios"]
    E --> D[("Local SQLite database")]
    E --> R["Discovery & market intelligence reports"]
    S["Windows Task Scheduler / systemd user timers"] --> J["VIPER data jobs"]
    J --> D
    J --> R
    P["Yahoo · ECB · SEC · company IR · ETF providers"] --> J
```

| Layer | Implementation |
| --- | --- |
| Domain engine | Python; deterministic calculations and decision rules |
| Persistence | SQLite, local reports and configuration |
| Web interface | FastAPI, HTML, CSS and vanilla JavaScript; ECharts and Lightweight Charts |
| AI-assisted analysis | LangGraph with local Ollama or Basalt, optionally OpenAI or Anthropic |
| Integration | Model Context Protocol (MCP), local HTTP API and CLI |
| Data maintenance | VIPER-owned task definitions, executed by the operating system scheduler |

The application, portfolio records and computation run locally. Internet access is needed for external data acquisition; model and client configuration determine where AI processing runs.

Further details: [architecture overview](ARCHITECTURE.md) · [technical reference (EN)](docs/trading-agent-architecture.en.md) · [technical reference (DE)](docs/trading-agent-architecture.de.md).

## Data and automation

VIPER maintains its local research data with seven scheduled jobs:

| Job | Purpose |
| --- | --- |
| Market data | Historical and recent security prices |
| FX rates | ECB reference exchange rates |
| Events and news | Company filings and news context |
| Fundamentals and valuation | Financial reporting, gap detection/research jobs and valuation refresh |
| Candidate discovery | Screen the configured candidate universe |
| Market intelligence | Collect relevant market and company events |
| ETF refresh | Update provider holdings and sector allocations |

Availability depends on the security, listing and data provider. Missing data, stale evidence and partially resolved ETF holdings are reported explicitly. A successful scheduled run is not by itself proof that every source supplied complete data.

Tasks are managed from VIPER's web interface or CLI. Windows uses Task Scheduler; Linux uses systemd user timers. The web server is not a second scheduler.

## Getting started

### Windows — recommended

1. Download **VIPER-AI-Setup-v1.13.0.exe** from the [v1.13.0 release](https://github.com/robertbackhaus-a11y/VIPER-AI/releases/tag/v1.13.0), with its `SHA256SUMS.txt`.
2. Run the setup and select an installation folder. The default is `C:\tools\Viper-AI`. No separate Python installation or administrator rights are required by the setup.
3. Start VIPER-AI from the Start menu or the optional desktop shortcut.
4. Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/) if your browser does not open automatically.

The installer includes a private Python runtime and the packaged application. It also offers optional startup at logon. To use chat and Intelligence with a local model, install and start Ollama or Basalt separately and select the provider and an available model in VIPER's settings. OpenAI and Anthropic are optional; store, change or remove their API keys in the settings provider section (kept outside `settings.json`), or set them as environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`), which are still preferred. With a remote provider, questions and tool results then leave your computer.

From PowerShell in the selected installation directory (the example uses the default):

```powershell
cd C:\tools\Viper-AI
.\.venv\Scripts\viper-ai.exe --version
.\.venv\Scripts\viper-ai.exe paths
.\.venv\Scripts\viper-ai.exe start
```

Use the **Stop** button in the web header or `.\.venv\Scripts\viper-ai.exe stop` to stop the web application. Scheduled data jobs are independent of this server.

### Linux — Python package

Requires Python 3.12 or newer, Git and a virtual environment.

```bash
python3 -m venv ~/.local/share/viper-ai/.venv
source ~/.local/share/viper-ai/.venv/bin/activate
python -m pip install "VIPER-AI[web] @ git+https://github.com/robertbackhaus-a11y/VIPER-AI.git@v1.13.0"
viper-ai paths
viper-ai start
```

A conventional pip installation on Windows remains supported as well. See the [installation reference](docs/trading-agent-architecture.en.md#61-installation-and-update-with-pip).

### Prepare your portfolio

A program installation does not include your portfolio database or private market data.

- Reuse an existing compatible VIPER database or initialise an empty database with `viper-ai run Initialize-TradingDatabase.py`. Check the schema and required migrations for the installed release.
- Import transaction history using the Import page. A dry run identifies missing fields and conflicts before import.
- Enter the current cash position and configure portfolio-specific strategies.
- Review and deploy the required data tasks from the Tasks page; populate the relevant market and fundamental data.

The [import guide](docs/trading-import.en.md) documents the CSV and Parqet formats, validation and example files. See the [technical reference](docs/trading-agent-architecture.en.md) for schema and runtime setup.

## Updates and local data

For Windows installer-based installations, run the new release setup and keep the existing installation folder. The installer stops the web application of that installation folder only, backs up the database and task configuration, replaces program files and refreshes existing VIPER scheduled tasks. If a program of the installation is still running, a program file is locked or the process check fails, setup stops before changing anything; if an update fails midway, the previous program files are put back. It can also take over an earlier pip installation in the same folder. It does not remove portfolio data during an update or uninstall.

For pip installations, upgrade to the desired release tag and restart the web and MCP processes. Re-deploy the task definitions. Follow any migration instructions in the [changelog](CHANGELOG.md). Updating to v1.8.0 requires one additive migration: `viper-ai run Migrate-TradingDepotStrategy.py --write`.

```text
<runtime-root>/
  data/               database, reports and market data
  app/universe/       private source and mapping files
  app/data/           private research files
  logs/               task logs
  scheduler/          local task configuration
  backup/             backups
```

The installer folder is the default runtime root on an installer-based installation. Otherwise the defaults are `C:\tools\Viper-AI` on Windows and `~/.local/share/viper-ai` on Linux. An explicitly set `VIPER_TRADING_ROOT` takes precedence; explicit database paths and database settings may override the default database location.

Use `viper-ai paths` to inspect the effective paths. The database and private runtime data are not distributed in the source repository or package.

## MCP integration

Example configuration for an external MCP client on Windows (default installation folder):

```json
{
  "mcpServers": {
    "viper": {
      "command": "C:\\tools\\Viper-AI\\.venv\\Scripts\\viper-ai-mcp.exe",
      "args": [],
      "env": {
        "VIPER_TRADING_ROOT": "C:\\tools\\Viper-AI",
        "TRADING_TOOL_PROFILE": "read"
      }
    }
  }
}
```

Adjust the executable and runtime root for your installation. Use your client's MCP configuration format. The read-only profile is intended for research and analysis.

See [MCP query examples](docs/trading-agent-query-examples.en.md) and [tool profiles](SECURITY.md#mcp-tool-profiles).

### CLI quick reference

Run commands from an activated virtual environment, or invoke the executable from its full installation path.

| Command | Purpose |
| --- | --- |
| `viper-ai --version` | Installed version |
| `viper-ai paths` | Effective runtime and database paths |
| `viper-ai start` / `viper-ai stop` | Start or stop the local web application |
| `viper-ai-web` | Start the web server with a console |
| `viper-ai-mcp` | Serve MCP tools over stdio |
| `viper-ai-orchestrator` | Read-only portfolio report |
| `viper-ai tasks list` / `status` | Inspect data jobs and their state |
| `viper-ai tasks deploy` | Deploy VIPER's task definitions |
| `viper-ai list` | List available commands and scripts |

## Release and roadmap

Current release: **v1.13.0** — portfolio benchmarking, December 2026 (v1.12.0: English user interface as a setting; v1.11.0: watchlist with price, valuation and risk, language model provider as a setting, audit fixes; v1.10.0 — data management and universal CSV import; v1.9.0 — risk and stress scenario analysis).

| Milestone | Status |
| --- | --- |
| Investment Research (v1.3) | Released |
| Investment Decision Support (v1.4) | Released |
| Portfolio Construction (v1.5) | Released |
| Investment Monitoring (v1.6) | Released |
| Investment Review (v1.7) | Released |
| User guide, depot strategy, manual transactions (v1.8) | Released |
| Risk and stress scenario analysis (v1.9) | Released |
| Data management and universal CSV import (v1.10) | Released |
| Watchlist valuation and risk, language model provider (v1.11) | Released |
| Portfolio benchmarking (v1.13) | Released |

[Release notes](CHANGELOG.md) · [Full roadmap](ROADMAP.md) · [All releases](https://github.com/robertbackhaus-a11y/VIPER-AI/releases)

## Documentation

| Topic | English | Deutsch |
| --- | --- | --- |
| **User guide** (every page; also in the app under Handbuch) | [EN](docs/handbook/en/README.md) | [DE](docs/handbook/de/README.md) |
| Web interface, calculation basis, settings and tasks | [EN](docs/web.en.md) | [DE](docs/web.de.md) |
| Architecture and technical reference | [EN](docs/trading-agent-architecture.en.md) | [DE](docs/trading-agent-architecture.de.md) |
| MCP query examples | [EN](docs/trading-agent-query-examples.en.md) | [DE](docs/trading-agent-query-examples.de.md) |
| Transaction import | [EN](docs/trading-import.en.md) | [DE](docs/trading-import.de.md) |
| Entry recommendations | [EN](docs/trading-entry-recommendations.en.md) | [DE](docs/trading-entry-recommendations.de.md) |
| Candidate decisions | [EN](docs/trading-candidate-decision.en.md) | [DE](docs/trading-candidate-decision.de.md) |
| Strategy suggestions | [EN](docs/trading-strategy-suggestion.en.md) | [DE](docs/trading-strategy-suggestion.de.md) |
| Swing promotion | [EN](docs/trading-swing-promotion.en.md) | [DE](docs/trading-swing-promotion.de.md) |

[Contributing](CONTRIBUTING.md) · [Security and MCP configuration](SECURITY.md)

## License

VIPER-AI is open source under the [Apache License 2.0](LICENSE).

Copyright © Robert Backhaus.
