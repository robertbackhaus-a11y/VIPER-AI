# Watchlist

## Purpose and background

The **watchlist** collects securities you are watching or considering for an entry, and held securities you follow closely. For each entry it shows the engine's technical assessment (momentum score, rank), separately a fundamental score with components and coverage, the classification for a swing entry, the status in the entry plan, data quality and news. Here you also set strategy, priority and sector and add new securities to the database.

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
| Rang, Momentum | engine momentum score from trend (price above SMA50/SMA200, SMA50 above SMA200), performance 1/3/6 months, RSI 14 and 52-week drawdown; each component capped; the sum runs from about −90 to +70; rank by descending score |
| Fundamental | separate fundamental score 0–100 (see below); "Daten unzureichend" (insufficient data) below 60 % coverage, "Nicht anwendbar" (not applicable) for ETFs |
| Widerspruch (conflict) | "Momentum ohne Fundament" (momentum ≥ 50, fundamental < 40) or "Fundament ohne Momentum" (fundamental ≥ 60, momentum < 20) |
| Status | watchlist status (for example Beobachtung = watching) |
| Einstufung | result of the swing release: PROMOTE (released), KEEP_WATCHING, REJECT, DATA_INSUFFICIENT |
| Einstieg (entry) | status in the [planner](planner.md)'s entry plan, for example ENTRY_READY or WAIT_FOR_TRIGGER |
| Daten (data) | quality of technical data: OK from 200 price days, limited from 30, otherwise insufficient; stale after 5 days without a price |
| News | news situation of the market intelligence report: high attention, attention, clear, not available |
| Bestand (held) | yes if held in an active depot |
| Sektor | sector group; "(lokal)" = from the local mapping |
| Komponenten | points per component: Bew(ertung) = valuation, CF = cash flow, Wachst(um) = growth, Bilanz = balance sheet; for banks and insurers EKR (return on equity) instead of CF and no balance sheet |
| Abdeckung (coverage) | share of the weighted metrics that are available |
| Fund.-Stand | period end of the trailing twelve months (TTM) the fundamental score is based on |
| Hinweise (notes) | number of notes; the tooltip explains them (for example base effect, loss, outdated valuation row) |

### Fundamental score

The fundamental score is a perspective of its own next to the momentum score. It changes neither the momentum score nor rank, classification, entry or planner, and the two scores are never combined into an overall score. It has nothing to do with the column "Daten" or the data quality of the swing release.

| Component | Weight | Metrics |
|---|---|---|
| Valuation | 35 | P/E and EV/EBITDA; relative to the median of the sector group when at least 5 values of the group exist, otherwise absolute bands (P/E 10 to 35, EV/EBITDA 6 to 25) |
| Cash flow | 25 | FCF yield (8 % and more full points, 0 % and less none) and FCF relative to net income (1.0 full points, 0.5 none) |
| Growth | 25 | revenue and net income of the trailing twelve months against the twelve months one year earlier; each rate capped at −30 % to +30 %, the raw value stays visible |
| Balance sheet | 15 | net debt to EBITDA (0 or net cash full points, 4 and more none) |

Rules:

- **Missing values never count as zero.** The weights of the available metrics are normalised; below 60 % coverage there is no score.
- **A loss is never cheap:** a negative P/E or negative EBITDA gives 0 points.
- **Base effect:** above +100 % growth or with a prior-year net income below 1 % of prior-year revenue the note BASE_EFFECT is shown. With a prior-year net income of zero or below no rate is calculated.
- **Banks and insurers** (reviewed list in `financial_models_v1.json` or an industry naming a bank/insurer) are rated with P/E, P/B (1 to 3), return on equity (15 % full points, 5 % none) and growth; FCF, EV/EBITDA and net debt do not apply. Exchange operators and payment companies stay in the standard model.
- **Known special effects** (one-off payments, an extra week) from `fundamental_special_items_v1.json` are flagged, not adjusted.
- **All weights, bands and thresholds are untested starting assumptions.** No backtest supports them; they are set centrally in `strategy_config.FundamentalScoreConfig`.

Sources: prices (Yahoo), engine assessment, market intelligence report (Market Intelligence task), candidate discovery (Candidate Discovery task), sector map.

## Reading the results

- **A high score is not a buy signal.** Only when the classification is PROMOTE and the planner reports ENTRY_READY does VIPER-AI plan an entry, and even then only as a simulation.
- **Score below 20:** WAIT_FOR_TRIGGER; no swing entry is planned.
- **"News-Bericht fehlt"** (news report missing): the market intelligence report is missing or older than 24 hours.
- **Empty score cell:** data for the calculation is missing; the entry is sorted to the end, not removed.
- **The fundamental score is no buy recommendation.** A conflict is a reason to take a look, not a decision; sorting by the column changes no rank.
- **"Daten unzureichend" for the fundamental score:** usually the share count is missing (then P/E and FCF yield are missing) or the valuation row predates the stored fundamentals (note "Bewertungszeile älter …"; the next valuation task refreshes it).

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
| Fundamental "Daten unzureichend" | share count, fundamentals or prior-year base missing | check the data gaps in [Master data](masterdata.md); nothing is estimated |
| Valuation always "absolute" | fewer than 5 values of the sector group with P/E or EV/EBITDA | note it; add more securities of the group to the database |
