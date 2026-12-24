# Einstellungen

## Zweck und fachlicher Hintergrund

Die Seite **Einstellungen und Diagnose** (Zahnrad oben rechts) zeigt, womit VIPER-AI gerade arbeitet (Pfade, Datenbank, Ollama), ändert die wenigen Einstellungen der Oberfläche und verwaltet die **Depots**.

## Oberfläche

![Einstellungen](../images/settings.png)

1. **Diagnose**: Datenbank und Status, Log-Ordner, Task-Definitionen, Einstellungsdatei, Engine-Ordner, Ollama-URL, Modell, Erreichbarkeit, Version
2. **Einstellungen**: Ollama-URL, Ollama-Modell (Auswahl aus den installierten Modellen), Datenbank, Aktualisierung (Sekunden), Thinking im Chat
3. **Depots**: Name, Transaktionen, Positionen, Status; Umbenennen, Deaktivieren/Aktivieren, Löschen; neues Depot anlegen
4. **Tool-Klassifikation**: welche Werkzeuge lesend sind und welche Aktionen die Oberfläche ausführen darf

## Schritt für Schritt

### Ollama-Modell wählen

1. Ollama starten.
2. Unter **Ollama-Modell** eines der installierten Modelle wählen (ein nicht installiertes ist markiert).
3. **Speichern.** Der Status oben rechts wird grün.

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
- **Ollama erreichbar: Ja, gewähltes Modell vorhanden: Ja**: Chat und Analysen sind bereit.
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
