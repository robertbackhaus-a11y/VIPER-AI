# Fehlerbehebung

Dieses Kapitel sammelt die häufigsten Probleme über alle Seiten. Die Kapitel der einzelnen Seiten enthalten zusätzlich ihre eigenen Fälle.

## VIPER-AI startet nicht oder ist nicht erreichbar

| Symptom | Lösung |
|---|---|
| `http://127.0.0.1:8765/` lädt nicht | VIPER-AI aus dem Startmenü starten; läuft es bereits, öffnet der Start nur den Browser |
| Port belegt | Eine andere Anwendung nutzt 8765; VIPER-AI mit `viper-ai-web --port 8766` starten |
| Nach einem Update fehlt die Seite Depotstrategie oder speichert nicht | `viper-ai run Migrate-TradingDepotStrategy.py --write` ([Erste Schritte](getting-started.md)) |
| Setup bricht mit „läuft noch“ ab | VIPER-AI mit **Stop** beenden, Setup erneut starten |

## Werte fehlen oder sind veraltet

| Symptom | Ursache | Lösung |
|---|---|---|
| Depotwert fehlt, „nicht bewertet“ | Ein Kurs oder EZB-Kurs fehlt bzw. ist älter als 5 Tage | [Aufgaben](tasks.md): Marktdaten und FX-Kurse jetzt ausführen; Yahoo-Symbol in den [Stammdaten](masterdata.md) prüfen |
| Rendite „nicht berechenbar“ | Tage ohne vollständige Bewertung im Zeitraum | Kurshistorie neu abrufen; kürzeren Zeitraum wählen |
| Fundamentaldaten „unavailable“ | SEC-CIK fehlt, Bericht nicht gefunden | [Stammdaten](masterdata.md): Vorschläge holen; Fundamentaldaten-Aufgabe |
| „Effective Exposure nicht beurteilt“ | ETF-Holdings fehlen oder sind älter als 120 Tage | Aufgabe ETF-Daten; erwartet bei ETFs ohne veröffentlichte Holdings |
| „Sektor unbekannt (n)“ | Wertpapiere ohne Sektor-Gruppe | Sektor in [Stammdaten](masterdata.md) oder [Watchlist](watchlist.md) setzen |

## Bestände, Einstände, Ergebnisse

| Symptom | Ursache | Lösung |
|---|---|---|
| Stückzahl stimmt nicht | Fehlende, doppelte oder falsch zugeordnete Transaktion | [Transaktionen](transactions.md) nach Wertpapier filtern und korrigieren |
| Realisiertes Ergebnis weicht vom Broker ab | Durchschnittskosten statt FIFO | Erwartet, siehe [Glossar](glossary.md) |
| Cash veraltet | Kein neuer Stand erfasst | Bei manuellen Buchungen „Cash anpassen“ nutzen; Cash-Stand mit `Manage-TradingCapitalState.py` setzen |
| Verkauf wird abgelehnt („im Depot lagen aber nur …“) | Bestand würde an einem Tag negativ | Datum, Depot und Stückzahl prüfen; fehlenden Kauf zuerst erfassen |

## Engine und Planner

| Symptom | Ursache | Lösung |
|---|---|---|
| Kein Einstieg geplant | Swing-Höchstwert, Reserve, Grenze oder Score unter 20 | Begrenzung im [Dashboard](dashboard.md) und Plan-Block im [Planner](planner.md) lesen |
| Swing-Position ohne Stop/TP | Keine offene Swing-Kampagne | Strategie im [Portfolio](portfolio.md) erneut auf Swing setzen |
| „Mixed“ in Gesamt | Unterschiedliche Strategie je Depot | Erwartet; ein einzelnes Depot wählen |
| Grenzen anders als erwartet | Depotstrategie oder Gesamt zusammengesetzt | [Depotstrategie](depot-strategy.md) prüfen |

## Chat und Analysen

| Symptom | Lösung |
|---|---|
| „Ollama Fehler“ (bzw. Basalt, OpenAI, Anthropic) | Modellserver starten bzw. API-Schlüssel setzen ([Einstellungen](settings.md)) |
| „Modell fehlt“ | In den [Einstellungen](settings.md) ein installiertes Modell wählen |
| Timeout nach 300 s | Kleineres Modell wählen oder Analyse fortsetzen |

## Daten schützen

- Vor jedem Import und jedem Setup-Update wird die Datenbank gesichert.
- Eine zweite Installation (zum Beispiel zum Testen) liest über die gemeinsame Einstellungsdatei dieselbe Datenbank. Starten Sie sie mit eigener Datenbank, zum Beispiel `viper-ai-web --db C:\Test\trading.db --port 8766`.
- Die Datenbank liegt im Datenordner der Installation (`viper-ai paths` zeigt den Pfad). Sichern Sie diesen Ordner regelmäßig.
