# Intelligence and analysis

## Purpose and background

**Intelligence** builds a traceable **investment thesis** for a security: what speaks for it, what against it, what to do, how certain that is, and when it must be reassessed. The numbers come from the engine (prices, metrics, fundamentals, valuation, portfolio and risk context, news). The weighing is done by the local language model (Ollama) in fixed steps. Every statement must rest on evidence; an evidence check discards unsupported statements.

The yardstick of the weighing is the [depot strategy](depot-strategy.md) of the depot in whose context the analysis runs: goal, horizon, orientation, principles, corridors and limits. The same position can therefore be assessed differently in a retirement depot than in a growth depot.

A proposal is **not an order** and changes no engine action.

## The screen

![Intelligence](../images/intelligence.png)

1. **Analyse starten** (start analysis): choose a security (held ones are marked), optionally your own question
2. **Aktive Investmentthesen** (active theses): proposal, engine action, decision confidence, data date, valid until, state; **Neu bewerten** (reassess)
3. **Analysen und Prozesse** (analyses and processes): all analysis cases with depot, status, trigger, duration and proposal

Below are the **Letzte Ereignisse** (latest events) of the market intelligence report.

![Result of an analysis](../images/analysis.png)

1. **These** (thesis) with expandable evidence
2. **Gegenthese** (counter-thesis) with evidence
3. **Begründung des Vorschlags** (reasoning of the proposal) and triggers for a reassessment

The head of the analysis case shows proposal, engine action, decision confidence, data situation, validity and whether analysis and engine agree. Further down: news situation, assumptions, uncertainty, data gaps, company quality, valuation, portfolio fit, risk and portfolio context, evidence catalogue and the actual transactions since the analysis.

![Step log](../images/analysis-protocol.png)

1. **Schrittprotokoll** (step log): each step with start, end, duration and result or error (technical audit view)

## Step by step

1. Choose the depot at the top in whose context to analyse (Gesamt = entire wealth).
2. **Analyse starten**: choose a security, optionally phrase a question (default: "Wie ist die Investmentthese zu bewerten und was ist zu tun?" – how should the thesis be assessed and what should be done?), start.
3. The analysis runs in the background: observe → analyse → thesis/counter-thesis → evidence check → risk → proposal → review. The step log shows the active step with running duration; **Analyse abbrechen** (cancel analysis) stops the running model call.
4. When finished, open the case: read head, thesis, counter-thesis, reasoning, data gaps.
5. For "Analyse weicht von der Engine ab" (analysis deviates from the engine) compare both reasonings.
6. **Neu bewerten** starts a new case that supersedes the old one; the old one stays in the history.
7. A cancelled case can be **resumed**.

## Metrics, calculation and data sources

| Field | Meaning |
|---|---|
| Vorschlag (proposal) | buy (BUY), top up (ADD), hold (HOLD), reduce (TRIM), sell (SELL), watch (WATCH) |
| Engine | action of the rule-based engine at the same time |
| Entscheidungskonfidenz (decision confidence) | low, medium, high: how clearly the evidence supports the proposal |
| Datenlage (data situation) | sufficient, limited, insufficient: completeness and freshness of the inputs |
| Datenstand (data date) | date of the latest market data used |
| Gültig bis (valid until) | date until which the thesis counts as current without new data |
| Neubewertung auslösen bei (reassess when) | concrete conditions (price levels, events, metric changes) |
| Belege (evidence) | each statement with its source: metric, fundamental value, news, portfolio context |

Inputs: technical metrics (SMA50/200, RSI 14, 60-day volatility, 52-week drawdown, momentum), fundamentals (growth, margins, debt, cash conversion), valuation (P/E, P/S, P/B, EV/EBITDA, FCF yield and history), portfolio context (weight, strategy, result, sector, effective exposure, correlation cluster, findings against the depot strategy), recent news, depot strategy.

## Reading the results

- **Thesis and counter-thesis** carry equal weight. A strong counter-thesis with medium confidence means the situation is open.
- **Deviation from the engine** is not an error. The engine applies fixed rules; the analysis additionally weighs fundamentals, valuation, news and strategy.
- **Data situation limited**: the warning gives short reasons; technical codes are expandable.
- **"Belegprüfung bestanden (Versuch n)"** (evidence check passed, attempt n): unsupported statements were discarded in the attempt before.
- **Thesis state "veraltet"** (stale): validity expired or new data; [Monitoring](monitoring.md) shows the reasons.

## Example

Analysis #3, Voltchip Semiconductor (VCHP), depot Wachstum: proposal **Reduzieren (TRIM)**, engine **Halten (HOLD)**, confidence medium, data sufficient, valid until 23 January 2027. The thesis rests on 31% revenue and earnings growth, a debt-free balance sheet and a P/E of 14.2. The counter-thesis names the overheating (19% above SMA50, RSI 65) and above all the depot weight of 53.6%. The reasoning refers to the single-security limit of 30% and the swing corridor of at most 40% of the Wachstum depot strategy. The engine sees no TRIM because profit target 1 (20% above cost) has not been reached; the analysis weights the concentration risk higher.

## How it works with other functions

- Yardstick: [Depot strategy](depot-strategy.md).
- Engine action: [Planner](planner.md).
- Changes since the analysis: [Monitoring](monitoring.md).
- Looking back at theses and decisions: [Review](review.md).
- Questions in your own words: [Chat](chat.md).

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| "Ollama Fehler", analysis does not start | Ollama not reachable | start Ollama, check the model in [Settings](settings.md) |
| "Ollama-Timeout nach 300 s" | model too large or computer busy | choose a smaller model, resume the case |
| Data insufficient | prices stale, fundamentals missing | check [Tasks](tasks.md) and [Master data](masterdata.md) |
| Evidence check failed repeatedly | the model does not stick to the evidence | reassess; consider a more capable model |

The language model can be wrong. Check the evidence; the analysis replaces neither your own decision nor investment advice.
