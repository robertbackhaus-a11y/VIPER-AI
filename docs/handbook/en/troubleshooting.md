# Troubleshooting

This chapter collects the most common problems across all pages. The chapters of the individual pages contain their own cases as well.

## VIPER-AI does not start or is not reachable

| Symptom | Fix |
|---|---|
| `http://127.0.0.1:8765/` does not load | start VIPER-AI from the Start menu; if it is already running, starting only opens the browser |
| Port in use | another application uses 8765; start VIPER-AI with `viper-ai-web --port 8766` |
| After an update the Depot strategy page is missing values or does not save | `viper-ai run Migrate-TradingDepotStrategy.py --write` ([Getting started](getting-started.md)) |
| Setup aborts with "still running" | end VIPER-AI with **Stop**, run the setup again |

## Values missing or stale

| Symptom | Cause | Fix |
|---|---|---|
| Market value missing, "nicht bewertet" | a price or ECB rate is missing or older than 5 days | [Tasks](tasks.md): run market data and FX now; check the Yahoo symbol in [Master data](masterdata.md) |
| Return "nicht berechenbar" | days without complete valuation in the period | re-fetch the price history; choose a shorter period |
| Fundamentals "unavailable" | SEC CIK missing, report not found | [Master data](masterdata.md): fetch suggestions; fundamentals task |
| "Effective Exposure nicht beurteilt" | ETF holdings missing or older than 120 days | ETF data task; expected for ETFs without published holdings |
| "Sektor unbekannt (n)" | securities without a sector group | set the sector in [Master data](masterdata.md) or the [watchlist](watchlist.md) |

## Holdings, cost, results

| Symptom | Cause | Fix |
|---|---|---|
| Wrong quantity | missing, duplicate or misassigned transaction | filter [Transactions](transactions.md) by security and correct |
| Realised result differs from the broker | average cost instead of FIFO | expected, see the [glossary](glossary.md) |
| Cash outdated | no new balance recorded | use "adjust cash" on manual bookings; set the cash balance with `Manage-TradingCapitalState.py` |
| Sale refused ("im Depot lagen aber nur …") | holding would become negative on some day | check date, depot and quantity; record the missing purchase first |

## Engine and planner

| Symptom | Cause | Fix |
|---|---|---|
| No entry planned | swing maximum, reserve, limit or score below 20 | read the limit on the [dashboard](dashboard.md) and the plan block in the [planner](planner.md) |
| Swing position without stop/TP | no open swing campaign | set the strategy to Swing again in [Portfolio](portfolio.md) |
| "Mixed" in Gesamt | different strategy per depot | expected; choose a single depot |
| Limits differ from expectations | depot strategy or composed total | check the [depot strategy](depot-strategy.md) |

## Chat and analyses

| Symptom | Fix |
|---|---|
| "Ollama Fehler" (or Basalt, OpenAI, Anthropic) | start the model server or set the API key ([Settings](settings.md)) |
| "Modell fehlt" (model missing) | choose an installed model in [Settings](settings.md) |
| Timeout after 300 s | choose a smaller model or resume the analysis |

## Protecting your data

- The database is backed up before every import and every setup update.
- A second installation (for example for testing) reads the same database through the shared settings file. Start it with its own database, for example `viper-ai-web --db C:\Test\trading.db --port 8766`.
- The database is in the installation's data folder (`viper-ai paths` shows the path). Back up this folder regularly.
