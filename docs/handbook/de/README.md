# VIPER-AI Handbuch

VIPER-AI ist ein lokales Werkzeug für die Verwaltung und Analyse privater Wertpapierdepots. Es bewertet Ihre Positionen, prüft sie gegen Ihre Anlagestrategie, simuliert Handlungsoptionen und dokumentiert ausgeführte Transaktionen. **VIPER-AI erteilt keine Orders und ist mit keinem Broker verbunden.** Jede Aktion, jeder Vorschlag und jede Simulation ist eine Entscheidungshilfe; gekauft und verkauft wird ausschließlich bei Ihrem Broker.

Dieses Handbuch beschreibt jeden Menüpunkt mit Zweck, Oberfläche, Bedienung, Kennzahlen, Interpretation, Beispielen, Zusammenspiel und Fehlerbehebung. Sie können es ohne Kenntnis des Programmcodes lesen. Alle Abbildungen zeigen erfundene Demodaten (Depots „Vorsorge“ und „Wachstum“, fiktive Wertpapiere mit Platzhalter-ISINs `XA…`).

## Inhalt

1. [Erste Schritte](getting-started.md)
2. [Dashboard](dashboard.md)
3. [Portfolio und Position](portfolio.md)
4. [Transaktionen](transactions.md)
5. [Depotstrategie](depot-strategy.md)
6. [Planner / Aktionen](planner.md)
7. [Watchlist](watchlist.md)
8. [Stammdaten](masterdata.md)
9. [Sektoren](sectors.md)
10. [Intelligence und Analyse](intelligence.md)
11. [Entscheidungsunterstützung](decision-support.md)
12. [Portfolio-Konstruktion](construction.md)
13. [Monitoring](monitoring.md)
14. [Risiko & Szenarien](risk-scenarios.md)
15. [Investment-Review](review.md)
16. [Aufgaben](tasks.md)
17. [Import](import.md)
18. [Chat](chat.md)
19. [Einstellungen](settings.md)
20. [Glossar](glossary.md)
21. [Fehlerbehebung](troubleshooting.md)

## So arbeiten Sie mit dem Handbuch

- **Im Programm:** Der Menüpunkt **Handbuch** öffnet dieses Inhaltsverzeichnis. Der Button **?** oben rechts öffnet direkt das Kapitel der Seite, auf der Sie gerade sind.
- **Sprache:** Mit DE / EN rechts oben auf der Handbuchseite wechseln Sie zwischen Deutsch und Englisch; die Wahl merkt sich der Browser.
- **Suche:** Das Suchfeld durchsucht alle Kapitel der gewählten Sprache und springt zum passenden Abschnitt.
- **Drucken:** Die Druckansicht des Browsers blendet Navigation und Inhaltsverzeichnis aus.
- **Offline:** Das Handbuch ist Teil der Installation und wird lokal ausgeliefert; es lädt nichts aus dem Internet.

![Das Handbuch in VIPER-AI](../images/handbook.png)

1. Inhaltsverzeichnis mit allen Kapiteln
2. Suche über alle Kapitel
3. Umschalter Deutsch / Englisch
4. Das geöffnete Kapitel

## Der typische Arbeitsablauf

1. **Daten aktuell halten:** Die [Aufgaben](tasks.md) laden täglich Kurse, Devisenkurse, Nachrichten und wöchentlich Fundamentaldaten.
2. **Transaktionen pflegen:** Broker-Exporte über den [Import](import.md) übernehmen oder einzelne Ausführungen in [Transaktionen](transactions.md) erfassen.
3. **Strategie festlegen:** Für jedes Depot in der [Depotstrategie](depot-strategy.md) Ziel, Korridore und Grenzen bestimmen.
4. **Lage prüfen:** [Dashboard](dashboard.md), [Portfolio](portfolio.md), [Sektoren](sectors.md) und [Portfolio-Konstruktion](construction.md) zeigen Stand und Abweichungen.
5. **Handlungsbedarf ableiten:** Der [Planner](planner.md) simuliert Verkäufe, Teilverkäufe und Einstiege nach den Regeln der Strategie.
6. **Einzelwerte vertiefen:** [Intelligence](intelligence.md) analysiert einen Wert mit dem lokalen Sprachmodell; die [Entscheidungsunterstützung](decision-support.md) vergleicht mehrere Werte nebeneinander.
7. **Beobachten und lernen:** [Monitoring](monitoring.md) zeigt, was sich seit der letzten Analyse geändert hat, der [Review](review.md), wie gut frühere Entscheidungen waren.

## Depot-Kontext

Oben rechts wählen Sie das **Depot** (zum Beispiel „Vorsorge“, „Wachstum“) oder **Gesamt**. Fast jede Seite rechnet in diesem Kontext:

- **Ein Depot** zeigt nur dessen Positionen, Transaktionen, Cash und dessen [Depotstrategie](depot-strategy.md).
- **Gesamt** fasst alle aktiven Depots zusammen. Gleiche Wertpapiere werden mit Stückzahl und Einstand addiert, Cash wird summiert, und es gilt die aus den Depots zusammengesetzte Strategie.
- Global (für alle Depots gleich) sind Watchlist, Marktdaten, Fundamentaldaten, Nachrichten und Stammdaten.

Die Wahl gilt für das aktuelle Browserfenster und wird mit jeder Anfrage an VIPER-AI übermittelt.
