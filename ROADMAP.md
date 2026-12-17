# VIPER-AI – Roadmap

**Stand:** 2026-12-17
**Ausgangspunkt:** VIPER-AI v0.6.0
**Erreicht:** VIPER-AI v1.4.3 (17.12.2026)
**Ziel:** Eigenständige lokale Trading- und Analyseplattform mit Weboberfläche und VIPER-spezifischer Reasoning-Orchestrierung.

Diese Roadmap ist die verbindliche Arbeitsgrundlage. Architektur und Begründungen: [ARCHITECTURE.md](ARCHITECTURE.md).
Status wird erst nach Prüfung auf „erledigt“ gesetzt. Mit v1.0.0 sind M0 bis M7 abgeschlossen; offene Punkte stehen unter
[Nach v1.0.0](#nach-v100).

## Status

| Etappe | Status | Ergebnis |
|---|---|---|
| M0 Bestand und Architekturgrenzen | erledigt | Bestandsübersicht, Modulgrenzen, Migrationsliste (unten) |
| M1 Dünne Web-API | erledigt | `web/` (FastAPI, `viper-ai-web`), Engine-Modul `portfolio_history.py` |
| M2 Portfolio-Dashboard | erledigt | Seiten Dashboard, Portfolio, Position, Transaktionen |
| M3 Qt-Funktionsparität | erledigt | alle Qt-Workflows im Browser (Liste unten); Qt bleibt bis M6 verfügbar |
| M4 Reasoning-Orchestrierung | erledigt | LangGraph-Workflow `viper_reasoning.py`, Speicherung `analysis_store.py` |
| M5 Intelligence-Cockpit | erledigt | Seite Intelligence mit Thesen, Analysen, Prozessen, Ereignissen und Analysedetail |
| M3a Integrierte Aufgabenverwaltung | verworfen (24.10.2026) | APScheduler wieder entfernt; ersetzt durch die Task-Verwaltung in VIPER mit OS-Backends (M7). Produktion seit 24.10.2026 ohne integrierten Scheduler |
| M3b Depotwert-Graph mit vollständiger Historie | erledigt (17.12.2026) | Zeiträume bis MAX, zeitgewichtete Rendite; historische Yahoo-, EZB- und ARIVA-Xetra-Daten in PROD ergänzt, beide Depots und Gesamt lückenlos bewertet |
| M3c ETF-Datentask: Aktualität und Zeitzone | erledigt | Ursachen: UTC-verankerte Windows-Trigger, Checkout-Instanz ohne private ETF-Dateien |
| M3d Windows-Tasks per CLI verwalten | überholt durch M7 | `viper-ai tasks` bleibt, `Manage-TradingTasks.ps1` ist entfernt |
| M6 Web-Cutover und Qt-Ablösung | erledigt | Web ist einzige Oberfläche, Qt und `gui/` vollständig entfernt (24.10.2026); Produktion seit 24.10.2026 auf der Web-Version |
| Architektur-Bereinigung | erledigt | ein Runtime-Root aus `runtime_paths.py`, Host/Origin-Prüfung für schreibende Web-Aufrufe |
| M7 Task-Wahrheit in VIPER, Windows und Linux | erledigt, produktiv seit 24.10.2026 | `viper_ai/tasks`: Definitionen in VIPER, Backends Windows-Aufgabenplanung und systemd-Benutzer-Timer; CLI und Web gegen dieselbe Verwaltung |
| **v1.0.0** | **erreicht (24.10.2026)** | erster stabiler Release: Web-only, kein Qt, kein APScheduler, Task-Wahrheit in VIPER, Windows und Linux |
| **v1.1.0** | **erreicht (02.12.2026)** | mehrere Depots (Cash, Strategien, Swing-Kampagnen je Depot), Bewertungskennzahlen aus eigenen Daten mit automatischer Datenpflege, EUR-FX-Triangulation |
| **v1.2.0** | **erreicht (11.12.2026)** | Stammdatenpflege: Seite Stammdaten, geprüfter Yahoo-Symbolwechsel, Split-Neuabruf, SEC-CIK-Prüfung, Änderungsprotokoll `security_master_change` |
| **v1.2.1** | **erreicht (11.12.2026)** | Security Release: pypdf 6.21.4, geprüfte GitHub-Actions-Updates; keine Migration |
| **v1.2.2** | **erreicht (11.12.2026)** | Security Release: keine internen Details in Fehlerantworten, Sicherheits-Mindestversionen transitiver Pakete (meteorjson statt orjson); keine Migration |
| **v1.3.0** | **erreicht (16.12.2026)** | Investment Research: historische Fundamentals, nachvollziehbare Datenlage und begrenzte deterministische Trendbefunde; keine universelle Bewertungsformel oder automatische Orderausführung |
| **v1.3.1** | **erreicht (16.12.2026)** | Warm-Paper-GUI-Modernisierung nach REAPER-AI v1.6.1: rein visuell, HTML/CSS/Vanilla JavaScript, keine Engine-, API- oder Datenbankänderung |
| **v1.4.0** | **erreicht (16.12.2026)** | Investment Decision Support: getrennte Unternehmensqualität, Bewertung, Portfolio-Eignung und bestehende Engine-Aktion; kein Gesamtscore und keine automatische Rangfolge |
| **v1.4.1** | **erreicht (17.12.2026)** | Portfolio Capital Allocation Fix: Käufe des Aktionsplans gemeinsam innerhalb von Cash, Reserve und Swing-Maximum; keine neue Engine, keine Datenbankänderung |
| **v1.4.2** | **erreicht (17.12.2026)** | Deployment- und Portfolio-Scoping-Fix: Deploy-Manifest enthält Portfolio-Scoping- und Portfolio-/Cash-Migrationen, PROD entspricht dem Release-Stand; keine Engine- oder Datenbankänderung |
| **v1.4.3** | **erreicht (17.12.2026)** | Historical Portfolio Data Completion: Backfill berücksichtigt den letzten Schlusskurs vor einer ersten Transaktion an einem Nichthandelstag, M3b abgeschlossen; keine Änderung der Performanceberechnung, keine Datenbankänderung |
| **v1.5.0** | **geplant** | Portfolio Construction |
| **v1.6.0** | **geplant** | Investment Monitoring |
| **v1.7.0** | **geplant** | Investment Review |

## Leitlinien

- VIPER bleibt eigenständig; keine Laufzeitabhängigkeit von REAPER-AI.
- Bestehende Trading-Engine, SQLite-Daten und bewährte Scheduler-Funktionen wiederverwenden.
- Parqet dient als Referenz für Portfolioübersichten, nicht als Vorlage für einen vollständigen Nachbau.
- Reasoning und Prozessarchitektur werden für Trading entwickelt, nicht aus REAPER übernommen.
- Schlanke lokale Single-User-Architektur; keine unnötigen Frameworks oder Enterprise-Strukturen.
- Dokumentation zusammen mit jeder funktionalen Änderung aktualisieren; wenige sinnvolle Tests statt großer Testsuiten.
- Qwen4 ist eine bevorzugte lokale Betriebsmodell-Konfiguration, kein Architektur- oder Release-Meilenstein; VIPER bleibt modell- und providerneutral.

## Geplante funktionale Folge

Die Release-Reihenfolge richtet sich nach den fachlichen Abhängigkeiten: v1.3.0 macht zuerst die bereits vorhandene fundamentale Datenbasis und ihre Grenzen nachvollziehbar. v1.3.1 modernisiert anschließend ausschließlich deren Darstellung. Die späteren Releases bauen auf den belegbaren Daten- und Trendbefunden auf; sie führen weder eine neue Engine noch eine automatische Orderausführung ein.

## Etappen

### M0 – Bestand und Architekturgrenzen (P0) – erledigt

**Aufgaben**
- Vorhandene Module und Datenflüsse der v0.6.0 erfassen: Qt, Engine, SQLite, Scheduler, Datenquellen, Analysefunktionen.
- Klären, wo UI und Business-Logik gekoppelt sind.
- Wiederverwendbare Funktionen und notwendige API-Schnittstellen festlegen.
- Bestehende Berechnungskonventionen für Depotwert, Performance, FX und historische Zeitreihen dokumentieren.

**Abnahme:** Bestandsübersicht, Modulgrenzen und Migrationsliste liegen vor; keine funktionsgleiche Neuentwicklung eingeplant.

**Ergebnis**
- Bestandsübersicht, Kopplungen und Berechnungskonventionen: [ARCHITECTURE.md, Abschnitt 2](ARCHITECTURE.md#2-ausgangsstand-v060-historisch).
- Die Qt-Oberfläche enthält keine Fachlogik. Sie liest ausschließlich über die MCP-Fassade `trading_sqlite.Tools`; ihre View-Modelle
  (`gui/viewmodels/`) und die Dienste für Scheduler, Ollama und Einstellungen sind Qt-frei und werden vom Web weiterverwendet.
- Die Web-API ruft dieselbe Fassade im eigenen Prozess auf, mit derselben Tool-Policy wie die Qt-GUI (READ + `GUI_ACTIONS`).
- Fehlend und für M2/M3 neu nötig (keine Doppelung, es gibt sie nirgends): Transaktionsliste, Kursverlauf je Wertpapier und Depotverlauf
  aus Transaktionen. Sie kommen als ein rein lesendes Engine-Modul nach `tools/trading/`, nicht in die Endpunkte.
- Datenlage für Zeitreihen: Transaktionen reichen weiter zurück als Tageskurse und EZB-Kurse; ein Depotwert in EUR ist nur ab dem Tag
  belastbar, an dem jede gehaltene Position einen Kurs und einen EZB-Kurs hat. Davor zeigt der Verlauf nur das investierte Kapital.

**Migrationsliste Qt → Web**

| Qt-Workflow | Quelle | Ziel |
|---|---|---|
| Dashboard: Portfolio, Allokation, Cash, External Funding, Planner-Status, Entries, Blocker | `run_trading_orchestrator`, `database_status` | M2 |
| Planner / Actions: Engine-Aktionen, geplante und zurückgestellte Entries, Sektor-/Korrelationsrisiko | `run_trading_orchestrator` | M3 |
| Watchlist: Tabelle, Filter, Sortierung | `get_watchlist` | M3 |
| Watchlist: hinzufügen, entfernen, Priorität, Strategie, Sektor | `add_watchlist_candidate`, `remove_watchlist_candidate`, `set_watchlist_priority`, `set_security_strategy`, `set_security_sector` | M3 |
| Watchlist: neues Wertpapier aufnehmen (Prüfen, Anlegen) | `onboard_security` | M3 |
| Sektoren: Treemap, Sektor-, Positions- und ETF-Tabelle | `get_sector_overview` | M3 |
| Sektoren: Einzelwertrisiko mit Treemap | `get_effective_exposure` | M3 |
| Tasks: sieben Scheduler-Tasks, Datenstand, Jetzt ausführen, Log-Ende, ETF-Datenstand | Windows Task Scheduler, `get_data_freshness` | M3 |
| Import: Prüfen, offene Punkte entscheiden, Importieren, Abgleich | `check_transaction_import`, `import_transactions` | M3 |
| Chat: lokales Modell mit READ-Tools | Ollama, Tool-Loop | M3 |
| Diagnostics / Settings: Status, Pfade, Tool-Klassifikation, Einstellungen | `database_status`, Einstellungsdatei | M3 |
| Neu: Positionsdetail, Kursverlauf, Transaktionshistorie, Depotverlauf | neues Modul `portfolio_history.py` | M2/M3 |

### M1 – Dünne Web-API (P0; nach M0)

**Aufgaben**
- FastAPI als lokale HTTP-Schicht anbinden.
- Endpunkte für Depotübersicht, Positionen, Transaktionen, Performance, Watchlist, Marktdaten und bestehende Analyseergebnisse bereitstellen.
- Berechnungen in der vorhandenen Engine belassen; keine Geschäftslogik in Endpunkten duplizieren.
- Server-Sent Events (SSE) für länger laufende Aktionen und Statusmeldungen nur bei Bedarf ergänzen.

**Abnahme:** API-Werte stimmen mit den bestehenden VIPER-Berechnungen überein; bestehender Scheduler läuft weiter.

**Ergebnis**
- `web/app.py` (FastAPI, nur 127.0.0.1), `web/engine.py` (Fassade `Tools` im Prozess, nur READ + `GUI_ACTIONS`), Start `viper-ai-web`
  bzw. `python -m web`, Extra `web` (`fastapi`). Endpunkte: [docs/web.de.md](docs/web.de.md#3-api).
- Neues, rein lesendes Engine-Modul `tools/trading/portfolio_history.py`: Bestände mit Einstandswert, Transaktionen, Tageskurse,
  Depotverlauf. Der Kostenschritt des Imports ist dafür als `transaction_import.apply_cost_basis` herausgelöst (unverändertes Verhalten).
- Geprüft gegen die Produktionsdatenbank (nur lesend): API-Depotwert = Wert von `build_portfolio_context`, Einstandswert des
  nachgespielten Verlaufs = Summe `remaining_cost_basis`. Scheduler und MCP-Server unverändert.
- SSE: noch kein Bedarf; kommt mit den ersten länger laufenden Aktionen (Tasks, Analysen).

### M2 – Portfolio-Dashboard (P0; nach M1)

**Aufgaben**
- Lokal bereitgestelltes Webfrontend mit Navigation und responsivem Dashboard umsetzen.
- Kennzahlen: aktueller Depotwert, investiertes Kapital, absoluter/relativer Gewinn und Verlust, Tagesänderung; Performance-Kennzahlen nur soweit Daten und Berechnung sie belastbar tragen.
- Depot- und Kapitalentwicklung mit Zeitraumfiltern, Top-/Flop-Positionen und Allokation anzeigen.
- Charts für Portfolioverläufe und geeignete Finanzzeitreihen integrieren.
- Datenstand, Währung und Berechnungsbasis sichtbar machen.

**Abnahme:** Mit echten VIPER-Daten nutzbare Portfolioübersicht; Kennzahlen fachlich konsistent.

**Ergebnis**
- Seite `web/static` (HTML, CSS, JavaScript-Module, ohne Build-Schritt), dunkles Theme mit dem VIPER-Logo; ECharts und Lightweight Charts
  liegen lokal unter `web/static/vendor`. Seiten: [docs/web.de.md](docs/web.de.md#5-seiten).
- Mit der Produktionsdatenbank im Browser geprüft (nur lesend): Depotwert, Einstand, Tagesänderung und Allokation stimmen mit Engine
  und Sektorseite überein, der Planner-Block mit dem Desktop-Dashboard; Kursverlauf mit Transaktionsmarkern.
- Nicht gezeigt, weil nicht belastbar: Marktwert vor dem ersten vollständig bewertbaren Tag (fehlende EZB-Kurse), zeitgewichtete Rendite (keine Ein-/Auszahlungsdaten).
  Ein Backfill älterer EZB-Kurse würde den Marktwertverlauf verlängern.

### M3 – Qt-Funktionsparität (P0; nach M2)

**Aufgaben**
- Positionseinzelansichten, Kursverlauf, Watchlist, Transaktionshistorie und bestehende Analysen im Web anbieten.
- Bestehende Einstellungen und Bedienaktionen übernehmen, soweit sie im Alltag benötigt werden.
- Workflow-Liste der heutigen Qt-Oberfläche Punkt für Punkt gegen den Webstand prüfen.
- Qt bis zur bestätigten Parität weiter verfügbar halten.

**Abnahme:** Alle betriebsnotwendigen Qt-Workflows funktionieren im Browser, ohne Verlust vorhandener Daten oder Funktionen.

**Ergebnis** (Endpunkte `web/pages.py`, `web/chat.py`; Seiten [docs/web.de.md](docs/web.de.md#5-seiten))

| Qt-Workflow | Web | Prüfung |
|---|---|---|
| Dashboard | erledigt (M2) | Browser, echte Daten |
| Planner / Actions | erledigt | Browser, echte Daten |
| Watchlist: Tabelle, Filter, Sortierung | erledigt | Browser, echte Daten |
| Watchlist: hinzufügen, entfernen, Priorität, Strategie, Sektor | erledigt | Test (synthetische Datenbank) |
| Neues Wertpapier aufnehmen | erledigt | Test (Prüfen schreibt nichts, Anlegen danach) |
| Sektoren und Einzelwertrisiko mit Treemaps | erledigt | Browser, echte Daten |
| Tasks: Datenstand, Jetzt ausführen, Log, ETF-Datenstand | erledigt | Browser, echte Daten (ohne Start eines Produktionstasks) |
| Import: Prüfen, Entscheidungen, Importieren, Abgleich | erledigt | Test (ohne Token kein Import) |
| Chat mit READ-Tools | erledigt | Test mit Fake-Ollama (Aktionen werden abgelehnt) |
| Diagnostics / Settings | erledigt | Browser |
| Positionsdetail, Kursverlauf, Transaktionshistorie | erledigt (M2) | Browser, echte Daten |

- Nicht übernommen, weil im Web ohne Funktion: „MCP neu starten“ (das Web nutzt keinen MCP-Kindprozess), Fenstergeometrie.
- In einem Repository-Checkout liest die Engine die privaten Dateien (`*_local.json`) aus `tools/trading/universe`, wie bisher; nur die
  pip-Installation liest sie aus dem Runtime-Root.

### M4 – VIPER-spezifische Reasoning-Orchestrierung (P1; Entwurf parallel ab M1)

**Aufgaben**
- Fachlichen Analyseprozess definieren: Beobachten → quantitative/qualitative Analyse → Hypothesen/Gegenhypothesen → Abwägung → Handlungsvorschlag → Wiedervorlage.
- Deterministische Berechnungen klar von LLM-Interpretation trennen.
- Analyseauftrag, Datenzeitpunkt, Quellen/Evidenz, Annahmen, Gegenargumente, Unsicherheiten und Ergebnis nachvollziehbar speichern.
- Zunächst einen kompletten End-to-End-Analysefall implementieren; nur bei erwiesenem Nutzen weitere Spezialagenten einführen.
- Gezieltes, bedarfsabhängiges Reasoning statt dauerhaftem Agent-Loop verwenden.
- Prozesse bei neuen Kursen, Unternehmensmeldungen oder Portfolioänderungen gezielt erneut auswertbar machen.

**Abnahme:** Ein Analyseauftrag wird nachvollziehbar ausgeführt, gespeichert, überprüft und mit aktualisierten Daten erneut bewertet; keine automatische Orderausführung aus einem LLM-Ergebnis.

**Ergebnis** (Architektur: [ARCHITECTURE.md, 4.4](ARCHITECTURE.md#44-reasoning-orchestrierung--eigenständig-für-viper))
- Ein vollständiger Analysefall je Wertpapier mit LangGraph (Vorgabe): Beobachten, Datenlage, quantitativ und qualitativ parallel, These und
  Gegenthese, Belegprüfung mit Rücksprung, Risiko- und Portfoliokontext, Vorschlag, deterministische Prüfung, Speicherung.
- Recovery über den SQLite-Checkpointer von LangGraph; Neubewertung über den Fingerabdruck der Eingangsdaten und `supersedes_id`.
- Web-Endpunkte `/api/intelligence/*` (Analyse starten, fortsetzen, lesen). Geprüft (damals mit Tests, die mit der dauerhaften Testsuite entfernt wurden): kompletter Fall,
  Rücksprung bei erfundenen Belegen, Wiederaufnahme nach Modellfehler, Prüfung des Vorschlags, Neubewertung, Lauf über das Web mit Fake-Ollama.
- Auf einer Kopie der Produktionsdatenbank mit einem geskripteten Modell geprüft (Abbruch bei `decide` und Wiederaufnahme ab dem
  Checkpoint). Ein Lauf mit dem echten lokalen Modell steht aus: Ollama war während der Umsetzung nicht erreichbar.
- Betrieb: `viper-ai run Migrate-TradingAnalysisCases.py --write` lief am 24.10.2026 auf der Produktionsdatenbank (additiv; ohne die
  Tabellen schreibt die Analyse nichts und die Seite nennt den Befehl).

### M5 – Intelligence-Cockpit (P1; nach M4)

**Aufgaben**
- Aktive Investmentthesen, Analysen, Handlungsvorschläge und deren Gültigkeits-/Datenstand darstellen.
- Evidenz, Gegenargumente, Unsicherheit, Risikobeitrag und Portfoliokontext einsehbar machen.
- Analysehistorie, laufende Prozesse, letzte Ereignisse und bei Bedarf detaillierte Reasoning-/Tool-Protokolle verfügbar machen.
- Klare Trennung zwischen Empfehlungen, bestätigten Nutzeraktionen und tatsächlichen Transaktionen beibehalten.

**Abnahme:** Jede Empfehlung lässt sich ihrer Analyse, ihren Eingangsdaten und dem Bewertungszeitpunkt zuordnen.

**Ergebnis** (`web/static/js/intelligence.js`, Seite [docs/web.de.md](docs/web.de.md#5-seiten))
- Übersicht: Analyse starten (Wertpapier aus Bestand und Watchlist, optionale Frage), aktive Thesen mit Vorschlag, Engine-Aktion, Konfidenz,
  Datenstand, Gültigkeit und Neubewertungsgründen („Neu bewerten“ startet den Folgefall), Analysen und Prozesse mit Status (läuft,
  unterbrochen, fehlgeschlagen mit „Fortsetzen“), letzte Ereignisse des Market-Intelligence-Reports.
- Analysedetail: Vorschlag und Engine-Aktion nebeneinander, These und Gegenthese mit verlinkten Belegen, Annahmen, Unsicherheit,
  Datenlücken, Belegprüfung, Meldungslage, Risiko- und Portfoliokontext, Kennzahlen, Belegkatalog, Schrittprotokoll mit Ausgabe und Fehlern.
- Trennung: Der Vorschlag ist als „keine Order, keine Buchung“ markiert; tatsächliche Transaktionen seit der Analyse stehen getrennt daneben.
- Im Browser auf einer Kopie der Produktionsdatenbank geprüft (eine Analyse mit Abbruch und Wiederaufnahme).

### M3a – Integrierte Aufgabenverwaltung (P1; nach M5)

**Ziel:** Sämtliche VIPER-spezifischen Windows-Scheduled-Tasks künftig innerhalb von VIPER konfigurieren, ausführen und überwachen.

**Aufgaben**
- Vorhandene VIPER-Aufgaben der Windows-Aufgabenplanung mit Triggern, Parametern, Arbeitsverzeichnissen und Skripten ermitteln.
- Vorhandene Scheduling- und Jobmechanismen in VIPER prüfen und bevorzugt weiterverwenden; sonst APScheduler, keine eigene Scheduler-Engine.
- Jobdefinitionen, Aktivierungszustände, Zeitpläne und Ausführungsergebnisse in der bestehenden SQLite-Datenbank speichern.
- Web-Aufgabenverwaltung: Übersicht, Aktivieren/Deaktivieren, Zeitplan bearbeiten, Sofortstart, letztes Ergebnis, Fehlerdetails.
- Parallele Doppelausführung desselben Jobs verhindern; nach einem regulären Neustart wieder einplanen.
- Windows-Tasks ohne Änderung von Funktion und Intervallen übernehmen, mit wenigen gezielten Funktionstests prüfen.
- Die bisherigen Windows-Tasks erst nach erfolgreicher Übernahme deaktivieren, nie automatisch löschen.

Keine zusätzliche Datenbank, kein Message-Broker, kein separater Worker-Dienst. LangGraph bleibt für KI-Analyseworkflows zuständig, der
Scheduler für zeit- und ereignisgesteuerte Aufgaben.

**Abnahme:** Alle VIPER-Aufgaben laufen mit unveränderten Intervallen aus VIPER heraus, sind im Web steuerbar und überleben einen Neustart.

**Ergebnis**
- Bestand (Get-ScheduledTask, 24.10.2026): sieben Tasks, alle `pythonw.exe Run-TradingTask.py <log> <script> [args]`, `IgnoreNew`,
  `StartWhenAvailable`; Marktdaten 17:15, FX 17:20, Events/News 17:25 (jeweils auch bei Anmeldung, 72 h), Fundamentals So 10:00 (auch bei
  Anmeldung, 72 h), Discovery 17:35 (2 h), Market Intelligence 08:15 und 17:45 (2 h), ETF-Daten So 11:00 (1 h).
- Vorhandener Mechanismus weiterverwendet: der Starter `Run-TradingTask.py` (gleiche Logs, gleicher Exitcode) und die Task-Fachinfos der
  GUI; neu ist nur die Planung, und die macht APScheduler 3.11 (`BackgroundScheduler`, Cron-Trigger, `max_instances=1`).
- `tools/trading/job_store.py` + `Migrate-TradingScheduler.py`: Tabellen `scheduled_job` und `job_run` in der Trading-Datenbank, die sieben
  Jobs mit unveränderten Skripten, Argumenten, Logs, Zeiten und Zeitlimits, **deaktiviert** angelegt (kein Doppellauf neben Windows).
- `web/scheduler.py`: läuft im Prozess von `viper-ai-web` (kein Worker-Dienst), plant aktive Jobs nach jedem Start neu, holt verpasste Läufe
  einmal nach (wie `StartWhenAvailable`), „bei VIPER-Start“ ersetzt „bei Anmeldung“, verhindert Doppelläufe über eine `RUNNING`-Zeile in der
  Datenbank (auch zwischen zwei Prozessen), beendet Läufe nach dem Zeitlimit, markiert Läufe eines beendeten Prozesses als unterbrochen.
- Seite „Aufgaben“: Übersicht, Aktivieren/Deaktivieren, Zeitplan bearbeiten, Jetzt ausführen, letzter Lauf und Erfolg, Fehlerdetails,
  Zustand des Windows-Tasks, „Übernehmen“ (erst nach einem erfolgreichen Lauf in VIPER: Job aktivieren, Windows-Task deaktivieren, nie löschen).
- Prüfung (damals mit Tests, die mit der dauerhaften Testsuite entfernt wurden): Seeds unverändert, Lauf mit Starter/Log/Exitcode, kein Doppellauf, Zeitlimit, Neustart und
  Nachholen, Zeitplan, Übernahme; echte Skripte im Probelauf über den Scheduler (FX-Kurse, ETF-Daten: Exitcode 0).
- Die Übernahme wurde am 24.10.2026 in der Produktion ausgeführt (alle sieben Jobs, Windows-Tasks deaktiviert, nicht gelöscht).

**Korrektur (24.10.2026): verworfen.** Der integrierte Scheduler ist wieder entfernt (`web/scheduler.py`, `job_store.py`,
`Migrate-TradingScheduler.py`, die Seite und die API `/api/scheduler`, die Abhängigkeit `APScheduler`, `--no-scheduler` ohne Wirkung).
Begründung: Für sieben lokale Jobs braucht es keine zweite Scheduler-Wahrheit in SQLite neben der Windows-Aufgabenplanung; zwei Wege führen
nur zu Doppelläufen oder zu Jobs, die nicht laufen. Die Windows-Aufgabenplanung bleibt bewusst der einzige Scheduler (`viper-ai tasks`, M3d),
das Web ist nur die Verwaltungsoberfläche (Seite Aufgaben: Zustand, Läufe, Log, „Jetzt ausführen“ startet genau den Windows-Task). Das Web
startet keinen Job mehr beim Start, `StartWhenAvailable` und `IgnoreNew` der Tasks bleiben. Die Tabellen `scheduled_job` / `job_run` bleiben in
der Produktionsdatenbank unverändert liegen und werden nicht mehr gelesen. Am selben Tag weitergeführt in M7: Die Taskdefinitionen gehören
jetzt VIPER, die Windows-Aufgabenplanung ist nur noch ein Deployment-Ziel.
- **Produktion umgestellt am 24.10.2026** (Commit `708515b`): APScheduler deinstalliert, die sieben Windows-Tasks mit `viper-ai tasks deploy`
  bereitgestellt und aktiviert.

### M3b – Depotwert-Graph mit vollständiger Historie (P1; nach M3a)

**Aufgaben**
- Ursache der Begrenzung des Depotwert-Graphen prüfen (Anzeige, Abfrage oder fehlende historische Daten).
- Zeiträume 1M, 3M, 6M, 1J, 3J, 5J und MAX; MAX zeigt die gesamte tatsächlich verfügbare Depothistorie.
- Fehlende historische Werte nur aus Transaktionen, historischen Kursen und FX-Daten rekonstruieren, nie schätzen; Lücken im Chart zeigen.
- Ein- und Auszahlungen bei der Performance berücksichtigen; Depotwert und Performance sind getrennte Kennzahlen.
- Keine neuen Tabellen, Frameworks oder Dienste ohne Bedarf; wenige gezielte Tests.

**Abnahme:** Depotwertentwicklung von der ersten verfügbaren historischen Bewertung bis heute, ohne künstliche Grenze.

**Ergebnis**
- Ursache: Die „drei Monate“ waren nur die Vorauswahl der Anzeige; die Abfrage liefert seit M1 alle Tage ab der ersten Transaktion.
  Der Depotwert selbst fehlt aber dort, wo EZB-Kurse fehlen (die Datenbank hatte sie nur für die letzten Wochen, mit Lücken: der tägliche
  Task holt nur den jeweils letzten Kurs) und wo Tageskurse fehlen (Yahoo-Backfill zwei Jahre; früher verkaufte Wertpapiere haben keine).
- Rekonstruktion geprüft (Kopie der Produktionsdatenbank): Mit den amtlichen EZB-Kursen mehrerer Jahre (`Backfill-TradingFXRatesECB.py
  --start-date <Datum> --write`, bestehendes Skript) reicht der lückenlos bewertbare Verlauf deutlich weiter zurück; davor fehlen Kurse
  gehaltener Wertpapiere. Diese Tage bleiben Lücken; nichts wird geschätzt.
- `portfolio_history.portfolio_history` liefert zusätzlich je Tag Nettozufluss (Käufe inkl. Gebühren/Steuern minus Verkaufserlöse) und
  Dividenden sowie je Zeitraum (1M, 3M, 6M, 1J, 3J, 5J, MAX) Depotwert-Änderung, Nettozuflüsse, Dividenden, Ergebnis ohne Zuflüsse und die
  zeitgewichtete Rendite. Die Rendite wird nur über lückenlos bewertete Tage verkettet; ein Zeitraum, der vor den ersten Depotwert reicht,
  sagt „nicht berechenbar“ mit Grund. MAX beginnt beim ersten vollständig bewerteten Tag; der Chart zeigt davor das investierte Kapital.
- Dashboard: Zeiträume 1M bis MAX (Vorauswahl MAX), Kennzahlen des Zeitraums unter dem Chart, Lücken als Unterbrechung der Linie, Hinweis mit
  den fehlenden Kursen und dem EZB-Stand. Keine neue Tabelle, kein neuer Dienst. Test: Zuflüsse sind keine Rendite, Lücken werden nicht überbrückt.
- **Abgeschlossen am 16.12.2026:** Der bestehende Yahoo-Backfill lädt historische Transaktionswerte nun ab der ersten Transaktion je
  Wertpapier (auch für inzwischen verkaufte Positionen); reine Watchlist-Werte bleiben beim bisherigen Zwei-Jahres-Fenster. In PROD wurden
  33.383 Originalkurse ergänzt und die amtlichen EZB-Kurse für USD (ab 01.08.2016), CAD, DKK, CHF, JPY und KRW ab der jeweiligen ersten
  Transaktion nachgeladen. Portfoliodaten und die Berechnungslogik blieben unverändert.
- **Nachprüfung und Abschluss am 17.12.2026:** Die ISIN-, Börsen- und Währungsprüfung korrigierte die Yahoo-Zuordnungen `SDGPEX → ISPA.DE`
  (XETRA/EUR), `SMCIUSD → SMCI` (NasdaqGS/USD), `LYI → LYI.F` (Frankfurt/EUR), `AMYEUR → ID4.F` (Frankfurt/EUR) und
  `NO → NOVO-B.CO` (Nasdaq Copenhagen/DKK); der eine falsche Novo-Quellkurs wurde ersetzt. Dabei wurden weitere 4.947 originale
  Yahoo-Tageskurse ab der jeweiligen ersten Transaktion ergänzt. Der ETF-Datensatz `SDGPEX` ist als ETF berichtigt, und `AMYEUR` führt
  nach der Umbenennung korrekt RecycLiCo Battery Materials. Die FX-Abdeckung wurde gegen die tatsächlichen Kurswährungen geprüft:
  USD ab 01.08.2016 und DKK ab 16.02.2024 decken alle betroffenen Haltezeiträume ab; es bleibt keine FX-Lücke.
  Nachgemessen für USD, CAD, DKK, CHF, JPY und KRW: Es fehlen ausschließlich TARGET-Feiertage, an denen die EZB keinen Kurs
  veröffentlicht; das ist keine Abdeckungslücke, ein Nachladen war nicht nötig.
- **Quellenlücke `LYP6` geschlossen (17.12.2026):** Yahoo führt `LYP6` (ISIN `LU0908500753`) auf allen Listings erst ab Februar 2024; 993 Tage
  ab 01.06.2021 waren deshalb nicht bewertbar. Die Zwischenfolgerung, nur kostenpflichtige Marktdaten kämen infrage, war falsch.
  - Quelle: ARIVA, Handelsplatz Xetra, EUR, unbereinigt, Monatsansichten ab 2017-09
    (`https://www.ariva.de/etf/amundi-core-stoxx-europe-600-ucits-etf-acc/kurse/historische-kurse`, Parameter `month=JJJJ-MM-TT`,
    `currency=EUR`, `clean_split`/`clean_payout`/`clean_bezug=0`; CSV-Export nur mit kostenlosem Konto).
  - Einmaliger Import: 698 Tageskurse vom 01.06.2021 bis 16.02.2024, Datenquelle `ARIVA Xetra`. Kein Backfill stellt diese Zeilen wieder her.
  - Prüfung: 29 gemeinsame Handelstage mit Yahoo ohne Abweichung, kein fehlender Xetra-Handelstag, alle Kaufpreise im Zeitraum innerhalb der
    Tagesspanne.
  - Andere Quellen: boerse.de (kein Xetra, Standardreihe NAV) und finanzpartner.de (nur NAV) ungeeignet; onvista (automatischer Abruf
    untersagt) und fondscheck.de (TLS-Zertifikatsfehler) nicht beurteilt.
- **Vortageskurse ergänzt (17.12.2026):** Bei erster Transaktion an einem Nichthandelstag fehlte der letzte Schlusskurs davor. Importiert
  (Yahoo, USD): `INTC` 14.02.2025 23,60, `SMCI` 14.02.2025 47,91, `ALB` 09.09.2016 76,82. `Backfill-TradingMarketData.py` fragt die Historie
  jetzt fünf Kalendertage vor der ersten Transaktion an (`HISTORY_OVERLAP_DAYS`, gleich der Altersgrenze der Bewertung). An einer Kopie ohne
  diese drei Kurse geprüft: Der Backfill ergänzt sie, kein historischer Kurs geht verloren, der Folgelauf ist inkrementell.
- **Abnahme (Stichtag 17.12.2026, Produktionsdatenbank):** kein unbewertbarer Tag in beiden Depots und im Gesamtportfolio, alle Zeiträume
  berechenbar. Die Performanceberechnung ist unverändert; `tests/test_portfolio_history.py` (5 Fälle) und
  `tests/test_market_data_backfill.py` (Backfill bei erster Transaktion an einem Nichthandelstag) laufen fehlerfrei.
- Sicherungen vor den Importen: `C:\tools\Viper-AI\backup\pre-lyp6-ariva-20261217-140800` und `pre-m3b-vortageskurse-20261217-141301`.
  M3b ist abgeschlossen; die Backfill-Korrektur ist Teil von v1.4.3.

### M3c – ETF-Datentask: Aktualität und Zeitzone (P1; nach M3b)

**Aufgaben**
- Prüfen, warum der ETF-Datenstatus „veraltet“ zeigt, obwohl der letzte Lauf am 24.10.2026 um 11:09 erfolgreich war.
- Prüfen, warum für den Sonntag-11:00-Task der nächste Lauf am 25.10.2026 um 10:00 angezeigt wird.
- Datenzeitstempel, Aktualitätsberechnung, Task-Ergebnisse und Zeitzonenverarbeitung prüfen; Zeitpläne in Europe/Berlin einschließlich
  Sommer-/Winterzeit auswerten, UTC nur als interne Zeitbasis.
- Technischen Task-Erfolg und fachliche Datenaktualität sauber trennen; tatsächliche Ursachen beheben, keine kosmetischen Korrekturen.

**Abnahme:** Status und nächster Lauf des ETF-Tasks stimmen mit Daten und Zeitplan überein; wenige gezielte Tests.

**Ergebnis**
- **Nächster Lauf 10:00 statt 11:00:** `New-ScheduledTaskTrigger -At` legt die Startzeit mit festem Versatz an (`2026-10-16T11:00:00+02:00`).
  Die Aufgabenplanung hält damit die UTC-Zeit fest; nach der Umstellung auf Winterzeit am 25.10.2026 wäre der Task um 10:00 gelaufen
  (Fundamentals 09:00). Windows meldete das selbst so; die Anzeige war richtig, der Zeitplan falsch. Behoben in `Manage-TradingTasks.ps1`:
  Startzeiten werden ohne Versatz angelegt (Ortszeit Europe/Berlin), vorhandene Tasks werden umgestellt (heute: `viper-ai tasks deploy`; nur die
  Startzeit, Uhrzeit, Tage, Anmelde-Auslöser, Aktion und Einstellungen bleiben). In der Produktion waren die Startzeiten bei der Prüfung am
  24.10.2026 bereits ohne Versatz; der Probelauf meldet „unverändert“.
- Die integrierte Aufgabenverwaltung rechnet ausdrücklich in `Europe/Berlin` (APScheduler-Trigger und Scheduler mit dieser Zeitzone; UTC nur
  intern). Test: Sonntag 11:00 bleibt am 25.10.2026 11:00 MEZ und im Frühjahr 11:00 MESZ.
- **„veraltet“ trotz erfolgreichem Lauf:** Der Lauf vom 24.10. 11:09 war technisch und fachlich erfolgreich (fünf Datensätze geschrieben,
  Exitcode 0). Die Produktion zeigt den ETF-Datenstand deshalb als „älter“, nicht „veraltet“: Die iShares-Daten sind aktuell, die
  monatliche Invesco-Liste war beim Lauf älter als die Grenze von 45 Tagen, weil der Anbieter keine neuere geliefert hat; der Task hat sie
  richtig übernommen. „Veraltet“ zeigte die Test-Instanz auf Port 8790: Sie lief aus dem Repository-Checkout,
  der die privaten Dateien (`*_local.json`) neben dem Code sucht, während die Datenbank aus dem Runtime-Root kam; dort fehlten die ETF-Dateien,
  der Datenstand galt als fehlend. Die Web-Oberfläche meldet diese Mischung jetzt im Kopf als Hinweis, statt sie still anzuzeigen.
- Technischer Erfolg (Exitcode des Laufs) und fachliche Aktualität (Datenstand der Dateien) bleiben getrennt angezeigt: Spalte Status gegen
  Spalte Datenstand und die ETF-Tabelle mit Stand je Datensatz.

### M3d – Windows-Tasks per CLI verwalten (Vorgabe vom 24.10.2026, vor M6)

**Ergebnis**
- `viper-ai tasks list|deploy|edit|delete` ruft das bestehende `scheduler/Manage-TradingTasks.ps1` auf; das Skript ist auf die vier Aktionen
  `List`, `Deploy`, `Edit`, `Delete` vereinfacht (vorher `Status`, `Register`, `UpdateAction`, `FixTriggerTime`, `Enable`, `Disable`,
  `Remove`). Keine zweite Scheduler-Architektur, keine Datenbank: die Aufgabenplanung selbst ist der Speicher.
- `deploy` legt die sieben Tasks an und aktualisiert vorhandene (Aktion `C:\tools\Viper-AI\.venv\Scripts\pythonw.exe` mit Starter,
  Einstellungen, Startzeiten als Ortszeit, DST-fest); idempotent; ein mit `edit` geänderter Zeitplan und der Aktiviert-Zustand bleiben.
  `edit` ändert Zeitplan und aktiviert/deaktiviert, `delete` löscht einen oder alle VIPER-Tasks und weist fremde Namen ab, `list` zeigt
  Name, aktiviert, Zeitplan, nächsten Lauf und Aktion. Das Skript liegt jetzt auch im Paket (`viper_ai/scheduler`).
- Gefundener Fehler: Windows PowerShell 5.1 liefert die Startzeit eines neuen Triggers in UTC (`...Z`); sie wird jetzt in die Ortszeit
  umgerechnet statt den Versatz nur abzuschneiden.
- Test: echte Test-Tasks unter eigenem Präfix (`ViperTest-*`) anlegen, zweites `deploy` unverändert, `edit` (Zeit, deaktivieren),
  `list`, fremden Namen abweisen, alle löschen; Probelauf gegen die Produktions-Tasks: alle sieben „unveraendert“. Nicht produktiv ausgerollt.
- **Verhältnis zu M3a (überholt, M3a ist verworfen; `viper-ai tasks` ist der einzige Weg):** Beide Wege verwalten dieselben sieben Aufgaben. Solange die Produktion die Windows-Aufgabenplanung nutzt, ist
  `viper-ai tasks` der Weg dafür; die integrierte Aufgabenverwaltung (M3a) ersetzt ihn erst nach der Übernahme je Job. Welcher Weg
  dauerhaft gilt, ist deine Entscheidung; beide gleichzeitig aktiv zu lassen würde jeden Job doppelt ausführen.

### M6 – Web-Cutover und Qt-Ablösung (P1; nach M3, vorzugsweise nach M5)

**Aufgaben**
- Webfrontend als Standardstart für die lokale Installation unter `C:\tools\Viper-AI` setzen.
- Datenpfade, Start/Stop, Logs und vorhandene Scheduler-Prozesse prüfen.
- Qt erst nach bestätigter Funktionsparität aus dem normalen Installations- und Startpfad entfernen.
- README, ARCHITECTURE.md und ROADMAP.md im selben Änderungsschritt aktualisieren.

**Abnahme:** VIPER ist lokal vollständig im Browser bedienbar; kein Qt für den Regelbetrieb erforderlich. Der Qt-Cutover darf schon nach M3 erfolgen, wenn M4/M5 unabhängig weiterentwickelt werden.

**Ergebnis**
- Standardstart: `viper-ai-gui` (ohne Konsole) startet das Web-Frontend und öffnet den Browser; läuft VIPER schon, wird nur der Browser
  geöffnet. Die Desktop-Verknüpfung (Ziel `viper-ai-gui.exe`) behält ihr Ziel. Ohne Konsole gehen die Ausgaben nach `web.log`.
- Qt entfernt: `gui/app.py`, `gui/views/`, die Qt-Dienste (`mcp_client`, `chat_service`, `background`), `requirements-gui.txt` und die
  Qt-Tests. Das Paket `gui` behält nur die Qt-freien View-Modelle und Dienste, die das Web nutzt. Extra `gui` ist ein Alias von `web`, damit
  der bisherige Installationsbefehl weiter funktioniert. Der klassische Deploy liefert keine GUI mehr aus.
- Datenpfade, Start/Stopp und Logs geprüft: Datenbank und private Dateien über den Runtime-Root, Einstellungen in derselben Datei wie
  bisher, Scheduler damals im Web-Prozess (seit der Korrektur von M3a: Windows-Aufgabenplanung), Doppelstart verhindert.
- Prüfung: vollständige Suiten vor dem Entfernen der dauerhaften Testsuite grün; Installation aus dem Wheel in frischer venv geprüft (Standardstart liefert das Web auf der Root-Datenbank, Doppelstart nutzt die laufende Instanz, Upgrade lässt den Runtime-Root unverändert).
- **Produktion umgestellt am 24.10.2026** nach [docs/web.de.md, Abschnitt 6](docs/web.de.md#6-start-einstellungen-und-produktion):
  Version installiert, zwei additive Migrationen, Autostart, alle sieben Jobs nach einem erfolgreichen Lauf übernommen (Windows-Tasks
  deaktiviert, nicht gelöscht). Vorher gesichert: Datenbank und `sector_map_local.json` im Ordner `backup` des Roots.

### M7 – Task-Wahrheit in VIPER, Windows und Linux, Qt vollständig entfernt (Vorgabe vom 24.10.2026)

**Ziel:** VIPER hält die Definitionen der sieben Tasks und kann sie anzeigen, deployen, bearbeiten, aktivieren/deaktivieren, löschen und
manuell starten, unter Windows und Linux. Keine zweite Task-Wahrheit außerhalb VIPER, kein eigener Scheduler-Prozess, kein Qt.

**Ergebnis**
- `viper_ai/tasks/definitions.py`: die sieben Tasks mit unveränderten Skripten, Argumenten, Zeiten, Zeitlimits und Anmelde-Auslösern;
  Änderungen der Installation in `<root>/scheduler/tasks.json` (Zeitplan, aktiv, gelöscht). `manager.py`: deploy (idempotent, inkl.
  Aktiviert-Zustand, entfernt gelöschte), edit (Definition ändern, dann OS-Task), delete, restore, run (über den Scheduler), status mit
  Abweichungen. `windows.py`: Task-XML aus der Definition (Ortszeit ohne UTC-Versatz, `StartWhenAvailable`, `IgnoreNew`, Zeitlimit,
  angemeldeter Benutzer) über `Register-ScheduledTask`; `linux.py`: systemd-Benutzer-Units (`oneshot`-Dienst, Timer mit `OnCalendar` in der
  lokalen Zeitzone, `Persistent=true`, Markierung, nur eigene Dateien).
- CLI `viper-ai tasks list|status|deploy|edit|delete|restore|run` wählt das Backend nach Betriebssystem; die Web-Seite Aufgaben bearbeitet
  Zeitplan und Aktiv-Schalter, deployt, löscht, stellt wieder her und startet über dieselbe Verwaltung (keine PowerShell im Web).
  `scheduler/Manage-TradingTasks.ps1` ist entfernt.
- Pfade: `runtime_paths.py` kennt die Standards je Betriebssystem (Windows `C:\tools\Viper-AI`, Linux `~/.local/share/viper-ai`),
  Task-Zustand und Einstellungsordner; kein anderes Modul enthält einen Windows-Pfad.
- Qt vollständig entfernt: Ordner `gui/` aufgelöst (View-Modelle und Dienste nach `viper_ai/shared`, `task_service.py` aufgegangen in
  `viper_ai/tasks`), Extra `gui` und Entry Point `viper-ai-gui` entfernt (Standardstart `viper-ai-start` / `viper-ai start`), Einstellungen
  ohne die Felder der Qt-GUI im neuen Ordner `VIPER-AI` (der frühere `TradingAgentGui` wird nur noch gelesen).
- Prüfung (gezielte Tests, nicht dauerhaft): sieben Definitionen; Windows mit echten Test-Tasks (`ViperTest-*`): anlegen, zweiter Deploy
  unverändert, Edit in der Aufgabenplanung sichtbar, externe Änderung wird zurückgesetzt, Delete entfernt den Task, Startzeiten ohne Versatz;
  Linux (WSL Debian, echtes systemd): Units anlegen, idempotent, Edit, externe Änderung, Delete; Web-Endpunkte gegen die Verwaltung; keine
  Qt-Importe, kein PySide/APScheduler im Paket; pip-Installation in frischer venv (`pip check` ok); plattformneutrale Module unter Linux
  importierbar. Probelauf gegen die Produktions-Tasks: einzige Abweichung ist „Aktiviert“.
- Screenshots der Web-Oberfläche mit einer Demo-Datenbank (erfundene Werte) in `docs/images`, eingebunden in `docs/web.*.md`.
- **Produktion umgestellt am 24.10.2026** (Commit `708515b`, Windows-Aufgabenplanung als Backend).

## Nach v1.0.0

Offen, nicht Teil von v1.0.0:

- Produktion auf das Paket v1.2.2 aktualisieren (installiert ist v1.2.1, die transitiven Pakete sind seit 11.12.2026 bereits angehoben), reguläres Paketupdate ohne Migration: [CHANGELOG.md, 1.2.2 „Upgrade“](CHANGELOG.md#122---2026-12-11). Nur nach separater Freigabe.
- Linux-Backend bisher nur unter WSL Debian mit systemd geprüft, nicht im Dauerbetrieb.
- Tabellen `scheduled_job` / `job_run` des verworfenen M3a liegen ungelesen in der Produktionsdatenbank; kein Schema-Rückbau geplant.
- Stammdatenpflege (Seite Stammdaten, `update_security_master`, `lookup_security_master`, kontrollierter Yahoo-Symbolwechsel, Protokoll `security_master_change`): released mit v1.2.0; in der Produktion seit 11.12.2026 installiert und migriert. Ein von Yahoo gemeldeter, eindeutig bestätigter Split lädt die Historie automatisch neu; eine neue SEC-CIK wird gegen die SEC-Tickerliste geprüft. Offen: eine nicht bestätigte Reihenabweichung bleibt eine manuelle Entscheidung über die Seite Stammdaten und wird erst nach 5 Tagen ohne Kurs als „nicht aktuell“ markiert; Splits werden nicht automatisch in `corporate_action` übernommen (Positionen weiterhin über `Manage-TradingCorporateActions.py`); Sektor-Datei und Datenbank sind nicht atomar (Teilerfolg wird ausgewiesen).
- **Datenqualität, separat von v1.3:** Der Fundamentals-Lauf vom 16.12.2026 meldete einen fehlgeschlagenen TSM-IR-Parser, obwohl der isolierte Gesamtlauf mit Exitcode 0 endete. Der ETF-Refresh meldete zuletzt `NOT_THE_FUND` (keine Überlappung mit 505 gespeicherten Equity-Zeilen), ebenfalls bei erfolgreich abgeschlossenem Scheduler-Lauf. Beide Befunde erfordern eine fachliche Quellen-/Parserprüfung, aber keine Scheduler-Änderung und keine automatische Datenkorrektur.

### Technische Wartung für die nächste funktionale Version

- **pypdf 7.x:** Migration auf eine dann aktuelle, geeignete und sicherheitsgepflegte 7.x-Version (keine Zielversion vorab festlegen). Breaking Changes prüfen,
  den IR-Import (`Backfill-TradingFundamentalsIR.py`, HENSOLDT und TSMC) und das Entschlüsseln der AES-verschlüsselten Berichte (leeres Benutzerpasswort) nachprüfen.
- **FastAPI:** gezieltes Update auf mindestens die Version, die die Kompatibilität mit der eingesetzten OpenTelemetry-Version sicherstellt (Stand 11.12.2026:
  0.165.2 behebt die Logging-Kompatibilität mit OpenTelemetry 1.46; `mcp` bringt `opentelemetry-api` 1.46.1 mit, gepinnt ist `fastapi==0.162.0`). Den aktuellen Stand
  bei der Umsetzung erneut prüfen. Der offene Dependabot-Gruppen-PR #12 (Pydantic 2.14.4, FastAPI 0.165.2, LangGraph 1.2.25, Checkpoint-SQLite 3.1.3; ersetzt #7)
  ist zurückgestellt; keines der vier Updates ist sicherheitsbedingt (Prüfung 11.12.2026).
- **Security Release v1.2.2 (veröffentlicht 11.12.2026):** Fehlerantworten des Webs geben keine rohen technischen Details mehr aus (Task-Start,
  PowerShell-/systemctl-Ausgaben, Depot-Schreibfehler, Betriebssystem-Dateifehler; Anlass CodeQL `py/stack-trace-exposure` #5–#11, Details nur im Log).
  Sicherheits-Mindestversionen in `pyproject.toml`: `opentelemetry-api>=1.45.2,<1.46`, `langsmith>=0.16.11`, `langgraph-sdk>=0.4.16` (meteorjson statt orjson).
  Die Produktions-venv hat diese Pakete bereits seit 11.12.2026 (pip 26.3.1, orjson entfernt; Sicherung `backup\update-deps-20261211-130351`).
  Bewusst verbleibend: Fachmeldungen von VIPER (Validierung, fehlendes Skript, Laufzeit-Root) und die Fehlertexte der MCP-Fassade (`"error": str(exc)`).
- **meteorjson ist eine Übergangslösung:** Fork von orjson durch Trail of Bits, Sicherheitskorrekturen angekündigt bis 31.05.2027. **Spätestens im April 2027
  prüfen**, ob langsmith/langgraph-sdk (und Checkpoint-SQLite ab 3.2.0) eine sicherheitsgepflegte JSON-Implementierung nutzen (gepflegtes orjson, Standardbibliothek
  oder pydantic_core) und die Mindestversionen entsprechend anpassen. Keine eigene JSON-Bibliothek.
- **Nächste funktionale Version (nicht v1.2.2):** FastAPI ≥ 0.165.2 zusammen mit OpenTelemetry 1.46 (dann die Obergrenze `<1.46` entfernen), Checkpoint-SQLite 3.2.0,
  Pydantic- und LangGraph-Update, pypdf 7.x; PR #12 nicht pauschal übernehmen.
- **Weitere Abhängigkeiten:** keine vorsorglichen Updates ohne konkreten Sicherheits-, Kompatibilitäts- oder Funktionsbedarf.

## Minimaler Prüfungsumfang

- Konsistenz zentraler Depot-/Performancewerte zwischen Engine und API.
- Ein vollständiger realer Dashboard- und Qt-Ersatz-Workflow.
- Ein vollständiger Reasoning-Analysefall mit Evidenz und gespeicherter Historie.
- Datenbestand und Startverhalten beim Cutover.

Keine pauschale Testquotenvorgabe, keine neue umfangreiche Testinfrastruktur.

## Nicht Bestandteil dieser Roadmap

- Vollständiger Parqet-Nachbau.
- Migration der VIPER-Fachlogik nach REAPER.
- Gemeinsame universelle Agenten-Orchestrierung für REAPER und VIPER.
- Microservices, Kubernetes, Message-Broker oder neue Datenbank ohne nachgewiesenen Bedarf.
- Automatische Handelsausführung allein durch LLM-Entscheidungen.

## Pflege

Bei Abschluss jeder Etappe: Abnahmeergebnis, tatsächlich geänderte Module, offene Punkte und README/Architektur dokumentieren. Status erst nach Prüfung auf „erledigt“ setzen.
