# Getting started

## Purpose and background

VIPER-AI runs entirely on your computer. A small web server provides the interface in the browser (address `http://127.0.0.1:8765/`), and a local SQLite database stores depots, transactions, prices and analyses. An optional language model (local Ollama or Basalt, optionally OpenAI or Anthropic, see [Settings](settings.md)) is needed only for [Chat](chat.md) and [Intelligence](intelligence.md). With a local model your data does not leave the computer; only the data tasks fetch public price, exchange-rate, news and fundamental data.

Principles that apply throughout:

- **No orders.** VIPER-AI simulates and records. Buying and selling happens at your broker.
- **Nothing missing is estimated.** If a price, an exchange rate or a metric is missing, VIPER-AI shows the gap ("nicht verfügbar" = not available, "nicht bewertet" = not valued) instead of an invented value.
- **Writes only after a check.** Every write (transaction, strategy, master data, import) first shows its effect and saves only afterwards.
- **Base currency euro.** Foreign-currency amounts are converted with the European Central Bank (ECB) reference rate.

## The screen

![Dashboard with header and navigation](../images/dashboard.png)

1. **Depot switch:** choose a depot or Gesamt (total); almost every page calculates in this context.
2. **Help (?)**: opens the guide chapter of the current page.
3. **Neu berechnen** (recalculate): makes the engine recalculate immediately (otherwise a result up to 60 seconds old is shown).
4. **Key figures** of the page.
5. **Depot- und Kapitalentwicklung** (portfolio and capital development) chart.
6. **Period selection** (1M to MAX).
7. **Allocation** by position, strategy and sector.
8. **Status chips:** "Datenbank OK" (database) and "Ollama OK"; the gear opens [Settings](settings.md), **Stop** shuts VIPER-AI down.

The navigation with all menu items is on the left. **☰** collapses it to an icon bar; in narrow windows ☰ shows and hides it.

## Step by step

### Installing on Windows

1. Download `VIPER-AI-Setup-v<version>.exe` and `SHA256SUMS.txt` from the project's release page.
2. Run the setup and choose the installation folder (default `C:\tools\Viper-AI`). No administrator rights and no separate Python installation are needed.
3. Optional: start at logon and a desktop shortcut.
4. Start **VIPER-AI** from the Start menu. The browser opens the interface; otherwise open `http://127.0.0.1:8765/`.

To update, run the new setup into the same folder. The setup stops the running instance, backs up the database and task configuration and replaces only the program files. Your data is kept.

### First start with your own data

1. **Database:** Reuse an existing VIPER database or create an empty one: `viper-ai run Initialize-TradingDatabase.py`.
2. **Create depots:** In [Settings](settings.md) under "Depots" (for example one depot per person or per purpose).
3. **Bring in transactions:** Import the broker export with [Import](import.md) or record single executions in [Transactions](transactions.md).
4. **Enter cash:** Record the current cash balance of each depot once, for example for depot 2 as of 1 December 2026:
   `viper-ai run Manage-TradingCapitalState.py set --portfolio-id 2 --as-of 2026-12-01 --currency EUR --cash-available 9200 --source statement --write`.
   After that, every manual transaction with "Cash des Depots entsprechend anpassen" (adjust the depot's cash) carries the balance forward ([Transactions](transactions.md)).
5. **Define the strategy:** Save goal, horizon, corridors and limits for each depot in [Depot strategy](depot-strategy.md).
6. **Set up the data tasks:** On the [Tasks](tasks.md) page choose **Deployen** (deploy) so that prices, exchange rates, news and fundamentals are loaded regularly.
7. **Optional Ollama:** For chat and Intelligence, install Ollama, pull a model and select it in [Settings](settings.md).

### Upgrading to version 1.8.0

The depot strategy needs a new table. After the update, run once (dry run first, then write):

```
C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe run Migrate-TradingDepotStrategy.py
C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe run Migrate-TradingDepotStrategy.py --write
```

The migration only creates the empty table `depot_strategy`; existing data is not changed. Without it the Depot strategy page shows the standard values and saves nothing.

### Stopping

**Stop** at the top right (after confirmation) or `viper-ai stop` ends the web server. Scheduled data tasks are separate processes of the Windows Task Scheduler and keep running independently.

## Metrics, calculation and data sources

| Data | Source | Update |
|---|---|---|
| Daily prices | Yahoo Finance | daily 17:15 (market data task) |
| Exchange rates | ECB reference rates | daily 17:20 |
| News and events | sources of the events/news task | daily 17:25 |
| Fundamentals and valuation | SEC EDGAR, investor-relations reports, own calculation | Sundays 10:00 |
| ETF composition | provider data | Sundays 11:00 |
| Transactions, cash, strategy | your entries and imports | as needed |

The header of each page shows the valuation date, the market data date, the currency and a tooltip "Berechnungsbasis" (calculation basis) with the rules.

## Reading the results

- **Green status chips** mean: database reachable, language model reachable and model present. The chip carries the name of the chosen provider (Ollama, Basalt, OpenAI, Anthropic). Yellow "Modell fehlt" (model missing) means the provider runs but the selected model is not installed.
- **If the language model is not reachable**, only chat and analyses are affected. Dashboard, portfolio, planner and all calculations keep working.
- **Terms like SELL, TRIM or BUY** are engine actions: proposals of a simulation, not orders (see the [glossary](glossary.md)).

## Example

You manage two depots: "Vorsorge" for long-term retirement saving and "Wachstum" for opportunity-oriented investments with a swing share. You import each broker export into its target depot, enter a cash reserve of €5,000 for Vorsorge and €3,000 for Wachstum and set the corridors. From then on the switch "Gesamt" shows your entire wealth, "Vorsorge" and "Wachstum" only the one depot with its own strategy.

## How it works with other functions

The [tasks](tasks.md) supply the data, [Import](import.md) and [Transactions](transactions.md) the holdings, and the [depot strategy](depot-strategy.md) the yardstick. All analysis pages read this common basis; there is no second calculation logic.

## Limitations, common errors and fixes

| Problem | Cause | Fix |
|---|---|---|
| Browser shows "page not reachable" | Server not running | Start VIPER-AI from the Start menu |
| "Datenbank Fehler" (database error) | Wrong path or file locked | Check the database path in [Settings](settings.md) |
| "Ollama Fehler" (or "Basalt Fehler" …) | model server not started or API key missing | start the server or set the key ([Settings](settings.md)); chat and analyses work only afterwards |
| Values missing ("nicht verfügbar") | Prices or exchange rates stale | Check the market data and FX tasks ([Tasks](tasks.md)) |
| Depot strategy page does not save | Migration missing | Run `Migrate-TradingDepotStrategy.py --write` (see above) |

More cases: [Troubleshooting](troubleshooting.md).
