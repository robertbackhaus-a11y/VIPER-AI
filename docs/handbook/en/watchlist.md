# Watchlist

## Purpose and background

The **watchlist** collects securities you are watching or considering for an entry, and held securities you follow closely. For each entry it shows the engine's technical assessment (momentum score, rank), the classification for a swing entry, the status in the entry plan, data quality and news. Here you also set strategy, priority and sector and add new securities to the database.

The watchlist is global: it applies to all depots. Strategies, however, are per depot; a strategy set in Gesamt applies to the default depot.

## The screen

![Watchlist](../images/watchlist.png)

1. **Header** with number of entries, how many are held, timestamp; filters by status, strategy and data quality
2. **Zur Watchlist hinzufügen** (add to watchlist): a known security by symbol, ISIN, WKN or ID; check first, then add
3. **Neues Wertpapier aufnehmen** (onboard a new security): create a security VIPER-AI does not know yet
4. **Strategie** per entry (Long-Term, Swing, none)
5. **Einstufung** (classification) and the other assessment columns

## Step by step

### Adding a security

1. Under **Zur Watchlist hinzufügen** enter symbol, ISIN, WKN or ID, optionally a priority.
2. **Prüfen** (check): resolves the security, writes nothing.
3. **Hinzufügen** (add).

### Onboarding a new security

1. Under **Neues Wertpapier aufnehmen** enter type (Aktie = share, or ETF), symbol and name (required) and where possible ISIN, WKN, exchange, currency, country, Yahoo and FMP symbol; optionally "nach Anlage zur Watchlist" (add to watchlist afterwards) with a priority.
2. **Prüfen**: VIPER-AI checks the input; it researches and completes nothing.
3. **Anlegen** (create) is only possible after a clean check of the unchanged form.
4. Prices are loaded by the next market data task; immediately via [Master data](masterdata.md).

### Setting strategy, priority and sector

1. Choose strategy, priority (whole number, higher = more important on a tie) and sector in the table.
2. **Übernehmen** (apply) saves in the order strategy, priority, sector; an error stops the sequence.
3. A strategy creates no order and no campaign.

### Removing

**Entfernen** (remove) after confirmation. Entry reason, thesis or notes of the entry are removed with it; the security itself and its transactions remain.

## Metrics, calculation and data sources

| Column | Meaning |
|---|---|
| Rang, Score | engine momentum score from trend (price above SMA50/SMA200, SMA50 above SMA200), performance 1/3/6 months, RSI 14 and 52-week drawdown; each component capped; rank by descending score |
| Status | watchlist status (for example Beobachtung = watching) |
| Einstufung | result of the swing release: PROMOTE (released), KEEP_WATCHING, REJECT, DATA_INSUFFICIENT |
| Einstieg (entry) | status in the [planner](planner.md)'s entry plan, for example ENTRY_READY or WAIT_FOR_TRIGGER |
| Daten (data) | quality of technical data: OK from 200 price days, limited from 30, otherwise insufficient; stale after 5 days without a price |
| News | news situation of the market intelligence report: high attention, attention, clear, not available |
| Bestand (held) | yes if held in an active depot |
| Sektor | sector group; "(lokal)" = from the local mapping |

Sources: prices (Yahoo), engine assessment, market intelligence report (Market Intelligence task), candidate discovery (Candidate Discovery task), sector map.

## Reading the results

- **A high score is not a buy signal.** Only when the classification is PROMOTE and the planner reports ENTRY_READY does VIPER-AI plan an entry, and even then only as a simulation.
- **Score below 20:** WAIT_FOR_TRIGGER; no swing entry is planned.
- **"News-Bericht fehlt"** (news report missing): the market intelligence report is missing or older than 24 hours.
- **Empty score cell:** data for the calculation is missing; the entry is sorted to the end, not removed.

## Example

Voltchip Semiconductor (VCHP) is rank 1 with score 60.5, status watching, data OK, held. Because VCHP is already held, the planner plans no new entry (BLOCKED_EXISTING_POSITION); the swing rules (profit targets, top-up) apply to the existing position. Kupferberg Minen (KBM) has score −8.4: negative trend, no top-up.

## How it works with other functions

- Entry planning: [Planner](planner.md).
- Master data, symbols, price history: [Master data](masterdata.md).
- Sector assignment and concentration: [Sectors](sectors.md).
- In-depth analysis: [Intelligence](intelligence.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Check does not find the security | not in the database | **Neues Wertpapier aufnehmen** |
| "Anlegen" stays disabled | check not clean or form changed | fix the error, check again |
| Data "insufficient" | fewer than 30 price days | fetch history ([Master data](masterdata.md)) |
| Sector missing | symbol not in the sector map | choose a sector in the table (local mapping) |
| Strategy change has no effect in the depot | set in Gesamt (applies to the default depot) | set it in the intended depot |
