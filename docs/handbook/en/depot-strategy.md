# Depot strategy

## Purpose and background

Every depot has its own purpose: a retirement depot should grow steadily over decades, a growth depot may fluctuate and hold actively traded swing positions. The **depot strategy** defines for each depot what VIPER-AI measures it against:

- **Investment goal, horizon, orientation and principles** as text. They do not calculate, but they are the yardstick for [Intelligence](intelligence.md) and [Chat](chat.md) and appear in [Monitoring](monitoring.md) and [Review](review.md).
- **Long-term/swing corridors:** target bands for the share of long-term and time-limited positions.
- **Cash reserve and external funding:** how much cash is never invested and whether purchases beyond the cash may be planned.
- **Single-security, sector and correlation limits:** how strongly the depot may concentrate on one company, one sector or co-moving securities.
- **Swing rules:** top-ups, stop loss and profit targets.

A depot without values of its own uses the **standard values** (the previous fixed configuration). Each parameter can be own or standard.

The depot strategy is **separate from the strategy assignment of individual securities**: whether a security is Long-Term or Swing is set in [Portfolio](portfolio.md). The depot strategy decides which shares, limits and rules apply to the depot.

## The screen

### Total view

![Depot strategy in the total view](../images/strategy-total.png)

1. **Note** on how Gesamt is composed from the depots
2. **Depots** with strategy origin, weight (share of total value), goal and horizon
3. **Werte je Depot und Gesamt** (values per depot and total): every parameter per depot, composed and standard; own values green and bold
4. **Gesamt gegenüber der zusammengesetzten Strategie** (total against the composed strategy): shares, cash, limits and findings
5. **Each depot against its own strategy**: shows which depot leaves its frame

### A single depot

![Depot strategy of one depot](../images/strategy-depot.png)

1. **Depot switch**: editing only when a single depot is selected
2. **Anlageziel und Grundsätze** (goal and principles; free text, horizon in years)
3. **Stand gegenüber der Strategie** (status against the strategy): long-term and swing share with corridor, cash with reserve, limits and findings
4. **Long-Term-/Swing-Korridore** and the other parameter groups
5. **Herkunft** (origin) of each parameter: "eigener Wert" (own value) or "Standard"

![Saving and resetting](../images/strategy-depot-save.png)

1. **Swing-Regeln** (swing rules)
2. **Speichern** (save): checks and saves all values
3. **Auf Standard zurücksetzen** (reset to standard): removes all own values of the depot

## Step by step

### Defining a depot's strategy

1. Choose a **single depot** at the top and open **Depotstrategie**.
2. Enter **Anlageziel** (goal), **Anlagehorizont (Jahre)** (horizon in years), **Investmentausrichtung** (orientation) and **Strategiegrundsätze** (principles), each at most 4,000 characters.
3. Enter the desired values in the tables. **An empty field means the standard value**; the Standard column shows it.
4. **Speichern.** VIPER-AI checks the values as a whole; if they contradict each other a message appears and nothing is saved.
5. The block **Stand gegenüber der Strategie** recalculates with the new values at once.

### Returning to the standard

- One parameter: clear the field and save.
- All parameters: **Auf Standard zurücksetzen** and confirm. The texts are removed as well.

### Checking the total view

Choose **Gesamt**. The table shows all depots side by side, below it each depot against its own strategy. Nothing is edited in Gesamt.

## Metrics, calculation and data sources

### Parameters

| Parameter | Standard | Effect |
|---|---|---|
| Long-Term min / max | 60% / 70% | target band of the long-term share; note on deviation |
| Swing min / max | 30% / 40% | target band of the swing share; above the maximum new swing purchases are deferred |
| Cash reserve | €10,000 | cash the planner never invests |
| External funding | no | yes: purchases beyond cash may be planned (planning figure, not a deposit) |
| Single-security limit | 20% | maximum weight of a company including its ETF share after a purchase |
| Initial swing position | 10% | maximum weight of a new swing position |
| Sector limit | 30% | maximum weight of a sector after a purchase; also applies to correlation clusters |
| Correlation threshold | 70% | from this correlation (r = 0.70) securities form a cluster |
| Top-up at most | 25% | top-up of a swing position as a percentage of the original quantity |
| Number of top-ups | 1 | allowed top-ups per swing campaign |
| Swing stop loss | 15% | loss against cost at which the engine proposes a full sale |
| Profit target 1 (TP1) | 20% | gain at which 25% of the original quantity is sold |
| Profit target 2 (TP2) | 25% | gain at which sales continue up to 75% of the original quantity in total |

### Checks when saving

- A corridor's minimum not above its maximum.
- Long-term min + swing min at most 100%.
- Long-term max + swing max at least 100% (otherwise no depot could meet both corridors).
- Initial swing position not above the single-security limit.
- Sector limit and correlation threshold above 0; horizon 1 to 99 years.

### Composed total strategy

Gesamt does not override the depots. For the total view VIPER-AI composes the strategies of the active depots like this:

| Parameter | Rule |
|---|---|
| Cash reserve | sum of the depots |
| Shares, limits, thresholds, stop loss, profit targets | average weighted by depot value |
| Number of top-ups | smallest value |
| External funding | only if every depot allows it |

### Where the strategy is used

| Function | Use |
|---|---|
| [Planner](planner.md) and capital allocation | corridors, reserve, external funding, single-security, sector and correlation limits, swing rules of the selected depot (Gesamt: composed) |
| [Dashboard](dashboard.md) | target bands and allocation notes in "Portfolio laut Engine" |
| [Decision support](decision-support.md) | portfolio fit against the depot's limits and corridors |
| [Portfolio construction](construction.md) | target bands, reserve, limits of the findings and the what-if checks |
| [Sectors](sectors.md) | sector limit of the guard column |
| [Intelligence](intelligence.md) and [Chat](chat.md) | goal, horizon, orientation and principles as the yardstick of the analysis; chat tool `get_depot_strategy` |
| [Monitoring](monitoring.md) and [Review](review.md) | block "Maßstab: Depotstrategie" and exposure findings against the depot's limits |

Data source: table `depot_strategy` (one row per depot, empty columns = standard). Standard values: the program's fixed configuration.

## Reading the results

- **"Das Depot liegt innerhalb seiner Strategie."** (the depot is within its strategy): no finding; shares within the corridors, cash above the reserve, no limit exceeded.
- **Findings** name the exceeded limit with value and limit, for example "Sektor über der Grenze: SEMICONDUCTORS · 53,6 % (Grenze 30,0 %)" (sector above the limit). A finding is not a sell recommendation; it explains why the planner defers further purchases in that area.
- **Total within the frame, a depot not:** this is possible because deviations of the depots can offset each other. That is why the total view also lists each depot against its own strategy.
- **Green and bold** in the total table: own value of the depot; normal: standard value.

## Example

The demo data has two depots with different strategies:

| Parameter | Vorsorge | Wachstum | Gesamt | Standard |
|---|---:|---:|---:|---:|
| Long-Term | 90–100% | 60–80% | 83.1–95.4% | 60–70% |
| Swing | 0–10% | 20–40% | 4.6–16.9% | 30–40% |
| Cash reserve | €5,000 | €3,000 | €8,000 | €10,000 |
| Single-security limit | 15% | 30% | 18.4% | 20% |
| Sector limit | 35% | 30% | 33.9% | 30% |
| Swing stop loss | 15% | 12% | 14.3% | 15% |

Vorsorge holds 77.2% of the total value, Wachstum 22.8%. The total single-security limit is therefore 0.772 × 15% + 0.228 × 30% = 18.4%, the reserve €5,000 + €3,000 = €8,000.

Effects:

- **Vorsorge** reports "Firma über der Einzelwertgrenze: Rheintal Versicherung AG · 21,7 % (Grenze 15,0 %)" (company above the single-security limit). With the standard limit of 20% the finding would be smaller, with Wachstum's limit of 30% there would be none.
- **Wachstum** holds 68.5% swing (corridor 20–40%). The planner would not plan any further swing purchase there. The swing position Kupferberg Minen is 51% below cost; with the stop loss of 12% the engine proposes a full sale.
- **Intelligence** assesses an analysis in depot Wachstum against the goal "Überdurchschnittliches Wachstum" (above-average growth) with an 8-year horizon, in depot Vorsorge against "Altersvorsorge und Vermögensaufbau" (retirement and wealth building) with 20 years.

## How it works with other functions

The depot strategy does not replace any engine: it supplies the same parameters that used to be fixed, only per depot. [Planner](planner.md), [Portfolio construction](construction.md), [Decision support](decision-support.md), [Sectors](sectors.md), [Intelligence](intelligence.md), [Chat](chat.md), [Monitoring](monitoring.md) and [Review](review.md) read it from the same source.

## Limitations, common errors and fixes

| Message or observation | Cause | Fix |
|---|---|---|
| "Die Datenbank hat noch keine Depotstrategien …" | migration missing | `viper-ai run Migrate-TradingDepotStrategy.py --write` |
| Fields not editable | Gesamt selected | choose a single depot |
| "… ist größer als …" (is greater than) | minimum above maximum | correct the corridor |
| "Die Obergrenzen … ergeben zusammen weniger als 100 %" | corridors exclude each other | raise the maximums |
| "Die Erstposition Swing darf nicht größer sein als die Einzelwertgrenze" | contradicting limits | lower the initial position or raise the single-security limit |
| Planner does not buy despite free cash | swing maximum, reserve or a limit reached | read the page's findings; adjust the strategy deliberately or rebalance |

Limitations: the texts are not evaluated, only passed on. Tax rates, data age and analysis metrics cannot be set per depot. A change applies immediately; earlier analyses keep their state at the time.
