# Glossar

| Begriff | Bedeutung |
|---|---|
| **ADD** | Nachkauf einer Swing-Position, höchstens 25 % der ursprünglichen Stückzahl, standardmäßig einmal je Kampagne |
| **Aktion der Engine** | Ergebnis fester Regeln für eine Position: SELL, TRIM, ADD, BUY, HOLD, WATCH. Eine Simulation, keine Order |
| **Anteil (Gewicht)** | Marktwert einer Position geteilt durch den investierten Wert des Depots, ohne Cash |
| **BUY** | Kauf; bei Kandidaten erst nach PROMOTE und ENTRY_READY |
| **Cash-Reserve** | Teil des Cash, den der Planner nie investiert; je Depot in der [Depotstrategie](depot-strategy.md) |
| **Depot** | Ein Bestand mit eigenen Transaktionen, eigenem Cash und eigener Strategie, zum Beispiel je Person oder Zweck |
| **Depotstrategie** | Ziel, Horizont, Grundsätze, Korridore, Reserve, Grenzen und Swing-Regeln eines Depots |
| **Durchschnittskostenverfahren** | Einstand = Summe der Kaufbeträge inklusive Kosten; ein Verkauf mindert den Einstand um Stück × Durchschnittspreis. Broker rechnen steuerlich meist nach FIFO, daher können realisierte Ergebnisse abweichen |
| **Effective Exposure** | Gewicht einer Firma direkt plus ihr Anteil in gehaltenen ETFs (plus andere Aktiengattungen desselben Emittenten) |
| **Einstand (Kostenbasis)** | Anschaffungskosten der gehaltenen Stücke inklusive Gebühren |
| **Entry-Score** | Momentum-Score × Datenqualität; Reihenfolge der Einstiegsplanung |
| **EZB-Kurs** | Referenzkurs der Europäischen Zentralbank für die Umrechnung in Euro; höchstens 5 Tage alt |
| **Externe Finanzierung** | Planungsschalter: Käufe über das Cash hinaus dürfen geplant werden. Bucht nichts |
| **Gesamt** | Zusammenfassung aller aktiven Depots mit zusammengesetzter Strategie |
| **HOLD** | halten |
| **Korrelationscluster** | Positionen, deren Tagesrenditen mit mindestens der Korrelationsschwelle (Standard 0,70) gleichlaufen; gemeinsam begrenzt wie ein Sektor |
| **Korridor (Zielband)** | Mindest- und Höchstanteil für Long-Term bzw. Swing |
| **KapESt, Soli, KiSt** | Kapitalertragsteuer (25 %), Solidaritätszuschlag (5,5 % davon) und Kirchensteuer |
| **Long-Term** | langfristige Anlage ohne Gewinnziele und Stop-Loss der Engine |
| **Look-through** | Aufschlüsselung eines ETFs nach seinen Sektoren und Firmen |
| **Momentum-Score** | technischer Score aus Trend, Performance, RSI und Drawdown; ab 20 gilt ein Swing-Einstieg als ausgelöst |
| **Order** | Kauf- oder Verkaufsauftrag beim Broker. VIPER-AI erteilt keine Orders |
| **PROMOTE** | Watchlist-Wert ist für einen Swing-Einstieg freigegeben; noch kein Kauf |
| **Quellensteuer** | im Ausland einbehaltene Steuer, zum Beispiel auf US-Dividenden |
| **Realisiertes Ergebnis** | Verkaufserlös minus Gebühren minus anteiliger Einstand, vor Steuern |
| **SELL** | vollständiger Verkauf (Stop-Loss, Trendbruch, Höchsthaltedauer) |
| **SMA50 / SMA200** | gleitender Durchschnitt der letzten 50 bzw. 200 Schlusskurse |
| **Stop-Loss** | Verlust gegenüber dem Einstand (Standard 15 %), ab dem die Engine bei Swing-Positionen den Verkauf vorschlägt |
| **Swing** | zeitlich begrenzte Position (bis 6 Monate) mit Gewinnzielen, Nachkauf und Stop-Loss |
| **Swing-Kampagne** | Bezugsrahmen einer Swing-Position: Eröffnung, ursprüngliche Stückzahl, Nachkäufe, Teilverkäufe |
| **These / Gegenthese** | Argumente für und gegen ein Investment mit Belegen ([Intelligence](intelligence.md)) |
| **TP1 / TP2** | Gewinnziele 1 und 2 (Standard 20 % und 25 %): Teilverkauf von 25 % bzw. bis 75 % der ursprünglichen Stückzahl |
| **TRIM** | Teilverkauf |
| **TWR (zeitgewichtete Rendite)** | Rendite ohne den Einfluss von Ein- und Auszahlungen |
| **Unrealisiertes Ergebnis** | Marktwert minus Einstand |
| **WATCH** | beobachten |
