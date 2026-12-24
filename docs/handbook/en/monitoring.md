# Monitoring

## Purpose and background

An investment thesis holds only as long as its basis holds. **Monitoring** shows **what has changed since the last investment decision**: in the theses, the fundamentals and valuation, in the depot's exposure against its [depot strategy](depot-strategy.md), and in company events. This yields open reassessments with a direct entry into the [Intelligence](intelligence.md) analysis.

## The screen

![Monitoring](../images/monitoring.png)

1. **Maßstab: Depotstrategie** (yardstick: depot strategy): goal, horizon and orientation of the depot; long-term and swing share against the corridors, cash against the reserve, number of findings; link "Strategie ansehen" (view strategy)
2. **Investmentthesen und Veränderungen seit der letzten Analyse** (theses and changes since the last analysis)
3. **Fundamental- und Bewertungsbefund** (fundamental and valuation finding) per security with data quality
4. **Exposure-Veränderung** (exposure change): capital, comparison state, findings against the depot strategy's limits

Below: **Unternehmensereignisse** (company events), **Offene Neubewertungen** (open reassessments) and **Einstieg in die Intelligence-Analyse** (entry into the Intelligence analysis).

## Step by step

1. Choose a depot (Gesamt shows all depots).
2. Check the **yardstick** block: is the depot within its frame?
3. In **Investmentthesen** read the column **Veränderung** (change); "relevant" needs attention.
4. Work through **Offene Neubewertungen**: for each security open the last case with **Intelligence-Analyse öffnen** and **Neu bewerten** (reassess) if needed.
5. Check **Exposure-Veränderung**: new findings since the comparison state.

## Metrics, calculation and data sources

### Change of a thesis

| Class | Meaning |
|---|---|
| unchanged | data identical to the state of the last analysis |
| new_data | only prices, news or event counters moved (daily update, no substantive change) |
| relevant | position, engine action, fundamentals or valuation differ: the thesis was made on a different basis |
| no_reference | there is no finished analysis to compare with yet |

### Fundamental and valuation finding

Change of fundamental metrics and multiples against the state of the last analysis; by default a change of 10% or more counts as relevant.

### Exposure

For each area (depot) the composition today and at the comparison state, with findings against the depot strategy: sector above the limit, company above the single-security limit including ETF share, correlation cluster above the limit, long-term or swing share outside the band.

### Open reassessments

A security is open when a trigger exists: thesis (thesis changed relevantly or expired), event (new company event), fundamental, valuation or exposure.

Sources: analysis cases, fundamentals, valuation metrics, news and events, depot composition, depot strategy.

## Reading the results

- **Kapital** (capital) in the exposure change is always the total wealth of all depots (invested + cash), even when a single depot is selected. The table below shows the value of the selected depot.
- **"kein Vergleichsstand"** (no comparison state): the first comparison is made after the next analysis.
- **Company events "zugeordnet / nicht zugeordnet"** (assigned / unassigned): assigned = linked to a position, thesis or watchlist entry; duplicate reports are merged.
- **"Neubewertung empfohlen"** (reassessment recommended) is a hint, not an action: whether the thesis still holds is your decision after reading the analysis.

## Example

Depot Wachstum: the yardstick shows "Überdurchschnittliches Wachstum · Horizont 8 Jahre" and 4 findings (swing 68.5% against a 20–40% corridor). The theses on KBM, SLSW and VCHP are "unchanged". Nevertheless all three are listed under **Offene Neubewertungen**: for SLSW and VCHP there are new company events (trigger event), and all three theses are due for review (trigger thesis). The exposure findings name Semiconductors above the sector limit and Voltchip above the single-security limit.

## How it works with other functions

- Creating and renewing theses: [Intelligence](intelligence.md).
- Limits: [Depot strategy](depot-strategy.md).
- Looking back: [Review](review.md).
- News and fundamentals: [Tasks](tasks.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| All theses "no_reference" | no analyses yet | [Intelligence](intelligence.md): start analyses |
| No events | news task has not run | check [Tasks](tasks.md) |
| Fundamental finding "partial" | some metrics missing | check master data (SEC CIK) |
