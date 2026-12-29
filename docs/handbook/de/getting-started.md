# Erste Schritte

## Zweck und fachlicher Hintergrund

VIPER-AI läuft vollständig auf Ihrem Rechner. Ein kleiner Web-Server stellt die Oberfläche im Browser bereit (Adresse `http://127.0.0.1:8765/`), eine lokale SQLite-Datenbank speichert Depots, Transaktionen, Kurse und Analysen. Ein optionales Sprachmodell wird nur für [Chat](chat.md) und [Intelligence](intelligence.md) gebraucht: lokal Ollama oder Basalt, auf Wunsch OpenAI oder Anthropic ([Einstellungen](settings.md)). Mit einem lokalen Modell verlassen Ihre Daten den Rechner nicht; nur die Datenaufgaben rufen öffentliche Kurs-, Devisen-, Nachrichten- und Fundamentaldaten ab.

Grundsätze, die für das ganze Programm gelten:

- **Keine Orders.** VIPER-AI simuliert und dokumentiert. Gekauft und verkauft wird bei Ihrem Broker.
- **Nichts wird geschätzt, was fehlt.** Fehlt ein Kurs, ein Devisenkurs oder eine Kennzahl, zeigt VIPER-AI die Lücke („nicht verfügbar“, „nicht bewertet“) statt eines erfundenen Werts.
- **Schreiben nur nach Prüfung.** Jede schreibende Aktion (Transaktion, Strategie, Stammdaten, Import) zeigt zuerst ihre Auswirkung und speichert erst danach.
- **Basiswährung Euro.** Werte in Fremdwährung werden mit dem Referenzkurs der Europäischen Zentralbank (EZB) umgerechnet.

## Oberfläche

![Dashboard mit Kopfzeile und Navigation](../images/dashboard.png)

1. **Depot-Umschalter:** Depot oder Gesamt wählen; fast jede Seite rechnet in diesem Kontext.
2. **Hilfe (?)**: öffnet das Handbuchkapitel der aktuellen Seite.
3. **Neu berechnen:** lässt die Engine sofort neu rechnen (sonst gilt ein bis zu 60 Sekunden altes Ergebnis).
4. **Kennzahlen** der Seite.
5. **Depot- und Kapitalentwicklung** als Chart.
6. **Zeitraumwahl** (1M bis MAX).
7. **Allokation** nach Position, Strategie und Sektor.
8. **Statusanzeigen:** „Datenbank OK“ und „Ollama OK“; das Zahnrad öffnet die [Einstellungen](settings.md), **Stop** beendet VIPER-AI.

Links steht die Navigation mit allen Menüpunkten. **☰** klappt sie auf eine Symbolleiste ein; in schmalen Fenstern blendet ☰ sie ein und aus.

## Schritt für Schritt

### Installation unter Windows

1. Laden Sie `VIPER-AI-Setup-v<Version>.exe` und `SHA256SUMS.txt` von der Release-Seite des Projekts.
2. Starten Sie das Setup und wählen Sie den Installationsordner (Standard `C:\tools\Viper-AI`). Administratorrechte und eine eigene Python-Installation sind nicht nötig.
3. Optional: Autostart bei der Anmeldung und Desktop-Verknüpfung aktivieren.
4. Starten Sie **VIPER-AI** aus dem Startmenü. Der Browser öffnet die Oberfläche; sonst rufen Sie `http://127.0.0.1:8765/` auf.

Ein Update installieren Sie, indem Sie das neue Setup in denselben Ordner ausführen. Das Setup beendet die laufende Instanz, sichert Datenbank und Aufgabenkonfiguration und ersetzt nur die Programmdateien. Ihre Daten bleiben erhalten.

### Erster Start mit eigenen Daten

1. **Datenbank:** Eine vorhandene VIPER-Datenbank weiterverwenden oder eine leere anlegen: `viper-ai run Initialize-TradingDatabase.py`.
2. **Depots anlegen:** In den [Einstellungen](settings.md) unter „Depots“ (zum Beispiel ein Depot je Person oder je Zweck).
3. **Transaktionen übernehmen:** Den Broker-Export über den [Import](import.md) einlesen oder einzelne Ausführungen in [Transaktionen](transactions.md) erfassen.
4. **Cash eintragen:** Den aktuellen Kontostand je Depot einmalig erfassen, zum Beispiel für Depot 2 zum 01.12.2026:
   `viper-ai run Manage-TradingCapitalState.py set --portfolio-id 2 --as-of 2026-12-01 --currency EUR --cash-available 9200 --source Kontoauszug --write`.
   Danach führt jede manuelle Transaktion mit „Cash des Depots entsprechend anpassen“ den Stand fort ([Transaktionen](transactions.md)).
5. **Strategie festlegen:** In der [Depotstrategie](depot-strategy.md) Ziel, Horizont, Korridore und Grenzen je Depot speichern.
6. **Datenaufgaben einrichten:** Auf der Seite [Aufgaben](tasks.md) „Deployen“ wählen, damit Kurse, Devisenkurse, Nachrichten und Fundamentaldaten regelmäßig geladen werden.
7. **Optional Ollama:** Für Chat und Intelligence Ollama installieren, ein Modell laden und es in den [Einstellungen](settings.md) wählen.

### Aktualisierung auf Version 1.8.0

Die Depotstrategie braucht eine neue Tabelle. Führen Sie nach dem Update einmalig aus (erst Probelauf, dann schreiben):

```
C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe run Migrate-TradingDepotStrategy.py
C:\tools\Viper-AI\.venv\Scripts\viper-ai.exe run Migrate-TradingDepotStrategy.py --write
```

Die Migration legt nur die leere Tabelle `depot_strategy` an; bestehende Daten werden nicht verändert. Ohne sie zeigt die Seite Depotstrategie die Standardwerte und speichert nichts.

### Beenden

**Stop** oben rechts (nach Bestätigung) oder `viper-ai stop` beendet den Web-Server. Geplante Datenaufgaben sind eigene Prozesse der Windows-Aufgabenplanung und laufen unabhängig weiter.

## Kennzahlen, Berechnung und Datenquellen

| Datenart | Quelle | Aktualisierung |
|---|---|---|
| Tageskurse | Yahoo Finance | täglich 17:15 (Aufgabe Marktdaten) |
| Devisenkurse | EZB-Referenzkurse | täglich 17:20 |
| Nachrichten und Termine | Nachrichtenquellen der Aufgabe Events/News | täglich 17:25 |
| Fundamentaldaten und Bewertung | SEC EDGAR, Investor-Relations-Berichte, eigene Berechnung | sonntags 10:00 |
| ETF-Zusammensetzung | Anbieterdaten | sonntags 11:00 |
| Transaktionen, Cash, Strategie | Ihre Eingaben und Importe | bei Bedarf |

Kopfzeile jeder Seite: Bewertungsdatum, Stand der Marktdaten, Währung und ein Tooltip „Berechnungsbasis“ mit den Regeln.

## Ergebnisse richtig lesen

- **Grüne Statusanzeigen** bedeuten: Datenbank erreichbar, Sprachmodell erreichbar und Modell vorhanden. Die Anzeige trägt den Namen des gewählten Anbieters (Ollama, Basalt, OpenAI, Anthropic). Gelb „Modell fehlt“ heißt: der Anbieter läuft, das gewählte Modell ist nicht installiert.
- **Ist das Sprachmodell nicht erreichbar**, betrifft das nur Chat und Analysen. Dashboard, Portfolio, Planner und alle Berechnungen arbeiten weiter.
- **Begriffe wie SELL, TRIM oder BUY** sind Aktionen der Engine: Vorschläge einer Simulation, keine Aufträge (siehe [Glossar](glossary.md)).

## Beispiel

Sie verwalten zwei Depots: „Vorsorge“ für die langfristige Altersvorsorge und „Wachstum“ für chancenorientierte Anlagen mit Swing-Anteil. Sie importieren beide Broker-Exporte jeweils in ihr Zieldepot, tragen für Vorsorge eine Cash-Reserve von 5.000 € und für Wachstum 3.000 € ein und legen die Korridore fest. Ab dann zeigt der Umschalter „Gesamt“ das ganze Vermögen, „Vorsorge“ und „Wachstum“ jeweils nur das eine Depot mit seiner eigenen Strategie.

## Zusammenspiel mit anderen Funktionen

Die [Aufgaben](tasks.md) liefern die Daten, [Import](import.md) und [Transaktionen](transactions.md) die Bestände, die [Depotstrategie](depot-strategy.md) den Maßstab. Alle Analyseseiten lesen diese gemeinsame Grundlage; es gibt keine zweite Rechenlogik.

## Grenzen, typische Fehler und Lösungen

| Problem | Ursache | Lösung |
|---|---|---|
| Browser zeigt „Seite nicht erreichbar“ | Server läuft nicht | VIPER-AI aus dem Startmenü starten |
| „Datenbank Fehler“ | Pfad falsch oder Datei gesperrt | In den [Einstellungen](settings.md) den Datenbankpfad prüfen |
| „Ollama Fehler“ (bzw. „Basalt Fehler“ …) | Modellserver nicht gestartet oder API-Schlüssel fehlt | Server starten bzw. Schlüssel setzen ([Einstellungen](settings.md)); Chat und Analysen funktionieren erst danach |
| Werte fehlen („nicht verfügbar“) | Kurse oder Devisenkurse veraltet | Aufgaben Marktdaten und FX-Kurse prüfen ([Aufgaben](tasks.md)) |
| Seite Depotstrategie speichert nicht | Migration fehlt | `Migrate-TradingDepotStrategy.py --write` ausführen (siehe oben) |

Weitere Fälle: [Fehlerbehebung](troubleshooting.md).
