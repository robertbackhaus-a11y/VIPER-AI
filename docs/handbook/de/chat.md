# Chat

## Zweck und fachlicher Hintergrund

Im **Chat** stellen Sie Fragen in eigenen Worten, zum Beispiel „Welche Positionen im Depot Wachstum liegen außerhalb der Strategie?“ oder „Warum schlägt der Planner bei KBM einen Verkauf vor?“. Das Sprachmodell (lokal Ollama oder Basalt, auf Wunsch OpenAI oder Anthropic, siehe [Einstellungen](settings.md)) beantwortet sie mit denselben lesenden Werkzeugen, die VIPER-AI auch externen Assistenten über die MCP-Schnittstelle anbietet: Portfolio, Orchestrator und Planner, Watchlist, Sektoren, Fundamentaldaten, Analysen, Depotstrategie und weitere. Der Chat kann **nichts schreiben**: keine Transaktion, keine Strategie, keine Order.

Die [Depotstrategie](depot-strategy.md) des gewählten Depots ist Teil des Kontexts; mit dem Werkzeug `get_depot_strategy` ruft das Modell Ziel, Horizont, Grundsätze, Korridore und Grenzen jedes Depots ab.

## Oberfläche

![Chat](../images/chat.png)

1. **Chat** mit Eingabefeld und Verlauf
2. **Senden**
3. **Stopp**: bricht die laufende Antwort ab
4. **Neuer Chat**: leert den Verlauf

Die Antwort zeigt getrennt den Antworttext, die Werkzeugaufrufe mit Ergebnis, optional das „Thinking“ des Modells und Fehler.

## Schritt für Schritt

1. Depot wählen, auf das sich die Frage bezieht.
2. Frage eingeben, **Senden**.
3. Die Werkzeugaufrufe zeigen, welche Daten das Modell gelesen hat. Prüfen Sie wichtige Zahlen auf der jeweiligen Seite nach.
4. Für ein neues Thema **Neuer Chat**.

## Kennzahlen, Berechnung und Datenquellen

Der Chat berechnet nichts selbst. Jede Zahl stammt aus einem Werkzeug; ein Werkzeugergebnis ist auf 40.000 Zeichen begrenzt. Das „Thinking“ schalten Sie in den [Einstellungen](settings.md) ein.

## Ergebnisse richtig lesen

- **Werkzeugergebnis vor Modelltext:** Weicht die Formulierung des Modells von einem Werkzeugergebnis ab, gilt das Werkzeugergebnis.
- **Der Chat plant standardmäßig nur mit vorhandenem Cash**, auch wenn die Depotstrategie externe Finanzierung erlaubt; Sie können in der Frage ausdrücklich danach fragen.
- **Keine Order:** Formulierungen wie „verkaufe KBM“ führen zu keiner Aktion.

## Beispiel

Frage im Depot Wachstum: „Liegt das Depot innerhalb seiner Strategie?“ Das Modell ruft `get_depot_strategy` auf; eine sachlich richtige Antwort nennt: Swing-Anteil 68,5 % über dem Korridor 20–40 %, Long-Term 31,5 % unter 60–80 %, Semiconductors 53,6 % über der Sektorgrenze 30 %, Voltchip über der Einzelwertgrenze 30 %.

## Zusammenspiel mit anderen Funktionen

Der Chat liest dieselben Daten wie [Planner](planner.md), [Portfolio](portfolio.md), [Sektoren](sectors.md), [Intelligence](intelligence.md) und [Depotstrategie](depot-strategy.md). Für eine gespeicherte, belegte Einschätzung eines Werts ist [Intelligence](intelligence.md) besser geeignet.

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Keine Antwort, „Ollama Fehler“ | Ollama nicht erreichbar oder Modell fehlt | Ollama starten; Modell in den [Einstellungen](settings.md) wählen |
| Antwort bricht ab | Zeitlimit oder Stopp | Frage enger stellen |
| Falsche Zahl in der Antwort | Modell hat ein Ergebnis falsch wiedergegeben | Werkzeugergebnis prüfen; auf der Fachseite nachsehen |
