# Changelog

## [1.13.1] - 2026-12-29

Correction release. The dashboard strategy allocation showed only a grey ring for a depot whose strategy assignments or valuations were incomplete, and the benchmarking page offered no way to manage or switch the reference. Two additive tables (`benchmark_definition`, `benchmark_default`; schema in `benchmarking._ensure`, created on first use or by the repeatable `tools/trading/Migrate-TradingBenchmarkDefinitions.py`), no new dependency, no change to existing strategy assignments or their history.

### Fixed
- Dashboard strategy allocation (`/api/portfolio` → `dashboard.js`): display-only shares of the **valued** part of the depot (positions with an EUR valuation), shown even when some valuations or strategy assignments are missing. Long-Term, Swing, Tactical and "Nicht zugeordnet" are separate segments; Tactical is a strategy of its own. Notes under the chart name the basis ("bewerteter Depotwert"), the number of positions without EUR valuation (not in the chart) and the number without a valid strategy assignment (shown as "Nicht zugeordnet"), in German and English. The ring is never replaced by a note.
- OpenAI and Anthropic provider reliability (`viper_ai/shared/services/llm_client.py`): the Anthropic adapter forwards thinking deltas and maps provider errors to the failing step (authentication, permission, rate limit, request, model) instead of a general provider error. API keys can be stored, changed or removed in the settings (`viper_ai/shared/services/credentials.py`, `credentials.json` in the settings folder, outside `settings.json`); a key from the environment variable (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `BASALT_API_KEY`) is still preferred. **Verbindung testen** checks key, reachability, model list and one short inference separately.
- Settings page: opens at once whatever the provider's state. The key status (`GET /api/providers`), the model list (`GET /api/providers/models`) and the diagnosis load on their own. One provider selection only (the settings form); the provider section follows it. The diagnosis shows a stored key as "hinterlegt".
- Standard benchmark seeding (`benchmarking.seed_standard`): ISIN IE00B4L5Y983 is the iShares Core MSCI World UCITS ETF (IWDA), not the MSCI World Net Total Return index. No verified index series is available, so the SPDR MSCI World UCITS ETF (SPPW, ISIN IE00BFY0GT14) with adjusted history is offered as the explicitly marked substitute reference "MSCI World (ETF, bereinigt)". The standard is recognised by its content, not by its name or the interface language, so a renamed standard is found again and a repeated migration changes nothing.

### Kept strict
- The planner, portfolio construction, depot strategy, monitoring and risk analysis keep using the strict allocation fields, which stay unavailable when valuations or assignments are incomplete. The display-only shares never feed planner, sizing or guardrail logic.

### Added
- Benchmark management (page **Benchmarking** → **Benchmarks verwalten**, also on **Depotstrategie**): create named benchmarks of single indices, ETFs and weighted combinations; **Bearbeiten** loads one into the form (components, weights, substitute mark), **Umbenennen** jumps to its name, **Löschen** removes it. Dated assignments of the selected view can be deleted individually (`DELETE /api/benchmark-assignments`); stored history is never rewritten. Invalid input is refused with a message that names the problem (no security chosen, a security twice, weight outside 0–100 %, weights not adding up to 100 %, name missing or taken).
- Direct benchmark selection on page **Benchmarking**: the shown choice is always the one calculated. The standard benchmark of the view is preselected; "Historisch zugeordnete Depotbenchmark" stays its own choice. A temporary comparison writes nothing.
- A standard benchmark per view: one depot or the total (`POST /api/benchmark-default`, an empty id removes it, also on a database that never had one). It never overwrites an existing individual assignment.

## [1.13.0] - 2026-12-29

Portfolio benchmarking. One additive table (`benchmark_assignment`, created with the first saved assignment), no new dependency.

### Added
- Benchmark per depot and an independent one for the consolidated view (page **Depotstrategie**): index, ETF or weighted mix, dated, earlier assignments kept. Securities of type `index` can be created through the watchlist onboarding; assigned references join the market data import without creating positions or transactions.
- Page **Benchmarking**: 1M to MAX and custom periods, time-weighted return of depot and benchmark in EUR, difference, relative development, index chart (start 100), volatility, drawdown, recovery, beta, tracking error, information and Sortino ratio, absolute result contributions per position, sector, strategy and currency.
- Compact benchmark context on dashboard, investment review, monitoring, intelligence and chat and in the reasoning evidence; MCP READ tool `get_benchmark`.
- Handbook chapter Benchmarking (German and English).

### Not available
- Sharpe ratio (no risk-free series), cash contribution and relative attribution (no historical cash balance or index weights).

## [1.12.0] - 2026-12-29

English user interface. German stays the default; English is a choice in the settings. No schema change, no new dependency.

### Added
- Setting `language` (`de` or `en`, page **Einstellungen**, field **Sprache / Language**): menus, tables, messages, status texts, numbers and dates in the chosen language (English: 1,234.56 € and 29 Dec 2026). The page reloads after a change; the handbook opens in the same language.
- Translation table `viper_ai/shared/en.json` (German text → English, about 2,700 entries) shared by the server and the browser (`GET /api/i18n`), and `viper_ai/shared/i18n.py` (`T`, number, date and input formats of the chosen language). A text without an entry stays German. Module constants stay German and are translated where they are used; codes, database values and broker import formats are never translated.
- Engine messages shown on the pages (manual transactions, master data, universal import, depot strategy, watchlist, broker reconciliation, risk profile, stress tests, investment review, depot history) go through `tools/trading/engine_i18n.py` (in the deploy manifest); without the `viper_ai` package the engine stays German.
- Chat and Intelligence answer in the chosen language. Stored analyses and chat histories keep their language.
- Test `tests/test_i18n.py`: every literal text passed to `T` in Python and JavaScript has an English entry with the same placeholders.

### Changed
- Form input follows the language (`parse_number` / `parseNumber`): German with a decimal comma (a point is accepted too), English with a decimal point and optional thousands commas.
- Task status: the severity of a task result comes from its result code and data level instead of the German text.
- Version 1.12.0. The command line, task logs and the MCP server for external clients stay German.

## [1.11.0] - 2026-12-29

Watchlist with price, valuation and risk instead of the momentum score, the language model provider as a setting, and the fixes of the v1.10.0 audit. No schema change; the extra `web` gains the optional dependencies `openai` and `anthropic`.

### Added
- Watchlist table rebuilt around price, valuation and risk (page **Watchlist**): name with symbol, "im Bestand" and a data-quality warning; price (unadjusted close, trading currency, price date); distance to the 52-week high; editable target entry price with its distance or "erreicht"; risk 1–100 (rank of the one-year volatility among the stocks of the whole watchlist, ETFs and fewer than 20 rated stocks without risk); P/E ("Verlust" for a loss); FCF yield; debt in years ("netto keine", "kein Überschuss", banks and insurers without). Default sort risk ascending, empty values last. Missing values are "—" with the reason in the tooltip. New read-only module `tools/trading/watchlist_metrics.py` (reuses `trading_analytics` and `valuation_metrics`; in the deploy manifest).
- GUI action `set_watchlist_target_entry` (`watchlist_admin.set_watchlist_target_entry`, MCP tool, `GUI_ACTIONS`, never offered to the chat): sets or clears `watchlist.target_entry` (finite number > 0, decimal comma or point) and `updated_at` only; no schema change, no order, no planner decision. Saved by "Übernehmen" through `/api/watchlist/{id}/edit` (strategy, priority, target entry, sector).
- `get_watchlist` parameter `offset` and answer field `next_offset`: a table answer cut at the size budget is fetched in parts by the web front end, the later parts from the view of the first call (60 seconds); the limits stay unchanged.
- Language model provider as a setting (`llm_provider`): besides the local **Ollama**, chat and Intelligence can use a local **Basalt** server (OpenAI-compatible API, default `http://127.0.0.1:8080/v1`, model `qwen4`), **OpenAI** or **Anthropic** (`viper_ai/shared/services/llm_client.py`). URL and model per provider on the settings page; header status and diagnostics follow the active provider. API keys only from the environment (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, optional `BASALT_API_KEY`), never in `settings.json`. New dependencies of the extra `web`: `openai` 3.76.1, `anthropic` 2.25.0 (imported only when chosen).

### Fixed
- Security: the web server accepts every request, reads included, only with the host `127.0.0.1:<port>` or `localhost:<port>` of this server (a DNS-rebinding page could read holdings, transactions and settings by GET).
- Depot history: depot transfers, deliveries and opening holdings (TRANSFERIN/TRANSFEROUT) count as a cash flow at the market value of the day instead of the cost basis; a transfer with a book gain no longer shows a loss in the source depot and a gain in the target depot.
- Manual booking: transaction, strategy, realized result and cash in one database transaction; a failing follow-up step leaves nothing behind. A depot transfer links both rows in the incoming booking.
- Several entries at once: when a row fails only while booking, only the booking tables (transactions, positions, strategy assignments, campaigns, capital state, imports) and the securities the batch created are put back; market data, FX rates, news and valuations a scheduled task wrote meanwhile stay (before: the whole database was restored from a copy).
- Universal import: negative fees or taxes are refused instead of imported with a flipped sign.
- `Reset-TradingDb.py` uses the schema of `Initialize-TradingDatabase.py` (four tables were missing in its old copy).
- Uploaded import files in `web-import` are deleted after one day; the release workflow runs the tests before building the installer.
- Header on narrow windows (down to 360 px): no button is cut off.

### Changed
- `get_watchlist(table=true)` row shape: the fields of `watchlist_metrics` (`price`, `price_currency`, `price_date`, `to_high_pct`, `target_entry`, `target_gap_pct`, `volatility_pct`, `risk`, `pe`, `fcf_yield_pct`, `debt_years`, `valuation_date`, `na`) instead of `rank`, `score`, `as_of`, `added_at` and `annotated`; `sector_public` only when it differs from the sector. The compact and the detail answer keep rank and score. The web table drops the columns Symbol, Rang, Score, Status, Daten, Bestand, Bewertet am and ISIN and addresses its columns by key instead of position. Momentum score, classification, entry status, planner and thresholds are unchanged.
- Version 1.11.0. Tool counts in the architecture documents and SECURITY.md corrected (24 READ tools, eleven GUI actions).

## [1.10.0] - 2026-12-27

Data management and universal import: VIPER-AI can be kept without Parqet, by entries in the web interface and by CSV files of any layout. No schema change, no new dependency, no second import, booking, valuation or performance engine, no broker API, no PDF or LLM document recognition.

### Added
- Page **Kapital** (`web/static/js/capital.js`): cash of the depot as a new balance, deposit or withdrawal (`Manage-TradingCapitalState.record_cash`); stock split with a preview of the positions of every depot (`Manage-TradingCorporateActions.split_and_rebuild`, split and rebuild in one transaction). Endpoints `GET/POST /api/capital-state`, `GET /api/corporate-actions/{id}`, `POST /api/corporate-actions/split`.
- Opening holding (takeover of an existing depot without its full history): kind **Anfangsbestand (Übernahme)** in the transaction form with takeover date, shares, cost basis or average price, original purchase date, currency, strategy and cash on that date. Stored as `TRANSFERIN` with the origin `opening_takeover`; no invented purchase. Depot history counts it with its market value on the takeover date, Investment Review shows the limited history.
- Several transactions at once (Transaktionen → **Mehrere erfassen**, `manual_transactions.batch`, `POST /api/manual-transactions/batch`): rows added, edited, removed or pasted from the clipboard; depot, broker and currency for all rows; one check of all rows on a copy of the database with errors per row; booking all or nothing through the path of a single entry; a table sent twice books nothing twice.
- Universal CSV import (`tools/trading/universal_import.py`, format **Universelles CSV (Feldzuordnung)** on the page Import): detection of encoding and delimiter, sample rows, proposed and editable column mapping (date, kind, ISIN, WKN, symbol, name, shares, price, amount, fees, taxes, exchange rate, net amount, currency, broker, reference, target depot, note), date and number format per column (an ambiguous value such as 1.085 needs a choice), mapping of transaction labels, reusable import profiles, downloadable VIPER CSV template with fictional data. The valid rows become a canonical file for the existing check, duplicate detection, plan, confirmation and booking; incremental, a missing row is never a deletion. Deposits, splits, bonus shares, interest and reversals are never imported. A row the depot already holds by any input way is skipped. Endpoints `/api/import/universal/analyse`, `/normalize`, `/api/import/profiles`, `/api/import/template`.
- Reconciliation with the broker (`tools/trading/broker_reconciliation.py`, page Kapital, `POST /api/reconciliation`): shares and cost basis per position and the cash of the broker statement against VIPER-AI, positions known to one side only, transactions that look like the same booking entered twice. Read only, no automatic correction.
- Handbook chapter **Kapital** and sections on several transactions, the opening holding and the universal CSV import, German and English.

### Changed
- Version 1.10.0; the import page asks for the target depot explicitly; row errors of the universal import in German; the result of an import shows the number of rows of the file (was "None"). Deploy manifest with `universal_import` and `broker_reconciliation`; README, ROADMAP, ARCHITECTURE and web documentation updated.

## [1.9.0] - 2026-12-27

Risk and stress scenario analysis. No new dependency, no Monte-Carlo engine, no VaR model, no second risk or valuation engine, no broker connection, no orders.

### Added
- Risk profile (`tools/trading/portfolio_risk_profile.py`): annualised volatility from the daily returns of the depot value on trading days, with purchases, sales and dividends taken out; maximum drawdown and recovery duration on the flow-adjusted value index; concentration by position, company and sector; currency exposure by quote currency. Reuses `portfolio_history`, `portfolio_risk`, `effective_exposure`, `depot_strategy`.
- Risk contribution per position (`portfolio_risk_profile.risk_contributions`): capital weight, volatility in the trading currency, available correlations, share of the portfolio variance and marginal contribution, aggregated by sector and strategy, kept apart from the capital weight; positions without price history or correlations are named and left out of the basis. No overall risk score.
- Stress scenarios (`tools/trading/portfolio_stress.py`): shocks on the whole equity market, a sector, a single security and currencies against EUR, freely combined; sector and single-security shocks reach ETFs through their constituents (look-through), each constituent once. Projected value of the invested assets without cash, absolute and relative change, effect per position, resulting allocation and new findings against the depot strategy. Simulations only.
- Historical stress phases (`tools/trading/historical_stress_phases.py`): 2008, 2020, 2022 and a free date range; the actual depot development (time-weighted return, largest decline) is kept apart from the historical returns applied to today's holdings. Only series that cover the whole window are used; missing history is named, never replaced.
- `tools/trading/risk_cockpit.py` composes the three modules for one depot or the total. MCP READ tool `get_risk_scenarios` (compact by default, own scenarios and a free window as parameters; profile `read` now has 24 tools).
- Menu item **Risiko & Szenarien** (page `web/static/js/risk.js`, view `viper_ai/shared/viewmodels/risk.py`, endpoint `GET /api/views/risk`) with own scenarios, a scenario comparison and a free historical window, for a single depot and for the consolidated portfolio. The Intelligence analysis receives the risk context of the analysed position.
- Handbook chapter **Risiko & Szenarien** in German and English with screenshot, calculation basis and practical examples.

### Changed
- Version 1.9.0; deploy manifest with the new modules (`portfolio_risk_profile`, `portfolio_stress`, `historical_stress_phases`, `risk_cockpit`), README, ROADMAP, ARCHITECTURE and the architecture documents updated.

## [1.8.0] - 2026-12-24

User guide, investment strategy per depot and manual transactions. One additive table (`depot_strategy`), no new dependency, no second
strategy, valuation or booking engine, no broker connection, no orders.

### Added
- User guide in German and English (`docs/handbook/`, one source for the repository and the web interface): one chapter per menu item with
  purpose, screen with labelled screenshots (fictional demo data), step-by-step instructions, metrics and data sources, interpretation,
  examples, interplay and troubleshooting; glossary and troubleshooting chapters. Menu item **Handbuch** with table of contents, search and
  language switch; a **?** button in the header opens the chapter of the current page. Packaged as `viper_ai.handbook` and installed with
  the setup; served locally under `/handbook`.
- Investment strategy per depot (`tools/trading/depot_strategy.py`, page **Depotstrategie**): investment goal, horizon, orientation and
  principles as text; long-term/swing corridors, cash reserve, external funding, single-security, initial swing, sector and correlation
  limits and the swing rules (top-ups, stop loss, profit targets) per depot. An empty value is the standard value, so depots without own
  values behave as before. The consolidated view composes the depots (reserve = sum, shares and limits weighted by depot value, number of
  top-ups = minimum, external funding only if every depot allows it). Used by planner and capital allocation, decision support, portfolio
  construction, sectors, Intelligence and chat (new READ tool `get_depot_strategy`; the MCP profile `read` now has 23 tools), monitoring
  and review (block "Maßstab: Depotstrategie"). The strategy assignment of single securities (Long-Term/Swing) stays separate.
- Manual transactions on the page **Transaktionen** (`tools/trading/manual_transactions.py`): record executed buys, sells, dividends and
  depot transfers with depot, security or new ISIN, date and optional time, shares, price, trading currency, gross amount, exchange rate,
  fees, KapESt, Soli, KiSt, withholding tax, net amount (checked against gross ± fees ± taxes), broker, reference and note. "Auswirkung
  prüfen" shows the booking, conversion, position before and after, realised result and cash before saving; saving is possible only for
  exactly the checked values. Correct stored transactions and cancel manual ones; holdings, cost basis and the realised results of all
  later sales are recomputed. Optional cash adjustment as a new cash state. Every booking runs through the existing import pipeline
  (average cost, strategy and swing campaign reconciliation, duplicate detection); details are kept in the transaction notes.

### Fixed
- Sectors page: the strategy column showed `StrategyType.LONG_TERM` instead of the value.
- Monitoring: exposure findings are shown as readable text instead of raw codes.
- The overview lists (`dl.kv`) no longer squeeze a value into one character per line when a label is long (sectors overview).

### Upgrade
- Run the setup as usual, then once: `viper-ai run Migrate-TradingDepotStrategy.py` (dry run) and
  `viper-ai run Migrate-TradingDepotStrategy.py --write`. The migration only creates the empty table `depot_strategy`; existing data is not
  changed. Without it the page Depotstrategie shows the standard values and saves nothing, and everything else works as in v1.7.2.

## [1.7.2] - 2026-12-24

Installer fix release. No functional change, no migration, no dependency change.

### Fixed
- `installer/viper-ai.iss`: the process check of the installation was invalid WQL (the installation folder was inserted without escaping),
  so a running web front end was neither found nor stopped. An update with VIPER running then failed on a locked program file, and the
  rollback could not bring back the program folder that had already been deleted, leaving an unusable installation.
- The process check is escaped completely (backslashes, quotes, `[`, `_`, `%`) and limited to the processes of this installation folder
  (executables in `<folder>\.venv\` or `<folder>\runtime\`, or a launcher command line naming `<folder>\.venv\` and VIPER).
- The graceful shutdown request goes to port 8765 only when the listening process belongs to this installation; another VIPER installation
  is never stopped.
- A failed process check is no longer read as "nothing running": setup stops with a message before changing anything.
- Program folders are moved aside before the update instead of deleted. A locked file stops setup before any change; a failed or
  cancelled update puts the previous `.venv` and `runtime` back; after a successful update the old folders are removed.

### Upgrade
- Run the setup as usual. Updating from v1.7.1 with VIPER running is safe with the v1.7.2 setup.

## [1.7.1] - 2026-12-23

Code quality and financial correctness of the v1.6.0/v1.7.0 review and monitoring layer (audit findings F-01 to F-20). No new table, no
migration, no new dependency, no new engine.

### Fixed
- Position reconstruction (F-01, F-02): `investment_review` replays the complete transaction history of each depot and security with
  `transaction_import.apply_cost_basis` and the split factors of `corporate_actions`; the window (`since`/`until`) and `limit` only choose
  what is reported, never the starting position. Transfers in and out move shares, a sale beyond the holding is reported as
  `verkauf_ohne_bestand` and never produces negative shares, and the classification (first purchase, increase, partial or full sale,
  re-entry) follows the actual position.
- Currencies and cash flows (F-03 to F-06, F-16, F-20): the depot history converts every transaction at the ECB rate of its own day;
  a day without a rate makes the affected value unknown and is named, never added unconverted. The position performance of the review is
  the depot history of that single position (cash flows with fees and taxes, dividends net, days without a price bar included), cost basis
  per depot and security, no double counting in the consolidated view. A realized gain stored in a foreign currency is shown in that
  currency and not as EUR; holdings totals list the excluded currencies (`realized_excluded`) and convert dividends at the payment day.
  The currency effect is computed only for the open remainder and only when determinable, otherwise `null` with the reason.
- Analysis cases (F-07, F-08): a decision is linked only to a FINISHED case available on the transaction day for the same depot (or a
  depot-neutral case, marked as such); the last fitting case wins, RUNNING and FAILED cases never count. Assumptions are never marked
  confirmed or refuted: they stay `nicht ueberpruefbar`, with the stored evidence of both dates side by side.
- Contract value `gegenreichtung` is now `gegenrichtung` (F-12).
- Analysis links in review and monitoring open the case (`#/analysis/<case id>`), otherwise the intelligence overview (F-13).
- The run memo keys of holdings, sectors and composition include the portfolio scope, so a depot run never reuses consolidated values (F-09).

### Changed
- Performance (F-10, F-14, F-19): the thesis development is computed once per cockpit call and only for traded securities; a thesis
  comparison without stored observation reads the current fingerprint instead of a full `gather()`; the revaluation triggers reuse the
  thesis and fundamental rows of the same cockpit run and the summary is counted from those rows; the staleness check reuses
  `fingerprint()` instead of six separate queries.
  Measured on a read-only database copy (median of 3 runs): review cockpit 6.98 s -> 0.98 s, monitoring cockpit 15.99 s -> 7.74 s.
- Response size (F-11): the review cockpit returns the decisions once; the deviations block is a flat row list, the strategy context is
  reduced to ids, dates and counts, the quality criteria carry no copy of their evidence, the deviation list only holds decisions with
  an assignable case; with `security_id` a review stays below 10 KB. Acceptance: `docs/evaluations/ABNAHME-v1.7.1.md`.
- Interface changes: `get_investment_review` and `get_investment_review_cockpit` accept `security_id`; `limit` now caps the number of
  securities reported (the history of a reported security is always complete). `investment_review.review()` no longer contains
  `thesis_development` (it is a block of the cockpit). New decision kinds `transfer`, `verkauf_ohne_bestand`, new state `uebertragen`.
  `realized_eur` is `null` for positions stored in another currency (`realized_local`/`realized_currency` instead); `performance()`
  reports `available: false` when a day with payments has no EUR rate. Sector contributions use the sector assignment.

### Dependencies
- No change.

### Upgrade
- No database migration and no scheduler change. Restart the local web process and any running MCP process after updating.

## [1.7.0] - 2026-12-23

### Investment Review
- New read-only module `tools/trading/investment_review.py` reconstructs the decisions that were actually made: transactions per security and depot, set against the `analysis_case` entries and the strategy/swing assignment that preceded them. The engine recommendation and the executed transaction stay separate fields; a thesis is only linked where a defensible time and content connection exists, otherwise the gap is reported as a data gap.
- Thesis development (IR03) compares the original thesis, the counter-thesis and later revaluations against the original analysed stand, and marks which assumptions are confirmed, refuted or still unverifiable. It reuses the existing Intelligence history and the v1.6.0 monitoring findings; no historical analysis is invented.
- Performance and contribution (IR04) reuses the existing performance calculation: development since the purchase or the documented decision, realised and unrealised results, dividends and currency effects kept apart where the data allows it, contributions per position, sector and strategy, long-term and swing investments treated separately. No look-ahead: a figure only uses information available at the decision time.
- Decision quality (IR05) is reported separately from the financial outcome: whether the decision was defensible given the information available then, the deviation between analysis, recommendation and transaction, and recurring patterns with their evidence timestamps. No artificial quality score, no automatic change of the investment strategy.
- New read-only tool `get_investment_review_cockpit` (`tools/trading/review_cockpit.py`) composes the review blocks — reconstructed decisions, thesis development, performance and contribution, closed and open investments, deviations between recommendation and transaction, findings — in one call, for a single depot and the consolidated portfolio, with links into the original `analysis_case` analyses. `get_investment_review` exposes the per-security review. No new table, no second valuation, performance, risk or reasoning engine.
- Web page Review (`web/static/js/review.js`, endpoint `/api/views/review`) in the existing warm-paper design; the findings are also reachable through the local chat and MCP.

### Performance (IR07)
- The monitoring view no longer recomputes the same portfolio context per security: `viper_reasoning.py` gained a run-bound memo (`run_memo()`, ContextVar) for the orchestrator run, holdings, sector overview, construction context and the per-security snapshot, and `monitoring_cockpit.cockpit()` wraps all five blocks in exactly one run. Measured against a copy of the production database (7 theses): 51.0 s -> 30.8 s per cockpit run, `build_analysis_snapshot` calls 6678 -> 1234. No cache service, no background job, no new index, no new table.

### Dependencies
- No change. Updates outside security fixes stay out of this release.

### Upgrade
- No database migration and no scheduler change. Restart the local web process and any running MCP process after updating; the MCP `read` profile now has 22 tools.

## [1.6.0] - 2026-12-22

### Investment Monitoring
- Five new read-only modules answer "what changed since my last investment decision?": `tools/trading/thesis_monitor.py` (IM01, reuses `viper_reasoning.fingerprint()` and `staleness()`), `fundamental_monitor.py` (IM02), `portfolio_monitor.py` (IM03, reuses the portfolio-construction functions and the configured limits), `event_monitor.py` (IM04, attributes the existing news/events to positions, watchlist candidates and theses, no second news pipeline) and `revaluation_trigger.py` (IM05, marks materially relevant changes as the reason for a revaluation). Scoping for a single depot and the consolidated portfolio uses the existing `portfolio_scope`.
- New read-only tool `get_monitoring_cockpit` (`tools/trading/monitoring_cockpit.py`) composes the seven monitoring blocks — theses, changes, fundamentals, exposure, events, revaluations, links into the existing Intelligence analysis — in one call. No new analysis, no new table, no composite score.
- Web page Monitoring (`web/static/js/monitoring.js`, endpoint `/api/views/monitoring`) in the existing warm-paper design; the findings are also reachable through the local chat and MCP.
- The orchestrator report (`viper-ai-orchestrator`) lists the open revaluation triggers of the run; no background loop and no scheduler task.

### Operational fixes (IM07)
- `Backfill-TradingFundamentalsIR.py`: a company parser that raises is now reported (`FAILED: n of N company parsers failed`) and the process ends with exit code 1 instead of 0. The TSM parser itself is unchanged and delivers correct quarterly series.
- `Backfill-TradingFXRatesECB.py`: SEK is in `DEFAULT_QUOTE_CURRENCIES`, so candidate discovery can price SAAB-B.ST.
- `Discover-TradingCandidates.py`: the failure message names the observed reason codes with their counts instead of the generic "no symbol delivered market data"; exit code 2 is unchanged.
- `installer/viper-ai.iss`: the process lookup additionally requires a VIPER reference in the command line, so an unrelated process that only shows the `.venv` path is not terminated.
- The `NOT_THE_FUND` finding of the ETF refresh and the Yahoo source finding for `ROG.SW` were checked: the first is an intentional validation guard, the second an external source finding. No code change.

### Dependencies
- No change. Updates outside security fixes stay out of this release.

### Upgrade
- No database migration and no scheduler change. Restart the local web process and any running MCP process after updating; the MCP `read` profile now has 20 tools.

## [1.5.1] - 2026-12-19

### Candidate Discovery Fix
- The candidate-discovery history fetcher asked `tools/trading/Backfill-TradingMarketData.py` for the constant `HISTORY_RANGE`, which that module no longer exports (it defines `WATCHLIST_HISTORY_RANGE`). Every symbol therefore raised `AttributeError`, no symbol delivered market data and the run ended failed, leaving the previous report untouched. The fetcher now uses the exported constant; the requested history window is unchanged (2y), so the selection strategy is not affected.
- Regression test in `tests/`: the fetcher requests the history with a constant that the market-data module actually exports, and every `market_data` constant the fetcher uses exists.

### Upgrade
- Regular package update from v1.5.0. No database migration and no scheduler change. Restart the local web process and running MCP processes after updating.

## [1.5.0] - 2026-12-19

### Portfolio Construction
- New read-only module `portfolio_construction.py`: the composition of a depot or the total (cash, strategy allocation against the target bands, share of the largest positions and companies including ETF shares, sectors with look-through, correlation clusters of the holdings, pairwise overlap of held ETFs, company quality and valuation per holding) and the rules it breaks, as findings with limit and value. It composes the existing engine modules; no score, no ranking, no new table.
- What-if scenarios: purchases (amount or quantity, whole shares), sales (with the planner's tax estimate) and cash changes are applied to the portfolio context in memory; each purchase is checked with the planner's sector and correlation guards and its capital rules (same reason codes). Up to three variants are compared with the current state. Nothing is written, no order.
- `build_sector_overview` accepts an existing portfolio context.
- READ tool `get_portfolio_construction` (composition and up to three variants; `detail` adds positions and per-variant compositions). The profile `read` now has 19 tools, `gui` 29, `admin` 31.
- Web page Portfolio construction: composition panels, variant editor and the comparison without ranking; links from decision support ("Check purchase as scenario") and the planner.
- Intelligence: the risk context of an analysis has a `construction` section (company share including ETFs against the single-name limit, correlation cluster against the cluster limit, findings naming the security), shown on the analysis page; the model is told to name it as a separate perspective.
- The tool reference tables also list `get_investment_decision_support`, which was missing.

### Portfolio Scoping
- `evaluate_watchlist_candidates`, `suggest_strategy_assignments` and `evaluate_swing_candidates` accept `portfolio_id` like the other portfolio tools; the web passes the depot chosen in the header. Before, they always evaluated all active depots.

### Windows Installer
- `VIPER-AI-Setup-v1.5.0.exe` (Inno Setup, per user, no administrator rights): private CPython 3.12 runtime and a relocatable virtual environment with VIPER-AI and the extra `web`; installation folder freely chosen, default `C:\tools\Viper-AI`. Start menu entries for start and stop, optional desktop shortcut and start at logon.
- The installation folder is the runtime root: the installer writes `viper-ai-install.json`, and `runtime_paths` uses that folder when `VIPER_TRADING_ROOT` is not set (order: variable, installation folder, default). The installer reports when the user variable points elsewhere.
- Update and takeover of an existing pip installation in the same folder: stops the web front end of that installation, refuses while a scheduled task of it runs, saves `data\trading.db` and `scheduler\tasks.json` to `backup\update-<version>-<time>`, replaces only `.venv` and `runtime` and runs `viper-ai tasks deploy` when task definitions exist. Data, private files, logs, backups and settings stay; uninstall removes the program files only.
- `viper-ai stop` and `POST /api/shutdown` (local only) stop the running web front end; the web header has a Stop button next to the gear that uses the same request and then shows "VIPER-AI wurde beendet". Scheduled tasks and running data jobs are not affected.
- `installer/build-installer.ps1` builds the installer and `SHA256SUMS.txt`; the manually started workflow `release-installer.yml` (actions pinned to commit SHAs) attaches both to a draft release `v<version>-rc`.

### Dependencies
- No change: the installed dependency set was checked against the OSV database without open findings. Updates outside security fixes stay out of this release.

### Upgrade
- No database migration. With the installer: run the setup and keep the proposed folder. With pip: upgrade the package, run `viper-ai stop`, start VIPER again, restart running MCP processes and run `viper-ai tasks deploy`.

## [1.4.3] - 2026-12-17

### Historical Portfolio Data Completion
- The market data backfill requests the history of a holding from five calendar days before its first transaction. Before, a first transaction on a weekend or market holiday had no earlier close, so that day had no portfolio value and every period containing it was not calculable.
- Regression tests in `tests/`: the backfill range for a first transaction on a non-trading day, and the rules of the portfolio performance (cash flows are not return, a gap makes a period unknown). The performance calculation itself is unchanged.
- `ROADMAP.md`: milestone M3b is complete; its section is reduced to the verified findings, including the source of the `LYP6` closes before 2024-02-19. Prices are data of the installation and not part of this release.

### Upgrade
- Regular package update from v1.4.2. No database migration and no scheduler change. Restart the local web process and running MCP processes after updating.

## [1.4.2] - 2026-12-17

### Deployment & Portfolio Scoping Fix
- The deployment manifest lists the modules a production installation was missing: `portfolio_scope.py`, `investment_decision_support.py` and the `Migrate-TradingPortfolios`, `Migrate-TradingPortfolioCash`, `Migrate-TradingPortfolioStrategies` and `Migrate-TradingFundamentalsResearch` migrations. A deployed installation now provides the same portfolio scoping as the repository.
- Documentation states the current release as v1.4.2. No engine, database or scheduler change: this release only makes the packaged and deployed code match v1.4.1.

### Upgrade
- Regular package update from v1.4.1. No database migration and no scheduler change. Restart the local web process and running MCP processes after updating.

## [1.4.1] - 2026-12-17

### Portfolio Capital Allocation Fix
- The Portfolio Action Planner sizes the ADD/BUY signals of the engine one after the other (ADD, then BUY by `entry_score`) against the remaining capital state. Before, every signal kept the size it had as the only purchase, so a plan could exceed the available capital and the Swing maximum. A purchase that does not fit has quantity 0 and a `plan_block_reason`.
- `run_trading_orchestrator` (MCP, chat) plans with the available cash only; external funding needs the standing switch and `include_external_funding=true`. The web pages still follow the switch.
- The compact answer gives ADD/BUY with the planned quantity instead of the isolated signal size; `engine_buy_count` counts BUY signals instead of all entry candidates. The chat is told to recommend funded purchases only.

### Upgrade
- Regular package update from v1.4.0. No database migration and no scheduler change. Restart the local web process and running MCP processes after updating.

## [1.4.0] - 2026-12-16

### Investment Decision Support
- A read-only comparison now presents company quality, valuation, portfolio fit and the existing decision-engine action as separate perspectives for up to five user-selected securities. It adds no composite score, automatic ranking, new sizing, order, database table or migration.
- The Warm-Paper web application adds the **Entscheidungsunterstützung** page. It preserves the user's selection order and identifies unavailable data rather than deriving a substitute conclusion.
- Intelligence cases carry the same three deterministic perspectives beside their existing technical engine context; the local model is explicitly instructed to keep them separate.

## [1.3.1] - 2026-12-16

### Warm Paper GUI Modernization
- The local web front end now uses the Warm Paper visual language accepted for REAPER-AI v1.6.1: semantic colors, typography, spacing, controls, visible keyboard focus and reduced-motion handling are applied directly in the existing HTML, CSS and vanilla JavaScript.
- Navigation, panels, forms, tables, status indicators, financial KPI cards, research evidence and the existing chart libraries were restyled for readable, dense financial information. Positive, negative, neutral, warning and factual states remain visually distinct.
- The VIPER-AI header now uses a new transparent Warm-Paper-compatible logo lockup. No shared UI library, runtime dependency or frontend framework was added.

### Upgrade
- Regular package update from v1.3.0. This is a visual-only release: it has no database migration, scheduler change, engine/API change or runtime-data change. Restart the local web process after updating.

## [1.3.0] - 2026-12-16

### Investment Research
- Analysis snapshots now expose reported annual history, selected factual margins and balance-sheet/cash metrics, conservative share-count change, and deterministic three-year revenue/net-income trends. They are diagnostics, not a score or trading signal.
- SEC annual filings with a publication date can expose point-in-time historical multiples by reusing `valuation_metrics.calculate`; no second valuation engine or persisted duplicate series was added.
- New imports can retain an optional direct source reference. `Migrate-TradingFundamentalsResearch.py` adds the nullable column without touching historical rows; SEC imports fill filing references when available.
- Reasoning cases become stale when fundamentals or stored valuation data changes.

### Scheduler robustness
- When the Windows Task Scheduler cannot be queried because the current user lacks access, `viper-ai tasks status` now reports `Zugriff nicht möglich` instead of falsely reporting the task as not deployed.

### Upgrade
- Upgrade the package to the release tag, then run `viper-ai run Migrate-TradingFundamentalsResearch.py` as a dry run and repeat with `--write`. The migration only adds nullable `fundamentals.source_reference` and metadata marker `fundamentals_research_schema_version=1`; it does not modify historical fundamental values or register/change a scheduler task. No production rollout is part of this release.

## [1.2.2] - 2026-12-11

Security release: error answers of the web no longer pass on internal details, and the package definition carries security floors for three transitive dependencies. No functional change, no database migration.

### Security
- Web, Tasks page: when "Jetzt ausführen" fails with an unexpected error (for example a timeout of the scheduler call or a missing PowerShell), the page no longer shows the exception text, which can contain the full command line and paths; it shows "Start fehlgeschlagen (Details in web.log)" and the details go to the console or `web.log` (found by CodeQL `py/stack-trace-exposure` #9, #10).
- Scheduled tasks (Tasks page and `viper-ai tasks`): when the Windows Task Scheduler or systemd rejects a command, the answer no longer quotes the raw PowerShell / `systemctl` error output (which can quote the script, the task XML or paths); it says which scheduler refused and with which code, and the raw output goes to the log (stderr: console or `web.log`). The checked messages of VIPER itself stay: invalid time or day, deleted task, missing script, environment of the runtime root (CodeQL #5–#8).
- Depot management (settings page): a write the database rejects for a reason other than a duplicate name no longer answers the raw SQLite message (table and column names); the page gets a fixed message and the details go to the log. All validation messages stay as they were (CodeQL #11).
- Web, missing files: an error of the operating system (file not found, with its internal path) answers "Eine benötigte Datei fehlt (Details in web.log)"; VIPER's own message for a missing trading database stays as it is.
- Dependencies: security floors of transitive packages, so that a fresh installation and `pip install --upgrade` of an existing one get the fixed versions:
  - `opentelemetry-api>=1.45.2,<1.46` (comes with `mcp` and `fastapi`): CVE-2026-126360 / GHSA-mf5v-w3w3-f6cg, ReDoS when the `traceparent` of an MCP request's `_meta` is parsed; fixed in 1.45.2. Below 1.46 because `fastapi` 0.162 does not recognize the logs module of OpenTelemetry 1.46 (its native telemetry then switches itself on); the cap goes with the FastAPI update of the next functional version. Also in `requirements.txt`.
  - `langsmith>=0.16.11` and `langgraph-sdk>=0.4.16` (extra `web`, come with `langgraph`): from these versions they use `meteorjson` instead of `orjson`. `orjson` 3.13.0 has four advisories without a fixed release (CVE-2026-111182, CVE-2026-111186, CVE-2026-111189, CVE-2026-120506); VIPER never called it, but it was installed. `meteorjson` is a drop-in fork by Trail of Bits with security fixes announced until 2027-05-31, a transitional solution, not a choice of VIPER (see ROADMAP).
- Remaining technical messages by design: the tools of the MCP facade answer `{"ok": false, "error": ...}` with the text of the exception (the contract of the MCP and web clients, no stack trace); the global `ValueError` handler answers the validation message (it carries checked messages such as an unknown or deactivated depot).

### Upgrade
Regular package update from v1.2.1 or v1.2.0, no migration: the release diff changes no schema, no migration script and no runtime file. Stop VIPER and the MCP clients, make sure no VIPER task is running, then `C:\tools\Viper-AI\.venv\Scripts\python.exe -m pip install --upgrade "VIPER-AI[web] @ git+https://github.com/robertbackhaus-a11y/VIPER-AI.git@v1.2.2"`, check `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe --version` (1.2.2) and start VIPER again. Database, configuration and private files stay as they are. `pip install --upgrade` brings the transitive packages to the new floors, but it does not remove a package that is no longer needed: on an installation that has `orjson`, remove it afterwards with `<venv>\Scripts\python.exe -m pip uninstall orjson` (nothing in the VIPER environment requires it any more; `pip check` stays clean). pip itself is a tool of the environment, not a dependency of VIPER: update it separately (`<venv>\Scripts\python.exe -m pip install --upgrade "pip>=26.2"`, six advisories up to 26.2). The production environment got these package updates on 2026-12-11 with VIPER-AI 1.2.1 already (pip 26.3.1, opentelemetry-api 1.45.3, langsmith 0.16.12, langgraph-sdk 0.4.16, meteorjson 3.13.0, `orjson` removed).

## [1.2.1] - 2026-12-11

Security release: pypdf 6.19.0 -> 6.21.4. No functional change, no database migration.

### Security
- pypdf 6.21.4 (pinned in `pyproject.toml` and `requirements.txt`) fixes the 18 published advisories that affect 6.19.0. pypdf reads the IR report PDFs of `Backfill-TradingFundamentalsIR.py` (HENSOLDT, TSMC), so a crafted PDF could make the import run very long, loop endlessly or use a lot of memory (denial of service):
  - infinite loops: EOF in the standard xref table (CVE-2026-113794, follow-up CVE-2026-119203 in the trailer search), removing tree items (CVE-2026-113793), `PdfWriter.find_outline_item` (CVE-2026-113792), cloning dictionaries (CVE-2026-119205);
  - long runtimes: repeated references to the same missing object (CVE-2026-115572), repeated malformed cross-reference entries (CVE-2026-115585), large xref table header limits (CVE-2026-115580), page labels (CVE-2026-119206), form fields (CVE-2026-113789);
  - large memory usage: streams with several filters (CVE-2026-113795), content streams (CVE-2026-113791), arrays and dictionaries (CVE-2026-113790), encrypted PDF files (CVE-2026-119208), cross-reference streams (CVE-2026-119209), exceptions in strict mode (CVE-2026-119207), the page tree (CVE-2026-119204);
  - unvalidated JPEG image data (CVE-2026-113786, low).

  Sources: the GitHub advisories of pypdf (`py-pdf/pypdf`) and OSV; at release time no advisory names 6.21.4. This does not mean the version has no unknown vulnerabilities.

### Changed
- CI: `github/codeql-action` init/analyze 4.38.3 -> 4.39.5 and `actions/dependency-review-action` 5.0.0 -> 5.0.1, pinned to the commit SHAs of the release tags.

### Upgrade
Regular package update from v1.2.0, no migration: the release diff changes no schema, no migration script and no runtime file. Database, configuration and the private files under the runtime root stay as they are. Stop VIPER and the MCP clients, make sure no VIPER task is running, then `C:\tools\Viper-AI\.venv\Scripts\python.exe -m pip install --upgrade "VIPER-AI[web] @ git+https://github.com/robertbackhaus-a11y/VIPER-AI.git@v1.2.1"`, check `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe --version` (1.2.1) and start VIPER again. From v1.1.0 the migration of 1.2.0 is still needed.

## [1.2.0] - 2026-12-11

Master-data management: page Stammdaten with checked suggestions, a controlled Yahoo symbol change, split reload, SEC CIK check and a change log; price series are no longer mixed. Also the iShares holdings download fix and strategy changes of held positions.

### Upgrade
Upgrading an installation from v1.1.0 needs one additive migration: table `security_master_change` (marker `security_master_audit_schema_version`). Without it the page Stammdaten checks but saves nothing (`MIGRATION_REQUIRED`, shown at the top of the page) and the market-data backfill neither completes empty master data nor reloads a history after a split. An existing `<root>\logs\security-master-changes.jsonl` from an earlier test build is neither read nor changed. Windows, production paths (PowerShell):

1. Stop VIPER (close the browser tab and end the `viper-ai-start` / `viper-ai-web` process), end the MCP clients, and make sure no VIPER task is running: `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe tasks status`
2. Back up the database and the private files:
   ```powershell
   $B = "C:\tools\Viper-AI\backup\update-v1.2.0-$(Get-Date -Format yyyyMMdd-HHmmss)"
   New-Item -ItemType Directory -Path $B | Out-Null
   C:\tools\Viper-AI\.venv\Scripts\python.exe -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d); d.close(); s.close()" C:\tools\Viper-AI\data\trading.db "$B\trading.db"
   Copy-Item -Recurse C:\tools\Viper-AI\app\universe "$B\universe"
   C:\tools\Viper-AI\.venv\Scripts\python.exe -m pip freeze > "$B\pip-freeze.txt"
   ```
3. Update the package: `C:\tools\Viper-AI\.venv\Scripts\python.exe -m pip install --upgrade "VIPER-AI[web] @ git+https://github.com/robertbackhaus-a11y/VIPER-AI.git@v1.2.0"`, then `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe --version` (1.2.0)
4. Dry run: `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe run Migrate-TradingSecurityMasterAudit.py` (expects `table_exists: False`, `schema_ok: True`)
5. Migration: `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe run Migrate-TradingSecurityMasterAudit.py --write` (expects `after`: `table_exists: True`, `schema_ok: True`, `feature_version: '1'`; a second run changes nothing). "database is locked" means VIPER or a task is still writing: nothing was changed, stop it and run again.
6. Integrity: `C:\tools\Viper-AI\.venv\Scripts\python.exe -c "import sqlite3; print(sqlite3.connect(r'C:\tools\Viper-AI\data\trading.db').execute('PRAGMA integrity_check').fetchone()[0])"` (expects `ok`)
7. Tasks and start: `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe tasks deploy`, then `C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe start`
8. Check: the header shows v1.2.0, the page Stammdaten lists the gaps without the notice "Upgrade-Schritt fehlt", "Prüfen" on one security answers without saving.
9. If a step fails: stop VIPER, copy `$B\trading.db` back to `C:\tools\Viper-AI\data\trading.db` (delete `trading.db-wal` / `trading.db-shm` next to it first) and install v1.1.0 again with the command of step 3 and `@v1.1.0`. The migration only adds a table; v1.1.0 runs unchanged with it.

### Added
- Page Stammdaten (web, MCP tools 27 -> 29): list of master-data gaps of the held and watched securities and an editor per security (also from the position and the Watchlist) for symbol, name, WKN, exchange, trading currency, country, industry, the provider symbols Yahoo, FMP and SEC CIK and the sector group. "Vorschläge holen" (new ACTION `lookup_security_master`: Yahoo listing, ISIN country, SEC ticker index) only fills the form and shows each source; nothing is saved without "Prüfen" and "Speichern". The new ACTION `update_security_master` (profiles `gui` and `admin`, never the chat) is the one write path for the web page and MCP: dry run by default, then a save that needs the checked `expected` values.
- Controlled Yahoo symbol change: a new Yahoo symbol is fetched and classified before anything is written (correction, same series, symbol change of the same security, other listing, other security) using the ISIN search, exchange, currency, instrument type and the stored price series. Unclear identity (`IDENTITY_UNCLEAR`) and another security (`IDENTITY_MISMATCH`) are blocked with a reason. A different series replaces the stored history only after it was fetched separately, validated and found complete (`HISTORY_INCOMPLETE` otherwise), in the same transaction as the symbol and the change log; on any failure the old symbol and history stay. "Kurshistorie neu abrufen (prüfen)" reloads the history of the stored symbol under the same checks.
- Change log `security_master_change`: every master-data change (web, MCP, backfill) with security, field, old and new value, source, caller, `manual`/`automatic` and time, written in the same transaction as the change.
- Backfill completes master data: after resolving a Yahoo listing it fills only EMPTY symbol, exchange and currency from that confirmed listing (conditional update, never overwrites, skips symbol conflicts), logged as `automatic`.
- Stock splits: Yahoo prices are split-adjusted, so after a split the stored history no longer matches. When exactly one split reported by Yahoo (also a reverse split) explains the difference in the recent and in the completely reloaded series, and symbol, exchange and currency are unchanged, the backfill replaces the whole history in one transaction (audited as `automatic`). Any other difference keeps the history, is reported with its reason, and the page Stammdaten marks a series without a price for more than 5 days as "Kurshistorie nicht aktuell" (the analysis already treats such prices as `STALE`).
- SEC CIK check: a CIK is saved only when the SEC ticker index names it for an issuer whose name matches the security (the rule of `Discover-TradingSECIdentifiers.py`); another issuer gives `CIK_MISMATCH`, an unknown CIK or an unreachable SEC `CIK_UNCONFIRMED`, nothing is written.

### Changed
- Concurrent changes: a save compares the values the user checked with the database again inside the write transaction (`BEGIN IMMEDIATE`); values changed in the meantime (web, MCP, import, backfill) give `CONCURRENT_CHANGE` with the current values and nothing is written.
- Sector group on the page Stammdaten: validated completely before the first write; the database is saved first, the local sector map afterwards. If the file fails, the answer is `PARTIAL` with a separate state per step and a `retry` for the sector alone, which is refused if the sector was changed meanwhile; nothing is rolled back automatically. Without the audit table nothing is written, the sector included.
- Transaction import: a newly created security no longer takes the booking currency of the file as its trading currency; it stays empty until the confirmed Yahoo listing or the page Stammdaten sets it. Existing master data is not changed.
- ETF data refresh: the SPXS sector allocation is refreshed automatically from Invesco's structured sector breakdown of the swap's benchmark (`weightedHoldings/index?breakdown=sector&productCode=ETF&replicationMethod=Synthetic&assetType=Equity`, never `weightedHoldings/fund`, the collateral basket) instead of being kept by hand from the factsheet PDF; Invesco's `other` is stored as `Others` (unmapped, as before). Its stand is the same as `holdings/index` (Invesco publishes the index side several weeks late; on 2026-12-09: 2026-10-23 instead of the factsheet's 2026-07-31). The Tasks page no longer shows it as manual.
- ETF data refresh: the SPXS holdings come from the full holdings CSV of the iShares Core S&P 500 UCITS ETF (CSPX, published daily, same endpoint and parser as XUSE / IS3N) as a proxy for the swap's S&P 500 benchmark, because Invesco publishes its index list (`holdings/index`) about seven weeks late (2026-10-23 on 2026-12-09). The entry keeps kind `synthetic_index`, provider Invesco and the Invesco share-class check; `source` and `note` name the proxy; weights are stored as published (about 100 % instead of Invesco's 102-103 %), CSPX's cash and derivative lines count as other. The first run after the switch skips the overlap check against the stored Invesco list (other identifiers: ISIN vs. ticker + exchange) and says so (`SOURCE_CHANGED`).

### Fixed
- Market-data backfill: a stored Yahoo symbol is never replaced by the backfill, and a fetched series that does not match the stored history (other listing, currency, split) is no longer mixed into it (before, a split produced a jump inside the stored series). The check runs under the write lock together with the check of the stored symbol, so a run that fetched with a symbol changed meanwhile writes nothing (`SKIP`).
- ETF data refresh: the XUSE and IS3N holdings download failed with HTTP 400 since 2026-11-15 (every weekly run ended PARTIAL, exit code 3, the stored holdings stayed at 2026-11-05). iShares rebuilt its product pages; the `<product page>/latest-holdings.csv` they still name in their metadata answers `400 Unknown site: uk`, whatever the headers. The holdings now come from the endpoint the page's "Download Holdings" button calls (`varnish-api/uk-retail01-product-data/product-data/api/v1/get-fund-document?...&portfolioId=<product id>&asOfDate=&component=holdings`), which returns the same 12-column CSV; parser, validation and the sector allocation from the product page are unchanged.
- The strategy of a held position can be changed: the Portfolio page has an editable strategy column (Long-Term / Swing) for the depot chosen in the header; `Gesamt` only shows it (`Mixed` with the depots in the tooltip when they differ). `set_security_strategy` no longer refuses held positions (`BLOCKED_HELD_POSITION` came from the Watchlist-only edit); it changes the strategy together with the campaign the change needs, or not at all: Long-Term -> Swing of a held position starts the Swing campaign on the day of the change with the import's explicit-start rule (`start_campaign`, else `SWING_CAMPAIGN_REQUIRED`; must reconcile exactly, else `CAMPAIGN_INITIALIZATION_REQUIRED`), Swing -> Long-Term with an open campaign closes it on the last Swing day (`close_campaign`, else `BLOCKED_ACTIVE_CAMPAIGN`), a held position keeps a strategy (`BLOCKED_HELD_REQUIRES_STRATEGY`). No new endpoint; the import (`--strategy SYMBOL=swing|long_term`) is unchanged.

## [1.1.0] - 2026-12-02

Several depots, valuation multiples from VIPER's own data and their automatic completion, EUR FX triangulation.

### Upgrade
- Update the installation (README, "Update"), then run the additive migrations against the database, each first as a dry run and then with `--write`: `Migrate-TradingAnalysisCases.py` (schema version 2), `Migrate-TradingPortfolios.py`, `Migrate-TradingPortfolioCash.py`, `Migrate-TradingPortfolioStrategies.py` (the three portfolio migrations make their own backup copy), `Migrate-TradingValuationMetrics.py` and `Migrate-TradingFundamentalsCompletion.py` (`viper-ai run <script> [--write]`).
- `viper-ai tasks deploy`: the FX task also loads CNY and NZD, the Fundamentals task runs `Refresh-TradingFundamentals.py --write` ("Fundamentals + Valuation").
- Optional, to fill the valuation at once instead of at the next Sunday run: `viper-ai run Refresh-TradingFundamentals.py --write`.

### Added
- FX: `fx_resolver.resolve_fx_rate` triangulates a pair of two non-EUR currencies through EUR (`SOURCE -> EUR -> TARGET`, e.g. USD->AUD, CNY->USD, NZD->AUD) when both stored ECB EUR rates exist on the same ECB day within the usual age limit; a direct EUR pair is resolved as before, there is no other intermediate currency and no longer chain, and the source reads `ECB via EUR`. A currency without ECB rates (TWD) stays a gap. The ECB backfill and its task also load CNY and NZD.
- Several portfolios (depots) in the one trading database, kept apart and evaluated together. New table `portfolio` (id, name, description, active, created_at), `transactions.portfolio_id`, positions per portfolio and security in `portfolio_position`; `positions` is now a view that adds up all portfolios per security, so every existing reader keeps working. Security master data, prices, FX, fundamentals, news and the watchlist stay global (strategies and Swing campaigns per depot: see below). One convention for every read (`portfolio_scope.scope`): a connection is given a portfolio context (an id = one depot, none = "Gesamt", all active depots consolidated); the same security in several depots is added up with its cost basis. Migration `Migrate-TradingPortfolios.py` (dry run by default, `--write` with a backup copy): the existing data become the default depot "Main" (id 1), the external id is unique per depot, `analysis_case.portfolio_id` records the context of an analysis; the migration verifies that the positions, the transactions and the totals are unchanged.
- Web: depot switcher in the header ("Gesamt" or one active depot, kept for the browser session, header `X-Viper-Portfolio`); dashboard, portfolio, transactions, position detail, history, planner, sectors, effective exposure and Intelligence read in that context. Depot management on the settings page (create, rename, (de)activate; delete only without transactions; the default depot cannot be deleted). The Import page has a target depot; duplicates, rows removed at the source and positions are judged within it, so the same purchase may exist in two depots.
- Cash per depot: `portfolio_capital_state.portfolio_id` (migration `Migrate-TradingPortfolioCash.py`, dry run by default, `--write` with a backup copy: the existing capital state becomes the cash of "Main", so Main and the total keep the former value; verified before committing). The capital state follows the same convention as positions: one depot = its latest state, none = the sum of the latest states of all active depots. Dashboard, planner, Intelligence context and the MCP orchestrator read the cash of the chosen depot; the provisional label "Cash (global)" is "Cash" again. A new depot starts with cash 0; `Manage-TradingCapitalState.py set|show --portfolio-id`.
- MCP: `run_trading_orchestrator`, `get_sector_overview`, `get_effective_exposure`, `check_transaction_import` and `import_transactions` take an optional `portfolio_id`; without it the answer is the consolidated total as before (imports: the default depot). `database_status` lists the depots. `Import-TradingTransactions.py --portfolio-id`.
- Strategies and Swing campaigns per depot: `strategy_assignment.portfolio_id` and `swing_campaign.portfolio_id` (migration `Migrate-TradingPortfolioStrategies.py`, dry run by default, `--write` with a backup copy: every existing assignment and campaign becomes Main's; the strategy assignment table is rebuilt under the same name with the same ids because its unique key becomes per depot; verified before committing). The same security can have different strategies in different depots (e.g. Main TSM Long-Term, Depot B TSM Swing); one open campaign per depot and security, a campaign needs a Swing assignment of its own depot, a linked transaction must belong to the campaign's depot. One depot reads only its strategies and campaigns; the total shows a security whose depots differ as `mixed` with `strategy_by_portfolio` (depot, strategy, shares, campaign) and never merges campaigns; the allocation of the total counts such a position for each strategy by the depot shares. Import, Watchlist strategy (`set_security_strategy`), promotion approval and `Manage-TradingStrategyAssignments.py` / `Manage-TradingSwingCampaigns.py` (`--portfolio-id`, default Main) write into one depot; campaign reconciliation runs per depot. `get_opportunity_view`, `get_market_intelligence` (portfolio symbols of the depot only; the report itself is unchanged), `get_watchlist` and `evaluate_swing_candidate` take an optional `portfolio_id`; the web planner, Intelligence and Watchlist follow the depot switch.

- Valuation multiples calculated from VIPER's own prices and fundamentals: market cap, enterprise value (cap + total debt - cash), P/E TTM, P/S TTM, P/B, EV/Revenue, EV/EBITDA, P/FCF and FCF yield, central formulas in `valuation_metrics.py`. New table `valuation_metrics` (one row per security, price date and source, data source `VIPER_CALCULATED`; migration `Migrate-TradingValuationMetrics.py`, dry run by default) filled by `Refresh-TradingValuationMetrics.py` (dry run by default, `--write` upserts, a second run writes the same values). TTM: a stored TTM row, else FY + YTD(current) - YTD(prior year) from rows of the same source and currency; point in time like the fundamentals module. A multiple whose input is missing, or whose denominator is not positive (no P/E from a loss, no EV multiple from a negative EV) stays empty with its reason; the others are kept. A share count far from the row's own net income / EPS (one share class of a multi-class filer) is rejected. No estimates, forward figures or external valuation data. The analysis snapshot reads the latest row: the valuation quality comes from the calculated multiples (PARTIAL with the reasons of the missing ones) instead of `no source rows`; without a row the analyst-table counts decide as before. Intelligence gets the multiples as figures and `valuation:*` evidence.
- Automatic completion of the valuation data (DB/schema change: tables `fundamentals_gap` and `fundamentals_research_job`, migration `Migrate-TradingFundamentalsCompletion.py`, dry run by default). One regular run, `Refresh-TradingFundamentals.py --write` (the Fundamentals task, now "Fundamentals + Valuation"; console script `viper-ai-refresh-fundamentals`): gap analysis per security and input (shares, revenue, net income, equity, cash, debt, EBITDA, OCF, capex/FCF, period, FX, ADR ratio, implausible data), SEC/XBRL, the IR parsers, a research job per security for what is left (prompt + request file; the answer is validated and taken over automatically: only empty fields and missing periods, with source and retrieval time; optional research command `VIPER_FUNDAMENTALS_RESEARCH_COMMAND`), valuation refresh and the gap status with the trail of every source, shown by Intelligence. SEC: discrete Q2/Q3 operating cash flow, capex and D&A from the year-to-date 10-Q values. Valuation: TTM from four consecutive quarters, balance sheet from the newest row that has one, the next share count when one fails its check. IR parsers: per-company error isolation, a run no longer deletes researched periods or fields. On a production copy: P/FCF 13 -> 35, FCF yield 16 -> 40, EV/EBITDA 14 -> 21, all seven multiples 7 -> 17 of 53 securities; market caps unchanged at 46 (the seven others wait for research jobs).

### Fixed
- Valuation inputs: fundamentals in another currency than the price are converted into the price currency with the stored ECB rate (`fx_resolver.resolve_fx_rate`, direct EUR pairs only) at their own date: balance sheet at the balance-sheet period end, TTM flows at the TTM period end. Market cap stays price x shares in the price currency. Without a usable rate on that date the affected multiples stay empty with an `fx:` reason (shown as a valuation gap); a conversion is noted as `fx_converted:` in `missing`, which is no gap. A `GBp` price is turned into GBP (x0.01) before the market cap. The share count may come from another source of the same company when the TTM source has none (e.g. an IR quarter after a SEC annual); the net income / EPS check still applies, and a depositary receipt (ADR/ADS, or a US ISIN of a foreign issuer) never takes a filed count because the filing counts underlying shares. SEC fundamentals: the cover-page count (`EntityCommonStockSharesOutstanding`) of a 10-Q/10-K fills the period of the same filing when it has no balance-sheet count (e.g. Eli Lilly, Coherent). Research prompt: `shares_outstanding` is the period-end count of ordinary shares the report states, never a weighted average or net income / EPS.
- Shares outstanding coverage (on a production copy: market caps 35 -> 44 of 53): SEC filers that report their share count per class only (Coupang, CoreWeave, VNET) get the sum of the classes from the XBRL instance of the period's own filing, only when every class shares the earnings and the sum agrees with net income / EPS (or the filing's weighted average shares); Galaxy Digital stays empty (EPS for Class A only). Depositary receipts are converted with the reviewed ratios of the new versioned `universe/adr_ratios_v1.json` (TSM 5, TCEHY 1, VNET 6 underlying shares per depositary share, each from an SEC filing, with `valid_from`); an ADR without a ratio keeps no count. `Research-TradingFundamentals.py` fills an empty field of a stored period (e.g. the share count) into that row and its source without `--force` and keeps its fetch time, and checks a share count against net income / EPS; `Backfill-TradingFundamentalsIR.py` keeps such a count when its parser has none. The valuation also rejects a share count that is not positive or jumps by more than x2 against the previous count.
- Valuation data gaps (on a production copy: market caps 44 -> 46 of 53): the share-count check against net income / EPS falls back to basic EPS when the diluted EPS implies no positive count (a diluted loss next to a basic profit, e.g. after adding back a convertible's fair-value gain), so such a count is checked instead of passing unchecked. `Research-TradingFundamentals.py`: a fill answer run again has nothing left to fill and is skipped instead of being reported as a conflict, an unchanged period keeps its fetch time, and the dry-run table tells apart a quarter and a half-year that end on the same day.
- SEC fundamentals: a value in another currency than the period's (a CNY debt next to the USD convenience figures of a 20-F) is no longer mixed into the period, and EPS prefers the same currency as the monetary figures (VNET).
- SEC fundamentals: `shares_outstanding` is taken from the balance sheet (`CommonStockSharesOutstanding` at the period end); the cover-page count is dated at the cover date and fills only a period without that count (see the valuation-inputs entry). A share count from a later filing's comparative does not move a row's filing date.
- Parqet import: a transaction Parqet deleted or replaced after it was imported (for example a placeholder transfer superseded by the real buys) stayed in the database and doubled the position; the campaign reconciliation then took the doubled quantity into campaign events. The check now lists such rows (`removed_in_source`, open item `SOURCE_TRANSACTION_REMOVED`), skips the campaign reconciliation of that security, and deletes a row only when it is chosen (`--remove-transaction`, MCP `remove_transactions`, "entfernen" on the Import page).

### Changed
- Intelligence analysis is faster (ASML with qwen3.8-q5 and thinking on: 357 s -> 201 s and 250 s in two runs; prompt tokens of the three model calls 6,039 -> about 3,500, output tokens 18,868 -> 11,130 and 13,580). The hypothesis no longer gets the evidence catalogue a second time next to the figures and the news reading, only the evidence ids (the news ids cited by the news reading); decide gets the evidence check without the list of cited ids; a repeated headline goes to the model once. The prompts no longer contradict each other (ids only in the evidence fields, the hypothesis does not choose the action) and ask for compact answers. Engine, rules, the evidence check against the whole catalogue, the review and the stored result are unchanged.
- Web header: Ollama status next to the database status (a real check through `/api/status` with a short timeout; a failure only affects chat and analyses; a running Ollama without the configured model shows a yellow "Modell fehlt") and a gear button that opens the settings.
- Web settings: the model is chosen from a list of every model the running Ollama offers; a configured model that is not installed is marked.
- Web navigation can be collapsed to icons with ☰; the state is kept per browser in localStorage.
- Web Intelligence analysis: a running analysis shows its active step at once ("läuft" / "Modell läuft") with start and running duration, and the total running time in the head; the times tick in the browser and polling updates the page in place, so opened step results, scroll position and the start form survive. A finished analysis starts with an executive summary (proposal, engine, confidence, data quality, validity, agreement with the engine) and a visible warning when the data quality is limited; thesis, counter-thesis and news are short with collapsible evidence, assumptions / uncertainty / data gaps are apart, metrics and evidence carry readable names (the technical ids, keys and the complete evidence catalogue stay available in the details), and the step protocol is the audit view at the bottom. A model step that times out shows "Ollama-Timeout nach 300 s"; "Analyse abbrechen" ends the model call in progress (the case can be continued). The decide prompt asks for a rationale of 2-4 sentences without repeating the evidence list; no reasoning, engine or investment rule changed.
- `analysis_step` rows are written when a step starts and completed when it ends (`Migrate-TradingAnalysisCases.py --write`, schema version 2: `finished_at` nullable; the table is rebuilt with all its rows; until then steps are written when they end, as before). New endpoint `POST /api/intelligence/cases/{id}/cancel`.
- Web layout uses the full window width; the sector treemap and the effective-exposure map span the content width and are much taller; charts resize with their box (window, navigation, tab switch).

## [1.0.0] - 2026-10-24

First stable release. Production has run this state since 24.10.2026.

### Added
- Web front end (FastAPI on 127.0.0.1, HTML/CSS/JavaScript without a build step): dashboard, portfolio, position detail with price chart, transactions, planner, watchlist with its actions, sectors and effective exposure, tasks, transaction import, chat with the local Ollama model, settings and diagnostics.
- Portfolio history with daily net flows and dividends; periods 1M, 3M, 6M, 1J, 3J, 5J and MAX with value change, flows, result and time-weighted return (`portfolio_history.py`).
- Intelligence page and reasoning workflow on LangGraph (`viper_reasoning.py`): observe, data check, quantitative and qualitative analysis, thesis and counter-thesis with cited evidence, risk context, reviewed proposal; results in the additive tables `analysis_case` / `analysis_step` (`Migrate-TradingAnalysisCases.py`), checkpoints in the trading database. A proposal is never an order.
- VIPER-owned task definitions (`viper_ai/tasks`): the seven data tasks are defined in VIPER (`definitions.py`, changes of an installation in `<root>/scheduler/tasks.json`) and managed with `viper-ai tasks list|status|deploy|edit|delete|restore|run` and the Tasks page.
- Windows Task Scheduler backend (task XML from the definition, local start times without a UTC offset, `StartWhenAvailable`, `IgnoreNew`, time limit).
- Linux systemd user-timer backend (`viper-<task>.service` + `.timer`, `OnCalendar` in the local time zone, `Persistent=true`).
- ETF, effective-exposure and sector functions: company-based sector assignment of ETF look-through by security, ISIN and exchange listing (`universe/etf_listing_symbols_v1.json`), with the MCP answers kept under the 40,000-character limit.

### Changed
- The web front end replaces the Qt desktop GUI completely: no PySide, no `gui/` package, no extra `gui`, no `viper-ai-gui`. Standard start `viper-ai-start` / `viper-ai start` (without a console), `viper-ai-web` with a console. View models and services of the web are in `viper_ai/shared`.
- Platform-neutral runtime paths from one place (`runtime_paths.py`): runtime root `C:\tools\Viper-AI` on Windows, `~/.local/share/viper-ai` on Linux (`VIPER_TRADING_ROOT` overrides); web, MCP server, tasks and scripts use the same root and database. Settings in `%LOCALAPPDATA%\VIPER-AI` or `~/.config/viper-ai`.
- MCP tool profiles: the server decides which tools a client process reaches; `read` offers the 17 read-only tools, without `sql_execute`.
- Parqet and canonical CSV transaction import, always as a dry run first, also on the web Import page.
- Packaging: pip installation with the extra `web`; every build starts from an empty `build/lib`, so no removed module is packaged again. The integrated APScheduler of an interim development state is removed; VIPER never starts a job on its own.
- Production cutover to the pip installation under `C:\tools\Viper-AI` and to the web version with the Windows tasks deployed by `viper-ai tasks deploy`.

### Security
- Web writes (anything but `GET` / `HEAD` / `OPTIONS`) are accepted only with the server's own `Host` and `Origin` (`127.0.0.1` / `localhost` and its port), otherwise 403 `FOREIGN_ORIGIN`; this also blocks DNS rebinding.

### Fixed
- Scheduled task start times no longer carry a fixed UTC offset, so tasks keep their wall-clock time across summer and winter time.
- A web server started from a repository checkout without the private `*_local.json` files shows a hint instead of silently different ETF and sector figures.

## [0.6.0] - 2026-10-17

### Highlights
- pip packaging next to the classic deploy: distribution `VIPER-AI`, import package `viper_ai`, console commands `viper-ai`, `viper-ai-mcp`, `viper-ai-gui` and the script commands; runtime data never part of the package.
- Four review findings fixed: (1) the import plan token now covers every database row an import depends on, so a changed existing transaction, master data, split, strategy or campaign makes an old check stale; (2) the MCP server enforces the tool policy itself (`TRADING_TOOL_PROFILE` = `read` by default, `gui`, `admin`), unclassified tools are never offered; (3) the GUI switch `allow_actions` is gone, `call` / `call_sync` accept READ tools only; (4) one rule for the runtime paths of both installations (`VIPER_TRADING_ROOT`, explicit paths win, the pip GUI uses its own MCP server).
- Transaction import in one flow (check, difference, import, reconciliation), ETF data refresh as a scheduled task, silent scheduled tasks, company-based ETF sector assignment, effective single-name guard.
- The trading engine (decisions, sizing, guards, planner) is unchanged; the same synthetic reference data give byte-identical orchestrator results before and after the fixes.

### Compatibility
- MCP clients other than the desktop GUI now see the 17 READ tools by default. A client that used `sql_execute` or `approve_swing_promotion` (the Jan front end saw 19 tools) needs `TRADING_TOOL_PROFILE=admin` in its MCP configuration; its `TRADING_EXCLUDE` keeps working. The desktop GUI sets `gui` itself (25 tools); a deployed GUI and server must be deployed together (the GUI loads `mcp\tool_policy.py`).
- `VIPER_TRADING_ROOT` must be an absolute path and now moves every default path (database, reports, logs), not only the private files. Without it nothing changes.
- An import check made with an older version, or without `include_historical`, cannot be imported with this version or with `include_historical`; check again.
- `McpService(allow_actions=...)` no longer exists (it was never set by the GUI).

### Known limitations
- The production cutover to the pip installation has not happened; the classic deploy stays the production path. The scheduled tasks still run the deployed scripts.

### Added
- pip packaging (`pyproject.toml`, package version `0.6.0`): `python -m pip install <repo-path>` installs the distribution `VIPER-AI` (import package `viper_ai`; `tools/trading` -> `viper_ai.app`, `mcp-tools` -> `viper_ai.mcp`, `gui` -> `viper_ai.gui`, nothing moved in the repository), `python -m pip install --upgrade <repo-path>` updates it, the extra `gui` adds `PySide6-Essentials` for the GUI environment (the two virtual environments stay separate). Console commands `viper-ai` (`--version`, `list`, `paths`, `run`), `viper-ai-mcp`, `viper-ai-orchestrator`, `viper-ai-import-parqet`, `viper-ai-import-transactions`, `viper-ai-refresh-etf`, the four `viper-ai-backfill-*`, `viper-ai-discover-candidates`, `viper-ai-market-intelligence`, and without a console window `viper-ai-task` and `viper-ai-gui`; each runs the existing script unchanged, `-h` / `--help` never starts a job. Runtime data is not part of the package: `runtime_paths.py` makes code running from the pip installation read and write the private files (`*_local.json`, `app\data`) under the trading root (`C:\tools\trading` or `VIPER_TRADING_ROOT`); the database paths are unchanged. The MCP server loads its helpers from the sibling folder `app` (deployed and installed alike). Runs in parallel to `Deploy-TradingAgent.ps1`, which stays the production path (no cutover yet).
- Copyright / SPDX header (`Apache-2.0`, unchanged license) in every versioned Python and PowerShell source file.
- Mandatory documentation rule in `CONTRIBUTING.md` (CLI, entry points, packaging, runtime paths, MCP contracts, codes, scheduler, GUI, data formats, migrations: documented in the same commit, README, both languages, changelog).
- Transaction import in one flow (MCP tools 25 -> 27, page "Import" of the desktop GUI): a Parqet export (or the canonical CSV) is analysed, compared with the database, the difference is shown, and after a check that would change something it is imported and reconciled. `import_workflow.py` adds the report on top of the existing importer: the difference (new securities, supplemented master data, master data conflicts, new and existing transactions, rows with a problem, expected position changes) and, after the import (in the check: for the simulated end state), the reconciliation of the file against the database (counts, portfolio value, net shares of the file against the positions, rows of the file not in the database, unresolved rows, every position against the rebuild of its transactions, `integrity_check`, `foreign_key_check`). The new ACTION tools `check_transaction_import` (reads a local CSV, writes nothing) and `import_transactions` (needs the `plan_token` of the check) are for the desktop GUI only; the Jan front end's `TRADING_EXCLUDE` has to list both. `Import-TradingTransactions.py` prints the same report. Master data: a new security is created through the central create path of `security_onboarding.py` (no ticker is invented; the type defaults to `stock` and the report says so), an empty ISIN / WKN of an existing security is supplemented when the file gives exactly one valid value, a differing database value is reported as `MASTERDATA_CONFLICT` and never overwritten, and a row found only by its name with another ISIN is a conflict. Positions are still rebuilt by the existing rebuild for the touched securities; watchlist, strategy assignments and campaigns are not changed because a position was imported. Prices and FX rates stay with their own tasks (`MARKET_DATA_MISSING`). An identifier of the source that differs from the master ISIN for the same instrument (same WKN; for example an ADR / GDR ISIN) is declared with `--accept-identifier-alias IDENTIFIER=SYMBOL` (`accept_aliases` in the tools): accepted only with evidence, stored as a source symbol of the source `Parqet`, resolved first by the existing resolver afterwards, so the export no longer reports a master data conflict; the master ISIN is never overwritten.
- Import page decisions: open points of the check are decided right there. An ISIN conflict shows the Parqet identifier, the security found, its WKN and name and the evidence, with the action "Alias uebernehmen"; a newly held position without a strategy offers Swing, Long-Term or Keine. The page sends the existing options (`accept_aliases`, `strategies`; the server runs the same checks as for `--accept-identifier-alias` and `--strategy`, a refused alias is shown and blocks the import) and always `start_campaigns=false` (new option, CLI `--no-campaign-start`): no campaign is started automatically. Every decision needs a new check and gives a new `plan_token`; the import is only possible for a valid check of the current form. The check reports `alias_candidates` and `strategy_needed` for this.
- ETF data refresh (`Refresh-TradingEtfData.py`, `etf_refresh.py`): `etf_holdings_local.json` and `etf_lookthrough_local.json` no longer have to be maintained by hand. XUSE and IS3N holdings come from the iShares `latest-holdings.csv`, their sector allocation from the sector block of the iShares product page, the SPXS holdings from the Invesco `holdings/index` list (never `holdings/fund`); the SPXS sector allocation exists only as a factsheet PDF and is reported as not automated. One strict parser per provider format; everything is validated before anything is written (fund recognised, not empty, date, not older than the stored one, the loaders' own checks, duplicates, identifiers kept, count and overlap); the SPXS weights stay as published and are never normalised; aliases and issuer groups are kept; each file is replaced atomically after a read-back through the real loaders with the previous file kept as `.bak-refresh-<time>`; a failing ETF keeps its stored entry, and holdings and look-through are independent. Non-equity rows with a published weight of exactly 0 (iShares sends hundreds of FX forward lines) are not stored - they carry no exposure and do not change the sum of the published weights; equity rows (also with a rounded 0.00 weight) and every row with another weight are kept, and the report and the entry (`provider_rows`, `omitted_zero_weight_rows`) say how many rows the provider sent and how many were left out. Dry run by default, `--write` replaces, the report lists ETF, source, data stand, number of holdings, sum of the published weights, changes to the stored file, warnings and whether it was written.

- ETF refresh as the seventh scheduled task (`Trading-ETF-Refresh`, `Manage-TradingTasks.ps1`): weekly on Sunday at 11:00, one hour after Fundamentals (10:00), `Refresh-TradingEtfData.py --write`, StartWhenAvailable, never parallel with itself, time limit 1 hour, log `etf-refresh.log`, no retry and no follow-up job; it touches no database, order or campaign. The exit code is 0 only if nothing failed (unchanged data and the manual SPXS sector allocation are no failure), 3 when some datasets could not be refreshed (provider, parser or validation problem; the stored valid entries stay, the others are refreshed), 2 when nothing could be refreshed or a write failed, so the scheduler shows the run as failed. `get_data_freshness` gets the source `etf_data` (stand, age and verdict per ETF and dataset, judged by the loaders' own 120-day limit, which is unchanged). The Tasks page shows the task as the seventh row and, below the table, the six datasets (holdings XUSE, IS3N, SPXS; sector allocations XUSE, IS3N; SPXS sectors explicitly "manuell" with date and age, informational only, never a failure); a dataset counts as current up to 10 days (iShares, weekly run) or 45 days (Invesco's monthly list).

- Silent scheduled tasks: all seven tasks (`Manage-TradingTasks.ps1`) start `pythonw.exe` with the new launcher `Run-TradingTask.py <log> <script> [args]` instead of `cmd.exe /c python ... >> log 2>&1`, so no cmd, PowerShell or Python window opens and no focus is taken from a game. The launcher appends stdout and stderr to the same log (byte for byte what the redirect wrote) and returns the script's exit code, so results and logs are unchanged; schedules, settings, scripts and arguments are unchanged. New `Manage-TradingTasks.ps1 -Action UpdateAction` replaces only the action of the already registered tasks (once after the deploy); `Register` uses the same builder; `Status` shows per task whether it is silent. The Tasks page shows the same (details line, warning for a task that still starts a console program).
- Tasks page: "Jetzt ausfuehren" per task follows the manual run: starting, running since, finished with the exit code (`Fehler (Exitcode 3)`), the last error line of the log, and the log view loads when the run ends; the manual run is the scheduled task itself (`Start-ScheduledTask`), a task that is running, disabled or being started is not started again. Exit codes below 256 are shown as `Exitcode N`.

- Company-based sector assignment of ETF look-through (`sector_overview.py`, `effective_exposure.py`): a company inside an ETF counts in the project sector its own security has in `sector_assignment` (same matching as the effective exposure: ISIN, reviewed alias, ticker + exchange, no fuzzy matching) and is taken out of its provider category (the holding's own sector; a provider without one: the category group that fits, else the unmapped categories, pro rata, reported as `estimated_value_eur`). A company without a sector stays in its provider category (mapped one-to-one or `NOT_ASSESSED`). The total is unchanged; new fields `etf_company_value_eur`, `not_assessed_value_eur`, per ETF `company_value_eur`, `company_count`, `estimated_value_eur`; origin `etf_company` on the Sektoren page. `contributors` of the effective exposure carry `gics_sector` and `location`. The risk guard is unchanged.

### Fixed
- Runtime paths of the two installations: `VIPER_TRADING_ROOT` moved only the private universe files of a pip installation, while every script kept its literal `C:\tools\trading\data\trading.db` (and the report, SEC-cache and audit folders), the desktop GUI defaulted to the deployed `C:\tools\trading\mcp\server.py` and `.venv` even when it ran from the pip installation, and the MCP server of a repository checkout loaded the helpers of the deployed copy. `runtime_paths.py` now derives every default from the root (`default_db_path()`, `data_dir()`, `logs_dir()`; unchanged without `VIPER_TRADING_ROOT`); an explicit `--db` / `--db-path`, `TRADING_DB_PATH` or a saved GUI setting always wins; a relative root is refused. The pip GUI starts its own `viper_ai\mcp\server.py` with its own Python and reports (never changes) a missing database or a saved server of another installation; it shows the package version instead of `dev`. `viper-ai-mcp` uses the root database without `TRADING_DB_PATH` and stops with exit code 2 if the database is missing; `viper-ai paths` also shows database (and whether it exists), data and logs. The MCP server finds its helpers in `app`, then `tools/trading` of a checkout, and only then `<root>\app`. `Discover-TradingSECIdentifiers.py` no longer creates an empty database when it is missing.
- MCP security, server-side tool policy: the server registered every public method of `Tools`, and only the desktop GUI filtered READ / ACTION on its own side, so any other MCP client (Jan, goose, a script) could call `sql_execute` and `approve_swing_promotion`, and a new public method was offered automatically. The classification moved to `mcp-tools/tool_policy.py` (the GUI loads the same file; its own table is gone) and the server registers only the tools of the profile `TRADING_TOOL_PROFILE`: `read` (default: the 17 READ tools), `gui` (plus the eight GUI actions; the GUI sets it for its server process, the environment cannot widen it) or `admin` (all 27). An unclassified tool is never registered, an unknown profile stops the server, `TRADING_EXCLUDE` still narrows. The four database READ tools (`database_status`, `database_tables`, `database_schema`, `table_info`) now open the database read-only. **Compatibility:** a client that relied on `sql_execute` or `approve_swing_promotion` (Jan saw 19 tools) now sees the 17 READ tools until `TRADING_TOOL_PROFILE=admin` is set in its MCP configuration.
- Desktop GUI: `McpService(allow_actions=True)` let `call` / `call_sync` send any tool, including `sql_execute`; the parameter is removed, `call` / `call_sync` accept READ tools only and writes go exclusively through `call_action` with the GUI actions.
- Transaction import, stale checks: the plan token covered only `COUNT(*)`, `MAX(id)` and `MAX(transaction_date)` of `transactions` besides the classified rows, so a changed quantity, price, amount, fee or tax of an existing transaction of a touched security that the file does not repeat (or its master data, a split, a strategy assignment, a campaign or a source symbol) left the token unchanged and an old check could be imported onto another state. The token now digests every row the import of the touched securities depends on (`security`, `transactions`, `positions`, `source_symbols`, `corporate_action`, `strategy_assignment`, `swing_campaign`, `swing_campaign_event` of those securities, `data_sources`, the schema versions in `metadata`); only row timestamps are left out, market data and FX rates never count. `include_historical` is part of the token (a check without historical rows can no longer be imported with them). A database change while the check runs is reported (`the database changed during the check; check again`) instead of a report that mixes two states. Write transaction and rollback are unchanged.
- Planner entries in one view (`portfolio_action_plan.entries_overview`, MCP `entry_plan.overview`, Planner page and dashboard): `planned_entries` / `deferred_entries` stay the ranked PROMOTE entries (unchanged), but the BUY / ADD purchases of the engine are `existing_position_actions` (folded into the capital state before the ranked entries), so the lists were empty while six purchases were planned and the MCP reported 0 / 0. The new `entries_overview` lists everything the plan buys (`planned`: kind `PROMOTE` / `BUY` / `ADD`, symbol, quantity, price, capital) and holds back (`deferred`: kind, symbol, `reason`, e.g. `BLOCKED_BY_CORRELATION` or `PURCHASE_VALUE_UNAVAILABLE`) and `counts` (`planned_total`, `deferred_total`, `planned_` / `deferred_` + `promote` / `buy` / `add`). The pages show it (`SYMBOL (BUY)`, counters = rows), `planned_count` / `deferred_count` of the MCP stay the PROMOTE counters. `capital.limiting_guard` says `NO_RANKED_ENTRY_PLANNED` (new) when only purchases were planned instead of `ALL_READY_CANDIDATES_PLANNED`; the rendered plan text names the missing ranked (PROMOTE) entries and points to the planned purchases instead of a bare none. Pure re-sorting: no sizing, guard or funding logic changed.
- `get_sector_overview` was above the 40,000-character limit of the MCP server after the company-based ETF assignment (43,338 characters): ETF-derived contributions no longer repeat `isin`, `quantity`, `asset_type`, `sector_source`, `day_change_date` and `sector` (the ETF row and the group say it), `category_reason` is only given for unmapped categories, an `etf_company` entry names at most 3 companies; now about 35,000. `get_effective_exposure` leaves the internal `contributors.gics_sector` / `location` out of its answer. No figure changes.
- Two import backups made within the same second no longer collide (the second one gets a counter suffix; an existing backup is still never overwritten).

### Changed
- Product name VIPER-AI (formerly "Trading Agent"): README, documentation, GUI window title, chat system prompt, planner note and CLI help. The MCP server name, the engine's result texts, the repository and folder names are unchanged.
- `Backfill-TradingMarketData.py` has a command line: `-h` / `--help` prints the help and exits with 0 before the database is opened (it used to start the backfill). A call without arguments and the scheduled `--write` behave exactly as before; other arguments are still ignored.
- Single-name guard on the effective exposure: the 20 % limit of the ADD and the initial BUY (`ADD_SECURITY_WEIGHT_LIMIT` / `ENTRY_SECURITY_WEIGHT_LIMIT`, limit and reason codes unchanged) now applies to the direct position plus the share of the same company in the held ETFs (TSMC ADR 6.2 % + 1.1 % through an ETF = 7.3 %), reusing `effective_exposure` (calculated once per run and handed to the sizing in the portfolio context; no second calculation). A company is counted once even through several ETFs or share classes; a company held only through ETFs is visible as a single-name risk. The sizing results, the decisions and the plan carry the direct weight (unchanged), the ETF share, the effective weight and the basis (`effective` / `direct` / `direct_only`); the plan has a new section `single_name_exposure` (largest companies, companies above the limit, status of the holdings). Data quality: the effective basis is used only if every held ETF has present holdings that are at most 120 days old; otherwise the direct limit still applies but the result, the plan (`SINGLE_NAME_EFFECTIVE_EXPOSURE_NOT_ASSESSED`) and the global issues (`EFFECTIVE_EXPOSURE_NOT_ASSESSED`) say that the effective exposure is not assessed - no silent fallback. The rounding drift never counts. The sector and correlation guards are unchanged; no orders, no new tool. The guard works on company level: several directly held share classes of one reviewed issuer group (Alphabet A/C, Fox A/B, News Corp A/B), ETF shares and any mix are one exposure; `get_effective_exposure` lists each company once with all its direct positions (`direct_positions`) and `security_ids`, and the sizing adds the direct value of the other classes (also when the ETF holdings are stale) to the limit base. Without an issuer group nothing changes; no new data structure in the private files.

## [0.5.0] - 2026-10-14

### Highlights
- Watchlist: strategy, priority and sector group are editable in the table (pending until one apply button saves them); the sector comes from the sector map only.
- New Sektoren page: sector overview with treemap, ETF sector look-through and the new tab "Einzelwertrisiko" (effective exposure per company from direct positions and ETF holdings, with treemap).
- Tasks page as an operations overview: rhythm, data freshness, technical dependencies and a warning before a manual start.
- MCP tools 20 -> 25 since v0.4.0 (`set_security_strategy`, `set_security_sector`, `get_sector_overview`, `get_data_freshness`, `get_effective_exposure`); the Qt chat is offered 17 read tools; the front end Jan sees 19 (its exclude list hides the six write actions).
- The risk guard, the planner logic and the database schema (apart from the removed column `security.sector`) are unchanged.

### Added
- Effective exposure treemap: the tab "Einzelwertrisiko" gets an own treemap with one tile per company (area = the effective value, direct and ETF merged; share classes of one issuer and a company in several ETFs are one tile), separate blocks for the remaining companies and cash, colour = the daily change of the company's own share (grey without one; an ETF's change is never used), tooltip with the effective, direct and ETF figures, the contributing ETFs, stand, source and matching hints. It is fed by `get_effective_exposure` (now requested with up to 40 companies); the sector treemap is unchanged. The rounding drift is never a tile.
- Effective exposure display: the "Einzelwertrisiko" tab now opens with the biggest effective single position and its direct / ETF split, the number of companies over 5 % and 10 % and the freshness of the holdings; the company table is sorted by effective weight (descending by default, sortable), highlights the effective columns, shows a dash instead of 0 where there is no direct position or ETF share, names the contributing ETFs and the holdings stand per company and lists the source in the tooltip. Display only: no new data logic, no limit, the risk guard is unchanged.
- Effective single-name exposure (MCP tools 24 -> 25, tab "Einzelwertrisiko" of the Sektoren page): the new READ tool `get_effective_exposure` adds the share of every company in the held ETFs (official provider holdings; a synthetic ETF by its index composition, not the collateral basket) to the direct position and reports the effective value and weight per company with the direct and ETF share separated, the contributing ETFs, the largest companies and the coverage and matching per ETF. A company is aggregated once; holdings are matched exactly (ISIN, a reviewed alias such as an ADR and its ordinary share, or the same ticker on the same exchange), never fuzzy, and unmatched or missing data stay visible. The holdings are a private file `etf_holdings_local.json` (git-ignored, protected from the deploy). No limit is applied and the risk guard is unchanged. Every euro of the invested value falls into one bucket: direct_matched, etf_only (clearly identified companies that are not held directly), ambiguous_unmatched, other (cash, derivatives) and rounding_drift. The published weights of a synthetic ETF's index list (Invesco S&P 500: 102.43 %, coarse rounding) are not scaled to 100 %, because that would push the error into the large names; the excess is a negative rounding_drift block.
- Tasks page as an operations overview (MCP tools 23 -> 24): the new READ tool `get_data_freshness` reports the stand of what the scheduled tasks produce (latest price per held position, FX date per currency, last news fetch, fundamentals, generated_at of the discovery and intelligence reports) together with the existing age rules. The page shows per task the rhythm (from the triggers), state with last run, data stand, last success (not the same as the last run), next run, duration (about, from the log), and in the tooltip the triggers, StartWhenAvailable, IgnoreNew, time limit, dependencies, last error and log path. Dependencies are technical, derived from what the scripts read, not a task chain: Candidate Discovery needs the FX rates, Market Intelligence needs news/events and optionally the discovery report; the other tasks stand alone. The weekly fundamentals task is judged by its last successful run and its rhythm, not by the age of the newest filing (it writes only new filings). A manual start warns when a necessary prerequisite is stale or failed and never starts another task. No scheduler definition is changed.
- ETF look-through in the sector overview (`get_sector_overview(lookthrough=true)`, no new tool): an ETF with an official provider sector allocation is split into its categories and added to the sector exposure next to the direct stocks (`origin` direct / etf_lookthrough, shares of direct and look-through per sector, coverage). Categories that map to exactly one sector group (`etf_sector_mapping_v1.json`) join that group; categories that fit no single group (for example GICS Information Technology) stay their own unmapped groups, ETFs without usable data stay one visible position. The allocations are a private file `etf_lookthrough_local.json` (provider, as-of date, source, weights; git-ignored, protected from the deploy). The risk guard is unchanged and still reads direct sectors only. The Sektoren page gets the new columns, an ETF table and an origin marker in treemap and tooltip.
- Sector overview (MCP tools 22 -> 23, desktop GUI page "Sektoren"): the new READ tool `get_sector_overview` groups the open positions by their effective sector (public map + local override, the same resolution as the risk guard and the news mapping) with EUR market value, share of the invested value, number of positions, value-weighted daily change and the sector-guard limit and status; positions without an entry form their own group "not assigned" and are never dropped. ETFs are one position each (no look-through). The page shows a treemap (area = market value, grouped by sector, colour = daily change, grey = no data) plus a sector table and a position table. Read-only: no write, no change to the risk guard.
- Editable sector group on the Watchlist page (MCP tools 21 -> 22): the new ACTION `set_security_sector` sets or removes the LOCAL sector entry of one security (only an existing group; `null`, or a sector equal to the public one, removes the local entry) and writes only `sector_map_local.json` (atomic, the previous file is kept as `.bak`); `sector_map_v1.json` and the database are never touched, and a held position or an open campaign does not block it. The table column "Sektor" shows the group and whether it comes from the public map, the local map or is not assigned (the replaced public value is in the tooltip); the same pending / apply mechanism as for strategy and priority applies. `get_watchlist` (table and detail shape) carries `sector`, `sector_source`, `sector_public` and `sector_groups`; the compact chat answer is unchanged.
- Inline editing of strategy and priority on the Watchlist page (MCP tools 20 → 21): the new ACTION `set_security_strategy` sets (`swing`, `long_term`) or removes the strategy of one security and writes only `strategy_assignment`; a held position (`BLOCKED_HELD_POSITION`) and a security with an open campaign (`BLOCKED_ACTIVE_CAMPAIGN`) are blocked without any write, and no campaign or order is created. The priority uses the existing `set_watchlist_priority`. A choice in the table is only a pending change until the apply button saves it, strategy first and the priority only if that succeeded; reloading with pending changes asks first. A not held security set to Swing is afterwards an entry candidate of the planner (simulation only). The chat and other MCP clients configured with `TRADING_EXCLUDE` do not see the action.

### Changed
- Sector map resolution: a local entry of a symbol now overrides the public one (before, a symbol in both files was an error that switched the guards off); two sectors for a symbol inside one file are still an error. The risk guards and the news mapping share the rule (`sector_assignment.py`).
- Desktop GUI: the separate "change priority" dialog and button were removed; the priority is edited inline in the table (pending until the apply button saves it), so there is a single path for it. The MCP action `set_watchlist_priority` is unchanged.

### Removed
- The unused column `security.sector` (free text of a former import; nothing read or wrote it, the sector of the risk guards and of the news mapping comes from the sector map). New and reset databases no longer have it, the view `v_watchlist` no longer selects it, `get_watchlist` detail rows and the research prompt no longer carry it, and the new migration `Migrate-TradingDropSecuritySector.py` removes it from an existing database (dry run by default, backup copy, ids and all other fields unchanged; the old values are not copied into any sector map). `security.industry` stays. Run the migration after deploying; the sector map files are not touched.

### Fixed
- SEC requests of the events/news and the SEC fundamentals collectors answered HTTP 403 (no SEC events were stored since 2026-10-09): the SEC rejects every User-Agent that carries a GitHub noreply contact ("...@users.noreply.github.com"), and that was the configured `SEC_USER_AGENT`. Both scripts now refuse such a value, use the placeholder instead and print a warning; the real fix is to set `SEC_USER_AGENT` to "<name> <real e-mail>". No retry, proxy or header architecture was added.
- Desktop GUI, Watchlist page: the ISIN column was pushed far out of the visible area by the wide columns to its left (it sat behind the name, entry status and news columns); it is now displayed right behind the name and no column is wider than 260 px (the full text stays in the tooltip). Column model, editors, sorting and filters are unchanged.
- Migration of the removed column `security.sector`: a relative `--db-path` no longer breaks the dry run (the path is resolved first).
- Master data (production data, not part of the repository): the 16 securities that had no ISIN were completed from public sources (ISIN, and WKN where a source gave one) and the quote currency of one listing was corrected; no security was created, no position, transaction or strategy changed.

## [0.4.0] - 2026-10-13

### Added
- Desktop GUI (`gui/`, PySide6, development status): cockpit with Dashboard, Planner / Actions, Watchlist, Tasks (Run now starts the existing scheduled task after a confirmation), Chat and Diagnostics / Settings; it talks to the Trading MCP server as a stdio child process through the official MCP SDK with a deny-by-default tool policy; own environment and `requirements-gui.txt`; deployed through the manifest groups `gui*` of `Deploy-TradingAgent.ps1`; started from the desktop shortcut "KI TA". The chat (streamed local Ollama model with an own tool loop) is offered the 14 READ tools only, at most 6 tool rounds, Stop, optional thinking, history in memory only.
- Readable reason-code presentation in the desktop GUI (`gui/viewmodels/reason_codes.py`): technical codes are shown as short German texts, the hover tooltip keeps the explanation and the original code, a status that equals its reason is shown once, and a position that is sold or reduced no longer reads "hold"; the backend codes are unchanged.
- Watchlist management (MCP tools 15 → 19): `get_watchlist` (read-only; compact answer with a `summary` by default for chat clients, `table=true` for the table shape of the desktop GUI, `detail=true` for diagnosis) and the narrow actions `add_watchlist_candidate`, `remove_watchlist_candidate` and `set_watchlist_priority`, which write only the `watchlist` table in one atomic transaction and are never offered to the chat. The Watchlist page shows the whole watchlist with filters and sorting and offers add (only securities that are already in the Security Master), remove (with a confirmation) and change priority.
- Security onboarding (`onboard_security`, MCP tools 19 → 20, an ACTION): a security that is not yet in the Security Master is created from explicitly supplied values only, after a dry run (`READY` or every conflict: `ALREADY_EXISTS`, `ISIN_CONFLICT`, `SYMBOL_CONFLICT`, `WKN_CONFLICT`, `ALIAS_CONFLICT`, `INVALID_INPUT`), in one transaction with optional provider symbols (Yahoo Finance, FMP) and an optional watchlist entry. Nothing is researched or guessed, and no sector, strategy, campaign, position, order or market data is created. The desktop GUI offers it as "Neues Wertpapier aufnehmen" from the unknown-security message of the Watchlist add dialog. The chat and other MCP clients configured with `TRADING_EXCLUDE` do not see the write actions.
- Sector and correlation guards in the portfolio action planner (`portfolio_risk.py`): a purchase is deferred with `BLOCKED_BY_SECTOR_CONCENTRATION` or `BLOCKED_BY_CORRELATION` when its sector or its correlation cluster would exceed 30 % of the invested value; works for ADD/BUY of the position engine and new entries, sequentially and without re-ranking; external funding does not lift the guards; missing sector or price data never blocks.
- Security alias resolution for market intelligence and the opportunity view (`security_aliases.py`): one `security_id` per security, symbols/ISIN/WKN as aliases; a news query by public symbol, Yahoo symbol, other alias or ISIN returns the same security and the same events.
- Company-wire RSS source adapter on the existing market-intelligence pipeline (PR Newswire feeds, configurable in `universe/news_feeds_v1.json`), with per-feed health in the report and isolation of broken feeds.
- Deterministic cross-source deduplication of news (event id, URL, normalized headline within a time window); merged sources are listed as `duplicate_sources` in detail answers.
- Matching diagnostics in detail answers (`security_ids`, `matches`, `source_event_id`).

### Changed
- Free-text attribution of wire releases requires an explicit identification (ISIN, exchange-qualified ticker or full company name); a bare ticker word never matches.
- Market-intelligence events and reports remain readable by earlier versions (new fields are optional).
- The MCP tool set grows from 15 to 20 tools; the 15 earlier tools keep their description and schema.
- Dependency: `mcp` 2.2.0 → 2.3.0 (`requirements.txt`, `requirements-gui.txt`).

## [0.3.0] - 2026-10-09

### Added
- External funding in the Portfolio Action Planner (`metadata.external_funding_available`, default off): lifts only the cash/reserve shortage for BUY and ADD; the Swing maximum and the weight, data and campaign guards stay binding, and nothing is booked
- Generic canonical CSV transaction import (`Import-TradingTransactions.py --format canonical`), independent of any broker or portfolio tool
- Parqet source adapter on the same import path (`--format parqet`); cumulative exports, duplicate and historical detection and the dry run keep working
- Strategy-aware initialization: `--strategy`, `--create-securities`, `effective_from` taken from the start of the held position
- Automatic Swing-campaign initialization and reconciliation, with `--campaign-opened-at` for starts that cannot be derived (for example after a transfer-in)
- Complete dry run on an in-memory copy of the database, and a result with `validation_status` and `open_items`
- Import documentation in German and English (`docs/trading-import.de.md`, `docs/trading-import.en.md`) and a synthetic example CSV (`examples/trading-import-example.csv`)
- GitHub CodeQL, Dependency Review and Dependabot (GitHub Actions and Python), with SHA-pinned actions
- `requirements.txt` with the direct runtime dependencies at their tested versions

### Changed
- The Parqet importer is now a thin adapter on the provider-neutral import engine `transaction_import.py` (the former names are still exported); `Import-ParqetTransactions.py` runs `Import-TradingTransactions.py --format parqet`
- `imports.records_failed` now counts only rows that could not be processed

## [0.2.0] - 2026-10-09

### Added
- Deterministic Portfolio Action Planner (`portfolio_action_plan`): post-action capital, PROMOTE entry evaluation, ranking and sizing — simulation only, no orders
- Net proceeds / tax simulation for planned SELL/TRIM actions (average-cost basis, conservative view)
- Multi-currency FX support (ECB reference rates for USD, GBP, AUD and KRW; GBp pence quotes are normalized to GBP)
- Point-in-time visibility rules for fundamentals (`filing_date` / `fetched_at`)
- Swing campaign reconciliation for Parqet imports (transaction-linked `add` / `manual_reduction` events; ambiguous cases write nothing)
- Candidate Discovery over a versioned large-cap universe (read-only; report plus the MCP reader `get_candidate_discovery`)
- Market Intelligence from official feeds, SEC filings and Yahoo headlines (rule-based classification; report plus the MCP reader `get_market_intelligence`)
- Unified Opportunity View (`get_opportunity_view`, MCP tool no. 15)
- Automated Discovery and Market Intelligence scheduled tasks
- Versioned deployment workflow (`deploy/Deploy-TradingAgent.ps1`: Check / Deploy / Rollback)
- Bilingual DE/EN technical and query documentation

### Changed
- MCP responses optimized for lower context usage (compact default, `detail=true` on request, response size guard)
- Frontend-neutral MCP architecture and documentation
- Repository and privacy cleanup: neutral default SEC User-Agent (set `SEC_USER_AGENT` for production use)
- Public/private sector-map split (`sector_map_v1.json` is public; an optional local `sector_map_local.json` is merged by the collector)
- Deployment and scheduler documentation updated

### Fixed
- Point-in-time handling of fundamentals: the same visibility rule on the current and the explicit `as_of` path; rows without a publication date are capped at `partial`
- Stale or inconsistent documentation corrected (scheduler, deployment, task names, examples)

### Removed
- `Canonicalize-TradingUniverse.py` (hand-maintained security reference list)

### Operations / Deployment
- 6 scheduled trading tasks (market data, FX rates, events/news, SEC fundamentals, candidate discovery, market intelligence)
- Explicit runtime manifest (`deploy/deploy-manifest.json`)
- Backup, hash and integrity verification on every deploy
- Protected local sector map (never overwritten or created by the deploy)

### Documentation
- README English-only
- 6 complete DE/EN documentation pairs
- Query examples for all 15 MCP tools

## [0.1.1] - 2026-09-28

### Added
- Swing horizon (`horizon_months_min`/`horizon_months_max`) is now functionally enforced — the runner closes automatically from `horizon_months_max` onward (`SWING_MAX_HORIZON_REACHED`)
- Productive events/news pipeline (`Backfill-TradingEventsNews.py`): `events` from SEC EDGAR (8-K/6-K), `news` from Yahoo Finance search
- Automated daily/weekly backfills as Windows Scheduled Tasks: market data, FX rates, SEC fundamentals, events/news

### Changed
- Swing TP1/TP2 quantity logic is derived centrally from `SwingStrategyConfig` instead of hardcoded literals
- `decision_engine._confidence()`: `valuation`/`event_risk` UNAVAILABLE now acts neutrally instead of as a penalty
- CLI database path parameter unified to `--db-path` across all tools (`--db` remains a working alias)
- Various runtime/query optimizations in the orchestrator runtime path

### Fixed
- Removed the unused `RiskTargetConfig` (without defined semantics)
- Removed the dead schema tables `decisions`/`analysis_history`
- The `Migrate-TradingStrategyAssignments.py` dry run now structurally opens a read-only connection (`mode=ro` + `PRAGMA query_only`)

### Known limitations
- estimates/ratings/price_targets currently have no productive data source
- Yahoo quoteSummary requires authenticated/browser-style access
- FMP endpoints required for these data are not available under the chosen home/free plan
- valuation quality therefore remains UNAVAILABLE where no other valuation data exists

## v0.1.0

First functional release of the Trading Agent.

Included:
- Trading DB and schema
- Security master data / symbol resolution
- Market data and market snapshot
- Fundamentals research / SEC / IR
- FX support
- Portfolio context and allocation guardrails
- Strategy assignment
- Swing campaign lifecycle
- Entry/add sizing
- Analytics and watchlist ranking
- Candidate decision
- Strategy suggestion
- Swing promotion
- Decision engine
- Trading orchestrator
- Parqet import
- Corporate actions / split handling
- OpenWebUI trading tool
- CLI/management tools
- Technical documentation
- Apache-2.0 license
- Security / contributing policy
