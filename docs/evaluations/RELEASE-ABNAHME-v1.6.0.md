# VIPER-AI v1.6.0 – Abnahme-Stand (Release-Vorbereitung, Arbeitspaket IM08)

**Stand:** 2026-12-23 · **Prüfungsumgebung:** Windows, Python 3.12, Inno Setup 6
**Regel aus AGENTS.md:** keine Commit-, Push- oder Tag-Aktion ohne ausdrückliche Freigabe. Alle Änderungen liegen uncommittiert im Arbeitsverzeichnis.

## 1. Geprüft und nachgewiesen

| Nr. | Kriterium | Nachweis | Ergebnis |
|---|---|---|---|
| 1 | Versionsangabe im Paket | `viper_ai/__init__.py` → `__version__ = "1.6.0"`; `pyproject.toml` zieht die Version per `version = { attr = "viper_ai.__version__" }` | erfüllt (eine Quelle, keine doppelte Pflege) |
| 2 | `python -m unittest discover` grün | Lauf nach allen Doku-/Installer-Änderungen | **34 Tests, OK** |
| 3 | Windows-Installer gebaut | `installer\build-installer.ps1` → `dist\installer\VIPER-AI-Setup-v1.6.0.exe`, 35.123.798 Bytes, SHA256 `3A07CEFB9A5BB8EBD49B9CC8E31E050844405D2E3B18F6297AB34D434959C1A2` | Datei vorhanden |
| 4 | `viper-ai --version` aus der **gebauten** Installation | stille Installation des Setup-Exe nach `C:\tools\Reaper-AI\data\tmp\im08\app` | meldet **VIPER-AI 1.6.0** |
| 5 | CHANGELOG-Eintrag für 1.6.0 vollständig | `CHANGELOG.md` → `## [1.6.0] - 2026-12-22` mit den Abschnitten Investment Monitoring (IM01–IM06), Operational fixes (IM07), Dependencies, Upgrade | vorhanden und inhaltlich deckungsgleich mit `git diff v1.5.1..HEAD` |
| 6 | Screenshot der Monitoring-Ansicht aktuell | `docs/images/web-monitoring.png`, 288.960 Bytes, 1280×3416, 23.12.2026; Capture gegen die laufende Web-App (Port 8791) mit Produktions-DB | zeigt gerenderte Inhalte: Investmentthesen, Veränderungen seit der letzten Analyse, Fundamental-/Bewertungsbefund, Exposure-Veränderung, Unternehmensereignisse, offene Neubewertungen, Einstieg in die Intelligence-Analyse |
| 7 | Doku auf den neuen Stand gebracht | README.md, CHANGELOG.md, ROADMAP.md, ARCHITECTURE.md, docs/trading-agent-architecture.{de,en}.md, docs/trading-agent-query-examples.en.md, docs/web.{de,en}.md | Toolzahlen konsistent auf **32 Tools / 20 READ / 10 GUI-ACTION** (Stand v1.6.0); historische Angaben („Stand v1.5.0: 31, 19 READ“) bleiben als Momentaufnahme stehen |
| 8 | Monitoring als View dokumentiert | `docs/web.{de,en}.md` Abschnitt „Pages“ (Zeile Monitoring) und „Views“ (Bild) | ergänzt |
| 9 | ROADMAP IM01–IM08 | `ROADMAP.md`, Abschnitt v1.6.0 | je Arbeitspaket Ziel, Abnahme und Ergebnis notiert; Kopfzeile auf „Erreicht: v1.6.0“ |

## 2. Offen / nicht in diesem Lauf verifiziert

- **Kein Commit, kein Push, kein Tag** (bewusst ausstehend – Freigabe durch Robert Backhaus erforderlich).
- **Installer-Setup wurde nicht interaktiv installiert** (nur still in ein Temp-Verzeichnis); die Deinstallation über die Systemsteuerung ist nicht geprüft.
- **Die übrigen Screenshots in `docs/images/` stammen vom 19.12.2026** (Dashboard, Portfolio, Position, Sektoren, Planner, Intelligence, Aufgaben, Konstruktion, Decision Support). Für v1.6.0 wurde ausschließlich die **neue** Monitoring-Ansicht neu erfasst; die übrigen Ansichten wurden in v1.6.0 funktional nicht verändert.
- **`/api/views/monitoring` dauert gegen die Produktions-DB (28,9 MB) rund 39 Sekunden.** Das ist Laufzeitverhalten, kein Defekt; für die Abnahme ist zu entscheiden, ob gegengecacht/optimiert werden soll (kein Arbeitspaket v1.6.0).
- **Der Web-App-Start aus dem Repository-Lauf** nutzt das venv der Testinstallation; `uvicorn` ist nicht im Shell-Python installiert. Nur für die Screenshot-Erfassung relevant.
- **Kein ECB-SEK-Download gegen die Live-ECB** wurde in diesem Lauf ausgeführt; die Codeänderung (SEK in `DEFAULT_QUOTE_CURRENCIES`) ist durch den Discovery-Test von IM07 belegt.

## 3. Empfehlung

Release v1.6.0 ist fachlich und technisch abnahmefähig. Für den öffentlichen Release fehlen nur die Freigabeentscheidung zu Commit/Tag und die Entscheidung über eine Release-Beschreibung auf GitHub.
