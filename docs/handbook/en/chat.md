# Chat

## Purpose and background

In the **chat** you ask questions in your own words, for example "Which positions in depot Wachstum are outside the strategy?" or "Why does the planner propose selling KBM?". The language model (local Ollama or Basalt, optionally OpenAI or Anthropic, see [Settings](settings.md)) answers them with the same read-only tools that VIPER-AI also offers external assistants through the MCP interface: portfolio, orchestrator and planner, watchlist, sectors, fundamentals, analyses, depot strategy and more. The chat **cannot write anything**: no transaction, no strategy, no order.

The [depot strategy](depot-strategy.md) of the selected depot is part of the context; with the tool `get_depot_strategy` the model retrieves goal, horizon, principles, corridors and limits of each depot.

## The screen

![Chat](../images/chat.png)

1. **Chat** with input field and history
2. **Senden** (send)
3. **Stopp** (stop): cancels the running answer
4. **Neuer Chat** (new chat): clears the history

The answer shows the answer text, the tool calls with their results, optionally the model's "thinking", and errors separately.

## Step by step

1. Choose the depot the question refers to.
2. Enter the question, **Senden**.
3. The tool calls show which data the model read. Verify important figures on the respective page.
4. For a new topic, **Neuer Chat**.

## Metrics, calculation and data sources

The chat calculates nothing itself. Every figure comes from a tool; a tool result is limited to 40,000 characters. You turn on "thinking" in [Settings](settings.md).

## Reading the results

- **Tool result before model text:** if the model's wording differs from a tool result, the tool result counts.
- **By default the chat plans only with available cash**, even if the depot strategy allows external funding; you can ask for it explicitly in the question.
- **No order:** phrases like "sell KBM" do not lead to any action.

## Example

Question in depot Wachstum: "Is the depot within its strategy?" The model calls `get_depot_strategy`; a factually correct answer names: swing share 68.5% above the 20–40% corridor, long-term 31.5% below 60–80%, Semiconductors 53.6% above the 30% sector limit, Voltchip above the 30% single-security limit.

## How it works with other functions

The chat reads the same data as [Planner](planner.md), [Portfolio](portfolio.md), [Sectors](sectors.md), [Intelligence](intelligence.md) and [Depot strategy](depot-strategy.md). For a stored, evidence-based assessment of a security, [Intelligence](intelligence.md) is better suited.

## Limitations, common errors and fixes

| Observation | Cause | Fix |
|---|---|---|
| No answer, "Ollama Fehler" | Ollama not reachable or model missing | start Ollama; choose a model in [Settings](settings.md) |
| Answer stops | time limit or stop | ask a narrower question |
| Wrong figure in the answer | model misquoted a result | check the tool result; look it up on the page |
