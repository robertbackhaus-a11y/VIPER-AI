# Einstellungen

## Zweck und fachlicher Hintergrund

Die Seite **Einstellungen und Diagnose** (Zahnrad oben rechts) zeigt, womit VIPER-AI gerade arbeitet (Pfade, Datenbank, Ollama), ändert die wenigen Einstellungen der Oberfläche und verwaltet die **Depots**.

## Oberfläche

![Einstellungen](../images/settings.png)

1. **Diagnose**: Datenbank und Status, Log-Ordner, Task-Definitionen, Einstellungsdatei, Engine-Ordner, Ollama-URL, Modell, Erreichbarkeit, Version
2. **Einstellungen**: Sprache (Deutsch oder English), KI-Anbieter (Ollama, Basalt, OpenAI, Anthropic), URL und Modell je Anbieter (Auswahl aus den Modellen des aktiven Anbieters), Datenbank, Aktualisierung (Sekunden), Thinking im Chat
3. **Depots**: Name, Transaktionen, Positionen, Status; Umbenennen, Deaktivieren/Aktivieren, Löschen; neues Depot anlegen
4. **Tool-Klassifikation**: welche Werkzeuge lesend sind und welche Aktionen die Oberfläche ausführen darf

## Schritt für Schritt

### Sprache wählen

1. Unter **Sprache / Language** Deutsch oder English wählen.
2. **Speichern.** Die Seite lädt neu und zeigt Menüs, Tabellen, Meldungen, Zahlen und Datumsangaben in der gewählten Sprache (Deutsch: 1.234,56 € und 29.12.2026, English: 1,234.56 € and 29 Dec 2026). Das Handbuch öffnet sich in derselben Sprache.
3. Chat und Intelligence antworten in der gewählten Sprache. Gespeicherte Analysen und Chatverläufe bleiben in der Sprache, in der sie entstanden sind.

Eingaben folgen der Sprache: Deutsch mit Dezimalkomma (ein Punkt wird ebenfalls angenommen), English mit Dezimalpunkt und optionalem Tausender-Komma. Importdateien behalten ihr eigenes, je Spalte gewähltes Zahlenformat. Die Kommandozeile, die Logs der geplanten Aufgaben und der MCP-Server für externe Clients bleiben deutsch.

### Ollama-Modell wählen

1. Ollama starten.
2. Unter **Ollama-Modell** eines der installierten Modelle wählen (ein nicht installiertes ist markiert).
3. **Speichern.** Der Status oben rechts wird grün.

### KI-Anbieter wählen

Chat und Intelligence verwenden den Anbieter unter **KI-Anbieter**:

| Anbieter | Läuft | Voreinstellung | API-Schlüssel |
| --- | --- | --- | --- |
| Ollama | lokal | `http://127.0.0.1:11434` | keiner |
| Basalt | lokal ([Basalt](https://github.com/jesdga95/basalt), OpenAI-kompatible Schnittstelle) | `http://127.0.0.1:8080/v1`, Modell `qwen4` (Alias aus `basalt_config.json`) | nur wenn der Server mit `--api-key` läuft: `BASALT_API_KEY` |
| OpenAI | Cloud | `https://api.openai.com/v1`, Modell `gpt-6.2-sol` | `OPENAI_API_KEY` |
| Anthropic | Cloud | Modell `claude-opus-5-6` | `ANTHROPIC_API_KEY` |

1. Anbieter wählen, URL und Modell prüfen, **Speichern**.
2. API-Schlüssel im Anbieterbereich hinterlegen, ändern oder entfernen. Der Schlüssel wird außerhalb von `settings.json` gespeichert (eigene Datei im Einstellungsordner). Alternativ weiterhin als Umgebungsvariable des Benutzers setzen (Windows: `setx OPENAI_API_KEY "…"`) und VIPER-AI neu starten; ein Schlüssel aus der Umgebungsvariable wird bevorzugt verwendet.
3. Über den Button **Verbindung testen** wird Authentifizierung, Endpunkt und Modellauswahl getrennt geprüft; die Meldung nennt den fehlgeschlagenen Schritt statt eines pauschalen Providerfehlers.
4. Die Seite öffnet sofort, auch wenn der Anbieter nicht erreichbar ist. Die Modellliste des im Formular gewählten Anbieters wird danach separat geladen und im Anbieterbereich angezeigt; beim Wechsel des Anbieters wird sie neu geladen und das Modellfeld wird zur Auswahl. Die Diagnose ergänzt sich ebenfalls nachträglich.

Bei OpenAI und Anthropic gehen die Fragen des Chats, die Ergebnisse der lesenden Werkzeuge und der Analysekontext an den Cloud-Anbieter. Mit Ollama und Basalt bleibt alles auf dem Rechner.

### Depot anlegen, umbenennen, deaktivieren

1. Unter **Depots** einen Namen eingeben, **Depot anlegen**.
2. **Umbenennen** ändert den Namen.
3. **Deaktivieren** blendet ein Depot aus Gesamt und dem Umschalter aus; die Daten bleiben.
4. **Löschen** geht nur ohne Transaktionen; das Standard-Depot bleibt immer erhalten.
5. Danach in der [Depotstrategie](depot-strategy.md) die Strategie des neuen Depots festlegen.

## Kennzahlen, Berechnung und Datenquellen

Die Einstellungen liegen in `settings.json` im Einstellungsordner (Windows `%LOCALAPPDATA%\VIPER-AI`). Ohne Datenbankeinstellung gilt `<Installationsordner>\data\trading.db`. **Aktualisierung (Sekunden)** stammt aus der früheren Desktop-Oberfläche und wird gespeichert, aber von der Weboberfläche nicht verwendet: Sie lädt die Daten beim Öffnen einer Seite und mit „Neu berechnen“.

## Ergebnisse richtig lesen

- **Datenbank-Status OK**: Datei vorhanden, lesbar, Schema passend.
- **<Anbieter> erreichbar: Ja, gewähltes Modell vorhanden: Ja**: Chat und Analysen sind bereit.
- **Gesamt** fasst alle aktiven Depots zusammen; deaktivierte zählen nicht.

## Beispiel

Für eine zweite Person legen Sie das Depot „Charlotte“ an, importieren deren Broker-Export mit Zieldepot „Charlotte“ und hinterlegen in der Depotstrategie ein eigenes Anlageziel. Der Umschalter zeigt dann „Robert“, „Charlotte“ und „Gesamt“.

## Zusammenspiel mit anderen Funktionen

- Depots: Grundlage des Depot-Umschalters auf jeder Seite und der [Depotstrategie](depot-strategy.md).
- Ollama: [Chat](chat.md), [Intelligence](intelligence.md).
- Datenbankpfad: alle Seiten.

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Modellliste leer | Ollama nicht erreichbar | Ollama starten, URL prüfen (Standard `http://127.0.0.1:11434`) |
| Datenbank-Status Fehler | Pfad falsch | Pfad korrigieren, speichern, Seite neu laden |
| Depot lässt sich nicht löschen | Es hat Transaktionen oder ist das Standard-Depot | Deaktivieren statt löschen |

Achtung: Die Einstellungsdatei gilt für alle VIPER-AI-Installationen desselben Windows-Benutzers. Eine Test- oder Zweitinstallation liest daher dieselbe Datenbank, wenn sie nicht mit eigener Datenbank (`--db`) gestartet wird.
