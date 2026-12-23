# Abnahme v1.7.2 – Installer-Korrektur

**Stand:** 24.12.2026 · **Ausgangspunkt:** v1.7.1 (veröffentlicht, produktiv abgenommen) · **Umfang:** nur `installer/viper-ai.iss`, Version, Dokumentation.
**Status:** praktische Abnahme vom Nutzer am 24.12.2026 angenommen (GO).

## Befund aus dem PROD-Update auf v1.7.1

Die Prozessabfrage `AppProcesses` setzte den Installationsordner im dritten Teil ohne Escaping ein (`\t`, `\V` in einem WQL-String) und war damit
ungültig („Die Anfrage ist ungültig“). Der Fehler wurde als „kein Prozess läuft“ behandelt: die laufende Weboberfläche wurde weder gefunden noch beendet,
`[InstallDelete]` löschte `.venv` bis auf gesperrte Dateien, das Kopieren von `runtime\python3.dll` scheiterte, und der Rollback konnte das gelöschte
`.venv` nicht wiederherstellen.

## Korrektur

| Anforderung | Umsetzung |
|---|---|
| WQL-Escaping vollständig | alle Pfadteile über `LikePattern` (Backslash, Anführungszeichen, `[`, `_`, `%`); Bedingungen explizit geklammert |
| nur diese Installation | Programme in `<Ordner>\.venv\` oder `<Ordner>\runtime\`, oder ein Launcher-Aufruf, der `<Ordner>\.venv\` und VIPER nennt; der abschließende Backslash schließt Nachbarordner aus. Die Shutdown-Anfrage an Port 8765 geht nur, wenn der lauschende Prozess zu dieser Installation gehört (`MSFT_NetTCPConnection.OwningProcess`), sonst werden nur die eigenen Webprozesse beendet |
| Abfragefehler ≠ nichts läuft | `AppProcesses` meldet Erfolg getrennt vom Ergebnis; eine fehlgeschlagene Abfrage bricht das Setup mit Meldung ab, bevor etwas geändert ist |
| keine unbrauchbare Installation | `.venv` und `runtime` werden in `PrepareToInstall` umbenannt (`*.update-old`) statt gelöscht. Gesperrte Datei → Umbenennen scheitert → Abbruch ohne Änderung. Fehler oder Abbruch während der Installation → `DeinitializeSetup` stellt die alten Ordner wieder her. Erfolg → alte Ordner werden entfernt. Ein Rest eines unterbrochenen Laufs wird erkannt (allein: zurückgestellt, neben einem aktuellen Ordner: entfernt) |

## Praktische Abnahme

Testinstallation in einem frei gewählten Ordner mit Leerzeichen (`…\scratchpad\VIPER Test\Viper AI`), Test-Weboberfläche auf Port 8766, PROD-Weboberfläche
auf Port 8765 lief während aller Tests weiter. Daten: fiktive Demo-Datenbank im Testordner, eine Beispieldatei in `scheduler\`.

| Nr. | Fall | Ergebnis |
|---|---|---|
| 0 | Vorher: v1.7.1-Setup aktualisiert die eigene Installation bei laufender Weboberfläche | **reproduziert**: „Prozessabfrage ungültig“, Abbruch (Exit 5), `.venv\pyvenv.cfg` und `runtime\python.exe` fehlen |
| 1 | v1.7.2-Setup bei laufender Weboberfläche (auf der in Fall 0 beschädigten Installation) | Exit 0; Webprozesse dieser Installation erkannt und beendet, Port-8765-Prüfung „nicht diese Installation“, PROD-Prozesse unverändert; Version 1.7.2, Installation wiederhergestellt, keine Reste `*.update-old` |
| 2 | v1.7.2-Setup bei gestoppter Weboberfläche | Exit 0; Version 1.7.2 |
| 3 | gesperrte Programmdatei (`runtime\LICENSE.txt` exklusiv geöffnet) | Exit 7, Meldung „Programmdateien … gesperrt“; `.venv` zurückbenannt, Installation unverändert lauffähig |
| 4 | Fehler mitten im Kopieren (`viper-ai.ico` exklusiv geöffnet, wird nach `.venv` und `runtime` geschrieben) | Exit 5, Rollback; `DeinitializeSetup` stellt `.venv` und `runtime` wieder her, Installation lauffähig (1.7.2) |
| 5 | anderes Programm dieser Installation läuft (Interpreter aus `.venv`) | Exit 7, Meldung „Ein Programm dieser Installation läuft noch“, nichts geändert |
| 6 | Weboberfläche nach dem Update | startet, `/api/status` meldet Version 1.7.2 |

In allen Fällen blieben die Datenbank im Testordner (SHA256 unverändert) und `scheduler\` erhalten; je Update wurde `backup\update-1.7.2-*` angelegt.
Die sieben Windows-Aufgaben `Trading-*` sind nach den Tests unverändert (Export vorher/nachher identisch). Registrierung und Startmenü-Verknüpfungen
der PROD-Installation wurden nach den Tests auf den Stand vorher zurückgesetzt, der Testordner entfernt.

Hinweis: Die Test-Weboberfläche las über die gemeinsamen Einstellungen (`%LOCALAPPDATA%\VIPER-AI`) die PROD-Datenbank (nur `/api/status`). Danach
`PRAGMA integrity_check` ok, Zeilenzahlen unverändert.

Nicht praktisch geprüft: die Shutdown-Anfrage an Port 8765 bei einer Testinstallation (der Port gehört PROD); sie wird beim PROD-Update geprüft.
Eine fehlschlagende WMI-Abfrage ließ sich nicht erzwingen; der Pfad ist im Code getrennt und bricht vor jeder Änderung ab.

## FX-Befund NZD

`Trading-FXRates-Backfill` endete am 23.12.2026 17:20 mit Ergebnis 1 (Zeitüberschreitung der Quelle für NZD, übrige Währungen geschrieben).
Prüfung beim nächsten regulären Lauf (24.12.2026 17:20); ohne reproduzierbaren Fehler keine Änderung der FX-Engine.

## Prüfungen

- `python -I -m unittest discover -s tests -t .`: unverändert grün (keine Codeänderung außerhalb des Installers).
- Installer-Build mit `installer\build-installer.ps1`, Import-Check und Version 1.7.2.

## GO/NO-GO

**GO für v1.7.2**, vom Nutzer am 24.12.2026 erteilt.

## Release-Durchführung (Freigabe erteilt, 24.12.2026)

| Nr. | Schritt | Ergebnis |
|---|---|---|
| 1 | Commit und Integration | `91df3df` „Release v1.7.2: Installer Reliability Fix“, Autor/Committer Robert Backhaus, keine AI-Attribution; Fast-Forward `main`, Push `ce5287d..91df3df` |
| 2 | Tag | annotierter Tag `v1.7.2`, gepusht |
| 3 | Installer | `VIPER-AI-Setup-v1.7.2.exe` aus dem getaggten Stand, 33,6 MB, SHA256 `a694e57e75032c6bdbee8d9af4fff9b4c9e58782324ef23b3294ff85ee09a2a2` |
| 4 | GitHub Release | https://github.com/robertbackhaus-a11y/VIPER-AI/releases/tag/v1.7.2 mit Installer und `SHA256SUMS.txt` |
| 5 | PROD-Update bei laufender Weboberfläche | Port 8765 als eigene Installation erkannt, Weboberfläche per Shutdown-Anfrage beendet (kein Zwangsbeenden nötig), `.venv` und `runtime` beiseite verschoben, Datensicherung `backup\update-1.7.2-*`, Installation erfolgreich, keine Reste `*.update-old`; `viper-ai-install.json` 1.7.2 |
| 6 | Prüfung | Weboberfläche neu gestartet, `/api/status` Version 1.7.2; Review, Monitoring und Dashboard für Gesamt, Depot 1 und Depot 2 HTTP 200; `PRAGMA integrity_check` ok, keine Fremdschlüsselverletzung, Zeilenzahlen unverändert; sieben Aufgaben `Trading-*` Ready, Definitionen unverändert, Programmpfade vorhanden |
