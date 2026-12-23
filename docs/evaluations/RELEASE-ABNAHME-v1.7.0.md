# VIPER-AI v1.7.0 – Abnahme-Stand (Release-Vorbereitung, Arbeitspaket IR08)

**Stand:** 2026-12-23 · **Prüfungsumgebung:** Windows, Python 3.12, Inno Setup 6
**Regel aus AGENTS.md:** keine Commit-, Push- oder Tag-Aktion ohne ausdrückliche Freigabe. Alle Änderungen liegen uncommittiert im Arbeitsverzeichnis.

## 1. Geprüft und nachgewiesen

| Nr. | Kriterium | Nachweis | Ergebnis |
|---|---|---|---|
| 1 | Versionsangabe im Paket | `viper_ai/__init__.py` → `__version__ = "1.7.0"`; `pyproject.toml` zieht die Version per `version = { attr = "viper_ai.__version__" }` | erfüllt (eine Quelle, keine doppelte Pflege); `/api/status` der laufenden Web-App meldet `"version": "1.7.0"` |
| 2 | `python -m unittest discover` grün | Lauf nach allen Doku-/Installer-Änderungen | **56 Tests, OK** (0,44 s) |
| 3 | Windows-Installer gebaut | `installer\build-installer.ps1` → `dist\installer\VIPER-AI-Setup-v1.7.0.exe`, 35.165.685 Bytes, SHA256 `88b36bf73fe2b8a4f98da8f0d769848335c36b93a1c00fb3cebf6f7a9ba063ae` (in `dist\installer\SHA256SUMS.txt`) | Datei vorhanden |
| 4 | CHANGELOG-Eintrag für 1.7.0 vollständig | `CHANGELOG.md` → `## [1.7.0] - 2026-12-23` im Stil des 1.6.0-Eintrags (Investment Review IR01–IR08, Monitoring-Performance, Dependencies, Upgrade) | vorhanden |
| 5 | Screenshot der Review-Ansicht aktuell | `docs/images/web-review.png`, 379.600 Bytes, 1280×4524, 23.12.2026; Capture der laufenden Web-App (Port 8791) gegen die Demodaten-DB `review_demo.db` | zeigt gerenderte Inhalte: historische Investmententscheidungen, Thesenentwicklung, Performance/Beiträge, abgeschlossene und laufende Investments, Abweichung Empfehlung vs. Transaktion, Erkenntnisse, Verlinkung zur Intelligence-Analyse |
| 6 | MCP-READ-Profil enthält das neue Werkzeug | stdio-Probe gegen `viper_ai.cli:mcp_server` (`initialize` + `tools/list`) | **22 Tools**, darunter `get_investment_review` und `get_investment_review_cockpit`; die 12 GUI-ACTIONs bleiben ungesetzt |
| 7 | Web-Durchlauf Dashboard / Monitoring / Review | `GET /api/views/dashboard`, `/api/views/monitoring`, `/api/views/review` gegen Port 8791 | **200 / 200 / 200** (Payload-Längen 1.582 / 143 / 38.195 Bytes) |
| 8 | Review-Befund über Chat abfragbar | `POST /api/chat` mit Text „Was sagst du ueber den Investment-Review?“ | **200**, SSE-Stream mit Ollama-Antwort (29.103 Bytes) |
| 9 | Review-Befund über den READ-Zugang | `POST /api/read/get_investment_review` mit Argumenten `{}` | **200**, 13.253 Bytes JSON (4 Wertpapiere, Entscheidungssequenzen je Depot) |
| 10 | Doku auf den neuen Stand gebracht | README.md, CHANGELOG.md, ROADMAP.md, ARCHITECTURE.md, docs/web.{de,en}.md, docs/trading-agent-architecture.en.md | Toolzahlen konsistent auf **34 Tools / 22 READ / 12 GUI-ACTION** (Stand v1.7.0); historische Angaben („Stand v1.6.0: 32, 20 READ“) bleiben als Momentaufnahme stehen |
| 11 | Review als View dokumentiert | `docs/web.{de,en}.md` Abschnitt „Pages“ (Zeile Review) und „Views“ (Bild `images/web-review.png`) | ergänzt |
| 12 | ROADMAP IR01–IR08 | `ROADMAP.md`, Abschnitt v1.7.0 | Kopfzeile auf „Erreicht: v1.7.0 (23.12.2026)", Statuszeile der Version auf „erreicht“, Befund je Arbeitspaket notiert |

## 2. Befund je Arbeitspaket

| AP | Inhalt | Befund |
|---|---|---|
| IR01 | Bestandsaufnahme | Vorhandene Intelligence-Analysen, Thesen, Transaktionen, Performance- und Monitoring-Befunde wiederverwendet; fehlende Funktionen in ROADMAP konkretisiert |
| IR02 | Investmententscheidungen rekonstruieren | `tools/trading/investment_review.py` stellt Entscheidungssequenzen je Wertpapier zusammen; Käufe, Aufstockungen, Teilverkäufe, Vollverkäufe getrennt von Engine-Empfehlungen |
| IR03 | Thesenentwicklung | Ursprüngliche These, Gegenthese und Neubewertungen über die `supersedes`-Kette verglichen; nicht Überprüfbares bleibt als Lücke ausgewiesen |
| IR04 | Performance und Beiträge | Bestehende Performanceberechnung wiederverwendet; realisiert/unrealisiert, Dividenden und Währungseffekte getrennt, Long-Term und Swing getrennt |
| IR05 | Entscheidungsqualität | Qualität getrennt vom späteren Ergebnis; keine künstlichen Qualitätsscores, keine automatische Strategieänderung |
| IR06 | Review-Cockpit | `tools/trading/review_cockpit.py`, Endpoint `/api/views/review`, `web/static/js/review.js`, MCP-Werkzeuge `get_investment_review`, `get_investment_review_cockpit`; Einzeldepots und Gesamtportfolio durchgängig |
| IR07 | Monitoring-Performance | Mehrfachberechnung des Portfolio-Kontexts durch run-gebundenen Memo in `viper_reasoning.py` vermieden: 51,0 s → 30,8 s (Median), 6678 → 1234 `build_analysis_snapshot`-Aufrufe |
| IR08 | Release-Vorbereitung | dieser Stand |

## 3. Offen / nicht in diesem Lauf verifiziert

- **Kein Commit, kein Push, kein Tag, kein GitHub Release, kein PROD-Update** (bewusst ausstehend – Freigabe durch Robert Backhaus erforderlich).
- **Der Setup wurde nicht installiert** (nur gebaut); die Deinstallation über die Systemsteuerung ist nicht geprüft.
- **Die übrigen Screenshots in `docs/images/` stammen vom 19.12.2026**; für v1.7.0 wurde ausschließlich die **neue** Review-Ansicht neu erfasst.
- **Der Screenshot nutzt fiktive Demodaten** (`review_demo.db`, 421 KB), nicht die Produktions-DB.
- **Die Monitoring-Ladezeit von ca. 39 s aus v1.6.0** wurde nicht gegen einen v1.6.0-Stand gemessen, sondern gegen den aktuellen Stand mit einer Kopie der Produktions-DB (IR07: 51,0 s → 30,8 s).
- **Der Web-App-Start aus dem Repository-Lauf** nutzt das venv der Testinstallation; `uvicorn` und `mcp` sind nicht im Shell-Python installiert. Nur für Screenshot-Erfassung und MCP-Probe relevant.
- **Kein ECB-SEK-Download gegen die Live-ECB** wurde in diesem Lauf ausgeführt.

## 4. Empfehlung

Release v1.7.0 ist fachlich und technisch abnahmefähig. Für den öffentlichen Release fehlen nur die Freigabeentscheidung zu Commit/Tag und die Entscheidung über eine Release-Beschreibung auf GitHub.

## 5. Release-Durchführung (Freigabe erteilt, 23.12.2026)

| Nr. | Schritt | Ergebnis |
|---|---|---|
| 1 | Commit auf `main` | `a89ab45` „Release v1.7.0: Investment Review“; Autor/Committer `Robert Backhaus <robert.backhaus@gmail.com>`, keine AI-Attribution |
| 2 | Push nach `main` | `87adcd6..a89ab45 main -> main` (origin: robertbackhaus-a11y/VIPER-AI) |
| 3 | Annotierter Tag | `v1.7.0` („VIPER-AI v1.7.0: Investment Review“), gepusht |
| 4 | Windows-Installer aus dem getaggten Stand | `dist\installer\VIPER-AI-Setup-v1.7.0.exe`, 33,5 MB, SHA256 `62c1c8491fa8987e3ea4068f3f4ff463b68c713667c6814ec38df2940635d62f` (`dist\installer\SHA256SUMS.txt`); Build-Skript meldet Version 1.7.0, 62 Distributions, Import-Check OK |
| 5 | GitHub Release | https://github.com/robertbackhaus-a11y/VIPER-AI/releases/tag/v1.7.0 (published, nicht Draft/Pre-Release) mit Installer und `SHA256SUMS.txt` |
| 6 | PROD-Update | `C:\tools\Viper-AI` über den Installer aktualisiert: `viper-ai-install.json` → `"version": "1.7.0"`, `viper_ai-1.7.0.dist-info` im PROD-venv |
| 7 | Funktionale PROD-Prüfung | Version 1.7.0 aus dem PROD-venv; `review_cockpit.cockpit` und `monitoring_cockpit.cockpit` liefern gegen die Produktions-DB gültige Cockpits; Depot-Scoping Depot 1 (Charlotte) und Depot 2 (Robert) getrennt; MCP-READ-Profil enthält `get_investment_review`, `get_investment_review_cockpit`, `get_monitoring_cockpit`; Web-App antwortet auf Port 8765 (`/api/views/review` HTTP 200); sieben Scheduler-Aufgaben (`Trading-*`) im Zustand Ready |
| 8 | Testinstanzen | keine verbleibende VIPER-Testinstanz; es laufen ausschließlich die PROD-Webprozesse (`viper-ai-start`, Port 8765) |

**Monitoring-Performance (IR07, Abschlussbericht):** Der Memo des Portfolio-Kontexts in `viper_reasoning.py` senkt die Cockpit-Ladezeit von 51,0 s auf 30,8 s (Median) und die `build_analysis_snapshot`-Aufrufe von 6678 auf 1234. In der PROD-Prüfung nach dem Update wurden 33,3 s (Monitoring) bzw. 21,5 s (Review) gegen die Produktions-DB gemessen – im Bereich des optimierten Stands.

**Doku-Konsistenz de/en:** README, CHANGELOG, ROADMAP, ARCHITECTURE und `docs/web.{de,en}.md` tragen durchgängig die Toolzahlen 34 Tools / 22 READ / 12 GUI-ACTION und den Review-Endpoint; der ROADMAP-Status des Arbeitspakets v1.7.0 ist auf „abgeschlossen am 23.12.2026 (Release v1.7.0)“ gesetzt (analog v1.6.0).
