# VIPER-AI User Guide

VIPER-AI is a local tool for managing and analysing private securities portfolios. It values your positions, checks them against your investment strategy, simulates possible actions and records executed transactions. **VIPER-AI never places orders and is not connected to any broker.** Every action, proposal and simulation is decision support; buying and selling happens only at your broker.

This guide describes every menu item: purpose, screen, operation, metrics, interpretation, examples, interplay and troubleshooting. It can be read without knowing the program code. All screenshots show fictional demo data (depots "Vorsorge" (retirement) and "Wachstum" (growth), invented securities with placeholder ISINs `XA…`).

The user interface is German by default and can be switched to English under Settings → **Sprache / Language** (see [Settings](settings.md)). This guide quotes each German label in **bold** and gives its meaning, for example **Neu berechnen** (recalculate); with the English interface the screen shows that meaning as the label.

## Contents

1. [Getting started](getting-started.md)
2. [Dashboard](dashboard.md)
3. [Portfolio and position](portfolio.md)
4. [Transactions](transactions.md)
5. [Capital](capital.md)
6. [Depot strategy](depot-strategy.md)
7. [Planner / actions](planner.md)
8. [Watchlist](watchlist.md)
9. [Master data](masterdata.md)
10. [Sectors](sectors.md)
11. [Intelligence and analysis](intelligence.md)
12. [Decision support](decision-support.md)
13. [Portfolio construction](construction.md)
14. [Monitoring](monitoring.md)
15. [Risk & Scenarios](risk-scenarios.md)
16. [Investment review](review.md)
17. [Benchmarking](benchmark.md)
18. [Tasks](tasks.md)
19. [Import](import.md)
20. [Chat](chat.md)
21. [Settings](settings.md)
22. [Glossary](glossary.md)
23. [Troubleshooting](troubleshooting.md)

## Using this guide

- **In the application:** The menu item **Handbuch** (user guide) opens this table of contents. The **?** button at the top right opens the chapter of the page you are on.
- **Language:** DE / EN at the top right of the guide page switches between German and English; the browser remembers the choice.
- **Search:** The search box searches all chapters of the selected language and jumps to the matching section.
- **Printing:** The browser's print view hides navigation and the table of contents.
- **Offline:** The guide is part of the installation and served locally; nothing is loaded from the internet.

![The user guide in VIPER-AI](../images/handbook.png)

1. Table of contents with all chapters
2. Search across all chapters
3. German / English switch
4. The open chapter

## The typical workflow

1. **Keep data current:** The [tasks](tasks.md) load prices, exchange rates and news daily and fundamental data weekly.
2. **Maintain transactions:** Import broker exports with [Import](import.md) or record single executions in [Transactions](transactions.md).
3. **Define the strategy:** Set goal, corridors and limits for each depot in [Depot strategy](depot-strategy.md).
4. **Check the situation:** [Dashboard](dashboard.md), [Portfolio](portfolio.md), [Sectors](sectors.md) and [Portfolio construction](construction.md) show status and deviations.
5. **Derive what to do:** The [planner](planner.md) simulates sells, partial sells and entries according to the strategy's rules.
6. **Go deeper on single securities:** [Intelligence](intelligence.md) analyses a security with the local language model; [Decision support](decision-support.md) compares several side by side.
7. **Monitor and learn:** [Monitoring](monitoring.md) shows what changed since the last analysis, the [review](review.md) how good earlier decisions were.

## Depot context

At the top right you choose the **Depot** (for example "Vorsorge", "Wachstum") or **Gesamt** (total). Almost every page calculates in this context:

- **One depot** shows only its positions, transactions, cash and its [depot strategy](depot-strategy.md).
- **Gesamt** combines all active depots. Identical securities are added up with quantity and cost, cash is summed, and the strategy composed from the depots applies.
- Global (the same for all depots) are the watchlist, market data, fundamentals, news and master data.

The choice applies to the current browser window and is sent with every request to VIPER-AI.
