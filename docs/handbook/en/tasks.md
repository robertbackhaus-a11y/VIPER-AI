# Tasks

## Purpose and background

VIPER-AI needs current data: daily prices, exchange rates, news, fundamentals and ETF compositions. Seven **tasks** load them; the operating system's scheduler (Windows Task Scheduler, or systemd timers on Linux) starts them regularly. The **Aufgaben** (tasks) page shows schedule, state, last run and data date of each task and transfers changes to the scheduler. The web server itself never starts a task on its own.

## The screen

![Tasks](../images/tasks.png)

1. **Header** with number of tasks, stale data, notes and timestamp
2. **Deployen** (deploy): transfers all definitions to the scheduler
3. **Datenstand** (data date) per task (red "veraltet" = stale when too old)
4. **ETF-Datenstand**: date and status of the ETF holdings

Per task: schedule (time(s), day), **Speichern** (save), ⚠ if the VIPER definition and the scheduler differ, **Aktiv** (active), status with last run, data date, last success, next run. Clicking a task shows the end of its log.

## Step by step

1. After installation or an update: **Deployen**. Missing tasks are created, differing ones adjusted.
2. Change a schedule: enter time(s) and day, **Speichern**. The change is transferred immediately.
3. Suspend a task: untick **Aktiv**.
4. Run now: **Jetzt ausführen** (run now, after confirmation); the page follows the run to its end.
5. Check errors: click the task, read the **Log**.
6. After deleting, **Wiederherstellen** (restore) brings back the built-in definition.

## Metrics, calculation and data sources

| Task | Content | Schedule (local time) |
|---|---|---|
| Market data | daily prices of all held and watched securities (Yahoo) | daily 17:15 |
| FX rates | ECB reference rates (USD, GBP, AUD, KRW, CNY, NZD) | daily 17:20 |
| Events / News | news and company dates | daily 17:25 |
| Fundamentals + Valuation | SEC data, investor-relations reports, valuation metrics | Sundays 10:00 |
| Candidate Discovery | search for swing candidates in a fixed universe of liquid large caps | daily 17:35 |
| Market Intelligence | report on news situation and attention | daily 08:15 and 17:45 |
| ETF data | holdings and sector breakdowns of the ETFs | Sundays 11:00 |

Missed runs are caught up as soon as the computer is running again. A second simultaneous run of the same task is prevented. The tasks run as the logged-on user without a stored password.

## Reading the results

- **Data date "veraltet"** (stale): the data is older than expected. Prices count as stale after 5 days, the market intelligence report after 24 hours.
- **"kein Report – veraltet"** (no report, stale) for Discovery or Market Intelligence: the last run left no valid report.
- **⚠** next to the schedule: the task was changed outside VIPER-AI; **Deployen** restores the VIPER definition.
- **Note on the runtime root**: the tasks work with the installation's data folder. If a different folder is configured than the one being deployed for, VIPER-AI refuses to deploy.

## Example

After a holiday the page shows "Daten veraltet: Candidate Discovery, Market Intelligence, ETF-Daten" (data stale). The daily tasks catch up at the next start. For an immediate update choose **Jetzt ausführen** for market data, then **Neu berechnen** on the [dashboard](dashboard.md).

## How it works with other functions

All pages read the data of these tasks: prices for [Portfolio](portfolio.md) and [Planner](planner.md), fundamentals for [Decision support](decision-support.md) and [Intelligence](intelligence.md), news for [Monitoring](monitoring.md) and [Watchlist](watchlist.md), ETF data for [Sectors](sectors.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Status "Fehler" (error) | network, source not reachable | read the log; repeat the run |
| Deploy refused | environment variable `VIPER_TRADING_ROOT` points to another folder | correct or remove the variable |
| Task does not run after a restart | deactivated or not deployed | set it active, **Deployen** |
| ETF holdings "fehlt" (missing) | provider supplies no data | expected for some ETFs |
