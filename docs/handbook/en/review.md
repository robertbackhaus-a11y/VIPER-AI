# Investment review

## Purpose and background

The **investment review** looks back: how good were the past investment decisions? It reconstructs each decision from the transactions (first purchase, top-up, partial sale, full sale), sets it against the engine recommendation and analysis of the time, and shows how theses developed and the performance and contributions per position, sector and strategy.

The review keeps two things strictly apart: **decision quality** (was the decision well prepared?) and the **financial result** (did it make money?). A well-founded decision can lose money and vice versa. There is no quality score, no overall grade and no automatic strategy change.

## The screen

![Review](../images/review.png)

1. **Maßstab: Depotstrategie** (yardstick): the depot's frame as in [Monitoring](monitoring.md)
2. **Historische Investmententscheidungen** (historical decisions): per security depot, state (offen = open, abgeschlossen = closed), quantity, first decision, link to the thesis

![Performance and decision quality](../images/review-performance.png)

1. **Performance und Ergebnisbeiträge** (performance and contributions): figures per strategy, result and return per position, contribution per sector
2. **Entscheidungsqualität** (decision quality): criteria per decision

In between is **Entwicklung der Investmentthesen** (development of the theses); at the end follow deviations between recommendation and transaction, and insights linked to the original analysis case.

## Step by step

1. Choose a depot or Gesamt.
2. Scan **Historische Investmententscheidungen**: which positions are open, which closed?
3. **Performance**: which positions contributed or cost the most? How do long-term and swing compare?
4. **Decision quality**: how many decisions had a prior analysis, a strategy assignment, a checked valuation?
5. Treat **recurring patterns** (from three decisions) as a prompt to review your own approach.

## Metrics, calculation and data sources

### Performance per position

| Column | Calculation |
|---|---|
| Ergebnis EUR (result) | change in market value − net inflows + net dividends in the period, i.e. after fees and taxes. Because the realised result is before tax, the result of a sold position differs from it by the taxes paid |
| Kostenbasis EUR (cost basis) | cost of the open shares |
| Realisiert | stored realised result of the position (EUR) |
| Unrealisiert | market value − cost basis |
| Dividenden netto | dividends after taxes and fees |
| Währungseffekt (currency effect) | part of the result from exchange-rate changes; "nicht verfügbar" if it cannot be determined unambiguously |
| TWR % | time-weighted return of the position from its own depot history |

Cash flows include fees and taxes; foreign-currency amounts are converted at the ECB rate of the transaction date, valuations at the ECB rate of each day.

### Decision quality criteria

| Criterion | met when |
|---|---|
| vorhandene_analyse (prior analysis) | a finished, assignable analysis existed before the decision date |
| bewertungslage (valuation) | the valuation metrics at the time of the decision were complete |
| strategiezuordnung (strategy assignment) | the security had a strategy at the time of the decision |
| kampagnenstatus (campaign status) | a swing campaign existed (long-term: not applicable) |
| abweichung_zu_empfehlung (deviation from recommendation) | the decision matched the stored recommendation |
| thesenbelege (thesis evidence) | a thesis with evidence was assigned |

Status per criterion: **erfuellt** (met), **nicht_erfuellt** (not met), **nicht_pruefbar** (cannot be checked, basis missing), **nicht_zutreffbar** (not applicable). Recurring patterns: for example "purchases against the recommendation", "decisions without a prior analysis", "purchases without strategy assignment"; a pattern counts as recurring from three decisions.

## Reading the results

- **"nicht zuordenbar"** (not assignable) for the thesis: there was no analysis yet at the time of the decision. This is normal for older decisions.
- **Assumptions are never confirmed or refuted automatically.** The review shows the stored evidence of the original and the later state side by side.
- **Result per strategy** shows whether swing or long-term decisions were more successful; it is not a verdict on the strategy itself.
- **Closed positions** have cost basis 0; their result is fully realised.

## Example

Depot Wachstum: five positions, of which Hafenstadt Logistik (HSL) is closed with a +€796 result and 24.6% TWR. Kupferberg Minen (KBM) stands at −€1,953 (−51.4%); swing accounts for −€2,447, long-term for −€317. For all ten decisions "strategiezuordnung" is met, "vorhandene_analyse" is not: the analyses were made only after the purchases. The pattern "decisions without a prior analysis" is therefore recurring.

## How it works with other functions

- Basis: [Transactions](transactions.md) and [Import](import.md).
- Analyses and theses: [Intelligence](intelligence.md).
- Strategy assignment: [Portfolio](portfolio.md); frame: [Depot strategy](depot-strategy.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| Currency effect "nicht verfügbar" | price series or ECB rate missing on the transaction date, or mixed booking currencies | expected; the other values remain valid |
| TWR missing | days without valuation | check the price history in [Master data](masterdata.md) |
| Decisions missing | transactions missing | add them in [Transactions](transactions.md) |
| Different values after a correction | recalculation | expected: the review computes from the corrected history |
