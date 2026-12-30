# VIPER-AI – Architektur

**Stand:** 2026-12-24
**Stand:** VIPER-AI v1.13.0

Dieses Dokument beschreibt die Gesamtarchitektur, den tatsächlichen Ist-Stand und das Ziel der Roadmap ([ROADMAP.md](ROADMAP.md)).
Abschnitt 2 beschreibt nur, was im Code existiert; Abschnitte 3 bis 6 beschreiben das Ziel und sagen jeweils, was davon umgesetzt ist.
Die Detailreferenz der Engine (Module, Schwellenwerte, MCP-Tools, Schema, Produktionspfade) bleibt
[docs/trading-agent-architecture.de.md](docs/trading-agent-architecture.de.md); dieses Dokument wiederholt sie nicht.

Die Einstellung Sprache steuert Server (`viper_ai/shared/i18n.py`), Engine (`tools/trading/engine_i18n.py`) und Browser (`web/static/js/i18n.js`). Deutsche Originaltexte sind Schlüssel in `viper_ai/shared/en.json`. Zahlen, Daten, Hilfe und neue KI-Antworten folgen der Sprache. Bestehende Chats und Analysen behalten ihre Sprache.
Ollama und Basalt laufen lokal (optionaler BASALT_API_KEY). Bei OpenAI und Anthropic verlassen Fragen und Werkzeugergebnisse den Rechner. Schlüssel können im Einstellungs-Anbieterbereich hinterlegt werden (`viper_ai/shared/services/credentials.py`, außerhalb der `settings.json`); eine Umgebungsvariable (OPENAI_API_KEY bzw. ANTHROPIC_API_KEY) hat weiterhin Vorrang.

## Stand v1.0.0

- Webfrontend (FastAPI auf 127.0.0.1, HTML/CSS/JavaScript) ist die einzige Oberfläche; kein Qt, kein PySide, kein Paket `gui`.
- Kein APScheduler und kein eigener Scheduler-Prozess. Die Task-Wahrheit liegt in VIPER (`viper_ai/tasks`); Windows-Aufgabenplanung und
  systemd-Benutzer-Timer sind nur Backends, die die Tasks ausführen (Abschnitt 4.3).
- Unterstützt: Windows (Runtime-Root `C:\tools\Viper-AI`) und Linux (`~/.local/share/viper-ai`).
- Reasoning auf LangGraph, Ergebnisse und Checkpoints in der Trading-Datenbank (Abschnitt 4.4). Keine Orderausführung.
- MCP-Server mit serverseitigen Tool-Profilen; Profil `read` mit den 25 READ-Tools (v1.13.0).
- Seit v1.13.0: Benchmarking (`tools/trading/benchmarking.py`, additive Tabelle `benchmark_assignment` mit datierten Zuordnungen je Depot,
  Scope 0 = konsolidierte Sicht). Depotrendite aus `portfolio_history`, Risiko aus `portfolio_risk_profile`, Beiträge aus `investment_review`.
  Referenz in EUR mit historischen Wechselkursen, Rückführung auf die Zielgewichte je gemeinsamem Intervall, Wechsel zum Schlusskurs.
  Keine Interpolation; Lücken über sieben Tage verhindern den Vergleich. Web `/api/benchmark(s)`, MCP READ `get_benchmark`.
- Seit v1.5.0: Portfolio Construction (`tools/trading/portfolio_construction.py`, Abschnitt 4.3) und Windows-Installer mit frei wählbarem
  Installationsordner, der zugleich Runtime-Root ist (Abschnitt 4.3, Runtime-Root).
- Seit v1.6.0: Investment Monitoring (`tools/trading/thesis_monitor.py`, `fundamental_monitor.py`, `portfolio_monitor.py`, `event_monitor.py`,
  `revaluation_trigger.py`, Aggregation `monitoring_cockpit.py`) als reine Leseschicht über bestehende Analysen; keine neue Tabelle, keine
  zweite Engine, keine Order (Abschnitt 4.3).
- Seit v1.7.0: Investment Review (`tools/trading/investment_review.py`, Aggregation `review_cockpit.py`) als rückblickende Leseschicht über
  vorhandene Transaktionen, `analysis_case`-Analysen und Monitoring-Befunde; keine neue Tabelle, keine zweite Engine, keine Order
  (Abschnitt 4.3).
- Seit v1.8.0: Investmentstrategie je Depot (`tools/trading/depot_strategy.py`, additive Tabelle `depot_strategy`), manuelle
  Transaktionsverwaltung über die bestehende Import-Pipeline (`tools/trading/manual_transactions.py`) und Anwenderhandbuch DE/EN
  (`docs/handbook/`, im Paket `viper_ai.handbook`, Web-Seite Handbuch); keine zweite Strategie-, Bewertungs- oder Buchungslogik (Abschnitt 4.3).
- Seit v1.10.0: Datenpflege ohne Parqet: Seite Kapital (Cash, Split, Broker-Abgleich), Anfangsbestand als `TRANSFERIN` mit Herkunft,
  tabellarische Mehrfacherfassung über `manual_transactions.create` und universeller CSV-Import (`universal_import`) auf das kanonische
  Schema; keine Schemaänderung, keine zweite Import- oder Buchungslogik (Abschnitt 4.3).
- Seit v1.11.0: Watchlist-Tabelle mit Kurs, Bewertung und Risiko (`tools/trading/watchlist_metrics.py`, nur lesend; GUI-Aktion
  `set_watchlist_target_entry` für den Wunschkurs) und KI-Anbieter als Einstellung (`viper_ai/shared/services/llm_client.py`: Ollama, Basalt,
  OpenAI, Anthropic; API-Schlüssel nur aus der Umgebung). Keine Schemaänderung.

## 1. Architekturentscheidung

VIPER-AI bleibt eine eigenständige lokale Single-User-Trading-Plattform. Die frühere Qt-Oberfläche ist durch ein lokales Webfrontend ersetzt (M6). Die Python-Trading-Engine bleibt fachlicher Kern. Zusätzlich erhält VIPER eine eigene, auf Marktanalyse und Investmententscheidungen ausgerichtete Reasoning-Orchestrierung.

REAPER-AI ist weder Laufzeitvoraussetzung noch Orchestrierungs-Framework für VIPER. Einzelne technisch neutrale Konzepte oder Implementierungen (z. B. Modellanbindung, MCP-Adapter, Protokollierung) können nach Prüfung übernommen werden.

## 2. Ausgangsstand v0.6.0 (historisch)

Abschnitt 2 beschreibt den Ausgangsstand v0.6.0 vor dem Umbau (Grundlage von M0); den Stand v1.0.0 nennen die Umsetzungsstände in Abschnitt 4.

### 2.1 Module und Datenflüsse

```text
Windows Task Scheduler (7 Tasks, pythonw + Run-TradingTask.py)
  │  Backfill-* / Discover / Collect / Refresh-TradingEtfData  (Yahoo, EZB, SEC, RSS, iShares/Invesco)
  ▼
SQLite <root>\data\trading.db  +  private *_local.json  +  Reports (candidate-discovery, market-intelligence)
  ▲ lesend (mode=ro)                                  ▲ schreibend nur über explizite Aktionen
  │                                                   │
Trading-Engine tools/trading/  (analysis_engine, decision_engine, trading_orchestrator, portfolio_action_planner,
  │                             sector_overview, effective_exposure, transaction_import, watchlist_admin, ...)
  ▼
Fassade mcp-tools/trading_sqlite.py: Klasse Tools (Policy tool_policy.py: 38, 25 READ, 13 ACTION)
  ├── MCP-Server server.py (stdio; Profile read / gui / admin)  →  MCP-Clients (LLM-Frontends)
  └── Qt-GUI gui/ (PySide6)  über einen eigenen MCP-Kindprozess (Profil gui)
        ├── View-Modelle gui/viewmodels/  (reine Formatierung, Qt-frei)
        ├── Tasks: gui/services/task_service.py  (PowerShell → Task Scheduler, Qt-frei)
        └── Chat:  viper_ai/shared/services/llm_client.py + tool_loop.py (konfigurierter Anbieter, nur READ-Tools, Qt-frei)
```

`<root>` ist `VIPER_TRADING_ROOT` (Produktion `C:\tools\Viper-AI`). Paket `viper_ai` (pip): `tools/trading` → `viper_ai.app`,
`mcp-tools` → `viper_ai.mcp`, `gui` → `viper_ai.gui`. (Stand v0.6.0; seit v1.0.0 ist Qt entfernt und `gui/` aufgelöst, siehe Abschnitt 4.1 und 4.3.)

### 2.2 Kopplung von Oberfläche und Fachlogik

- Die Qt-GUI enthält keine Fachlogik und keinen Datenbankzugriff. Jeder Wert kommt aus einem Tool der Fassade; die View-Modelle formatieren nur.
- Die einzige Kopplung an Qt liegt in `gui/views/`, `gui/app.py`, `gui/services/mcp_client.py` (QThread), `chat_service.py` und `background.py`.
- Qt-frei und wiederverwendbar: `gui/viewmodels/*`, `gui/services/settings.py`, `task_service.py`, `task_model.py`, `ollama_client.py`,
  `tool_loop.py`, `tool_policy.py`.
- Die Fassade `Tools` lädt die Engine-Module selbst (`_load_runtime_trading_module`) und kann im eigenen Prozess aufgerufen werden;
  der MCP-Server ist nur ein Adapter darüber.

### 2.3 Lücken für das Web

Keine der bestehenden Schnittstellen liefert Transaktionen, Kursverläufe oder einen Depotverlauf; die Qt-GUI zeigt sie nicht. Diese
Funktionen gibt es im Code nicht und sie werden deshalb neu, aber als rein lesendes Engine-Modul gebaut (nicht in der API):
`tools/trading/portfolio_history.py` (seit M1).

### 2.4 Berechnungskonventionen

| Größe | Regel im Code |
|---|---|
| Depotwert (EUR) | `analysis_engine.build_portfolio_context`: je offener Position Stück × letzter `market_snapshot`-Preis × EZB-Kurs; fehlt eine Bewertung, wird kein Gesamtwert gebildet (kein Teilnenner) |
| FX | `fx_resolver.resolve_fx_rate`: direkte EUR-Paare der EZB; zwei andere Währungen nur über EUR trianguliert (`SOURCE → EUR → TARGET`, beide EUR-Kurse vom selben EZB-Tag, Quelle `ECB via EUR`), Kurs am oder vor dem Stichtag, höchstens 5 Tage alt (`fx_max_age_days`); `GBp` = 0,01 GBP |
| Marktdaten | höchstens 5 Tage alt (`market_data_max_age_days`); Tagesänderung = `close / previous_close - 1` der beiden letzten Tagesbalken |
| Einstandswert | `transaction_import._rebuild_position`: Durchschnittskostenmodell; BUY/TRANSFERIN erhöhen um Betrag + Gebühren + Steuern, SELL/TRANSFEROUT senken anteilig; Splits über `corporate_action` |
| Realisierter Gewinn | `positions.realized_gain` (persistiert, Herkunft teils Parqet) |
| Historische Zeitreihen | Transaktionen in EUR; ein EUR-Depotwert eines Tages braucht für jede gehaltene Position einen Tageskurs und einen EZB-Kurs dieses Tages (höchstens 5 Tage alt) |

## 3. Zielbild (mit v1.0.0 umgesetzt)

```text
Browser (lokal)
┌──────────────────────────────────────────────────────────────┐
│ VIPER Web-UI                                                 │
│ Dashboard | Portfolio | Watchlist | Analysen | Intelligence │
│ Prozesse | Einstellungen                                     │
└─────────────────────────────┬────────────────────────────────┘
                              │ REST / bei Bedarf SSE
┌─────────────────────────────▼────────────────────────────────┐
│ Python / FastAPI                                             │
│ API, UI-Datenmodelle, Auftragsannahme und Statusmeldungen    │
└──────────────┬───────────────────────────────┬───────────────┘
               │                               │
┌──────────────▼─────────────────┐ ┌──────────▼────────────────┐
│ Bestehende VIPER Trading-Engine│ │ VIPER Reasoning           │
│ Kurse, Portfolio, FX, Risiko,  │◄┤ Orchestrierung            │
│ Performance, Strategien        │ │ Hypothesen, Evidenz,       │
│ Task-Definitionen → OS-Backend │ │ Abwägung, Wiedervorlage   │
└──────────────┬─────────────────┘ └──────────┬────────────────┘
               │                              │
┌──────────────▼──────────────────────────────▼───────────────┐
│ Bestehende SQLite-Datenhaltung + getrennte Analysezustände │
└──────────────────────────────────────────────────────────────┘
```

Dies ist eine logische Darstellung; es werden keine getrennten Prozesse oder Dienste vorgeschrieben.

## 4. Komponenten und Verantwortlichkeiten

### 4.1 Webfrontend

- **Technik:** schlankes HTML/CSS/JavaScript ohne verpflichtendes großes SPA-Framework.
- **Dashboard:** Depotwert, Gewinn/Verlust, Depot-/Kapitalentwicklung, Allokation, Top-/Flop-Positionen.
- **Portfolio:** Positionen, Einzelwerte, Transaktionen, Zeitreihen, relevante Performancekennzahlen und Datenstand.
- **Watchlist:** beobachtete Titel, Kurs-/Bewertungsdaten und Beobachtungsstatus.
- **Analysen:** bestehende Trading-Engine-Ergebnisse.
- **Intelligence:** Investmentthesen, Annahmen, Evidenz, Empfehlungen und Analysehistorie (umgesetzt in M5).
- **Risiko & Szenarien:** Risikoprofil, Drawdown, Risikobeiträge, Währungsexposure, konfigurierbare Stressszenarien, historische Stressphasen und Abweichungen von der Depotstrategie (v1.9.0, nur lesend, Simulation).
- **Prozesse:** laufende Aufgaben, Status, Ereignisse und bei Bedarf Diagnosedetails.
- **Einstellungen:** bereits vorhandene Konfiguration und Betriebsfunktionen.

Charts nach praktischem Bedarf: TradingView Lightweight Charts für Finanzzeitreihen, Apache ECharts für Dashboard-Visualisierungen; native Tabellen zunächst bevorzugen, Tabellenbibliothek nur bei echtem Bedarf.

Das Webfrontend berechnet weder Portfolio-Performance noch Investmententscheidungen selbst.

**Umsetzungsstand (M2):** `web/static` mit ES-Modulen ohne Build-Schritt (`js/core.js` für Abruf, Formatierung und Tabellen, eine Datei
je Seitengruppe); Dashboard, Portfolio, Positionsdetail und Transaktionen. Tabellen und Texte des Desktop-Dashboards kommen als JSON der
bestehenden View-Modelle (`web/views.py`), damit Wortlaut und Reason-Code-Texte gleich bleiben.

**Umsetzungsstand (M6, vervollständigt 24.10.2026):** Das Web ist die einzige Oberfläche; Standardstart `viper-ai-start` (ohne Konsolenfenster)
bzw. `viper-ai start`, mit Konsole `viper-ai-web`. Qt ist vollständig entfernt: kein PySide, kein Extra `gui`, kein `viper-ai-gui`, kein Ordner
`gui/`. Die View-Modelle und Dienste, die das Web nutzt, liegen in `viper_ai/shared` (`viewmodels`, `services`); die Einstellungen im
Einstellungsordner aus `runtime_paths` (Windows `%LOCALAPPDATA%\VIPER-AI`, Linux `~/.config/viper-ai`).

**Umsetzungsstand (M3):** alle Seiten der Qt-GUI (Planner, Watchlist mit Aktionen, Sektoren, Tasks, Import, Chat, Einstellungen).
`web/pages.py` bildet die Handler von `gui/app.py` eins zu eins nach (gleiches Tool, gleiche Argumente, gleiche Reihenfolge der
Schreibschritte). Der Chat (`web/chat.py`) nutzt den Tool-Loop der GUI und streamt per SSE (einziger SSE-Bedarf bisher); Task-Läufe
werden per Abfrage alle 3 Sekunden verfolgt.

### 4.2 API-Schicht

FastAPI stellt vorhandene Berechnungen bereit, bündelt UI-Daten und nimmt Benutzeraufträge entgegen. REST dient regulären Abfragen und Aktionen. Server-Sent Events sind für einseitige Status-/Ereignisströme vorgesehen; keine Live-Infrastruktur ohne konkreten Bedarf.

API-Endpunkte werden aus dem Bestand abgeleitet, nicht durch eine umfangreiche vorsorgliche Schnittstellenspezifikation.

**Festgelegt in M0:** Die API ruft die Fassade `trading_sqlite.Tools` im eigenen Prozess auf (kein MCP-Kindprozess) und lässt nur zu,
was die Qt-GUI darf: READ-Tools und `GUI_ACTIONS` aus `tool_policy.py`. Tabellen werden mit den bestehenden View-Modellen aufbereitet.

**Umsetzungsstand (M1):** `web/app.py` und `web/engine.py`, Endpunkte in [docs/web.de.md](docs/web.de.md#3-api). Der Server hört nur auf
127.0.0.1; ein schreibender Aufruf wird nur mit `Host` `127.0.0.1:<Port>` / `localhost:<Port>` dieses Servers und, falls vorhanden, dem
passenden `Origin` `http://127.0.0.1:<Port>` / `http://localhost:<Port>` angenommen, sonst 403 (verhindert, dass eine fremde Webseite oder
ein umgebogener Hostname eine Aktion auslöst). Bewusst kein Login, keine Benutzer, keine Tokens. Der Orchestrator wird 60 Sekunden zwischengespeichert. SSE ist noch nicht nötig.

### 4.3 Trading-Engine

Bestehende Funktionen für Marktdaten, Währungen, Depot-/Transaktionsdaten, Bewertung, Performance, technische bzw. fundamentale Analysen und Strategien bleiben dort, wo sie sich heute fachlich bewährt haben. Schnittstellen sollen von Qt entkoppelt werden, ohne Berechnungslogik zu duplizieren.

Deterministische, zeitgesteuerte Aufgaben (z. B. Datenaktualisierung) laufen als VIPER-Tasks über den Scheduler des Betriebssystems. Nicht jede Kursaktualisierung erfordert ein LLM.

**Umsetzungsstand (Korrektur von M3a, 24.10.2026):** Der in M3a eingeführte integrierte Scheduler (APScheduler im Web-Prozess, Jobs und
Läufe in `scheduled_job` / `job_run`, Übernahme der Windows-Tasks) ist verworfen und entfernt; ebenso `scheduler/Manage-TradingTasks.ps1`,
das die sieben Tasks selbst festschrieb. Es gibt genau eine Task-Wahrheit, und die liegt in VIPER:

```
viper_ai/tasks/definitions.py  (sieben Tasks: Name, Skript, Argumente, Zeitplan, aktiv, Zeitlimit, bei Anmeldung)
  + <root>/scheduler/tasks.json (Änderungen dieser Installation)
        │  viper_ai/tasks/manager.py  (deploy, edit, delete, restore, run, status – für CLI und Web)
        ├──> Windows-Aufgabenplanung   viper_ai/tasks/windows.py  (Task-XML aus der Definition, Register-ScheduledTask)
        └──> systemd-Benutzer-Timer    viper_ai/tasks/linux.py    (viper-<task>.service + .timer)
```

Die Betriebssystem-Scheduler sind nur Deployment-Ziele: Sie führen die Tasks aus (VIPER hat keinen eigenen Scheduler-Prozess und startet
nie selbst einen Job), halten aber keine eigene Wahrheit. `deploy` ist idempotent und überträgt Aktion, Pfade, Zeitplan, Einstellungen und
den Aktiviert-Zustand; eine Änderung direkt im Scheduler wird als Abweichung angezeigt und beim nächsten `deploy` überschrieben. Die Adapter
enthalten keine Fachlogik, nur die Übersetzung in das jeweilige Format (lokale Ortszeit ohne UTC-Versatz bzw. `OnCalendar` in der lokalen
Zeitzone, Nachholen verpasster Läufe, kein zweiter gleichzeitiger Lauf, Zeitlimit). CLI (`viper-ai tasks list|status|deploy|edit|delete|restore|run`)
und Web-Seite Aufgaben arbeiten gegen dieselbe Verwaltung; im Web gibt es keine PowerShell-Logik mehr. LangGraph bleibt den KI-Analysen vorbehalten.

**Portfolio Construction (v1.5.0):** `tools/trading/portfolio_construction.py` setzt nur vorhandene Bausteine zusammen und rechnet keine
eigene Bewertung: Depotkontext und Kapitalzustand (`portfolio_action_planner`, `capital_state`), Sektor- und Firmenexposure
(`sector_overview`, `effective_exposure`), Korrelation (`portfolio_risk`), Qualität und Bewertung (Analyse-Snapshots).
`build_composition` beschreibt die Zusammensetzung des Depots aus `portfolio_scope`; `apply_changes` wendet Kauf, Verkauf und Cash-Änderung
auf eine Kopie des Kontexts an (Kaufprüfung mit `RiskBook.assess` und den Kapitalregeln des Planers, Verkauf netto nach dessen
Steuerschätzung); `build_portfolio_construction` vergleicht bis drei Varianten mit dem Ausgangszustand. Befunde nennen eine bestehende Grenze
und den Wert; es gibt keine Punktzahl, keine Rangfolge und keine Order. Zugänge: READ-Tool `get_portfolio_construction` (Web-Seite
Portfolio-Konstruktion, Chat) und der Abschnitt `construction` im Risiko-Kontext der Intelligence-Analyse.

**Investment Monitoring (v1.6.0):** `tools/trading/thesis_monitor.py`, `fundamental_monitor.py`, `portfolio_monitor.py`, `event_monitor.py`
und `revaluation_trigger.py` sind reine Leseschichten über vorhandene Analysen: Sie vergleichen den aktuellen Stand mit dem letzten
Analyse-Fingerprint (`viper_reasoning`), erkennen fachlich relevante Veränderungen und kennzeichnen den Anlass für eine Neubewertung —
ohne zweite Bewertungs-, Risiko- oder Reasoning-Engine. `monitoring_cockpit.py` aggregiert die sieben Blöcke für den MCP-Reader
(`get_monitoring_cockpit`, Profil `read`) und die Web-Seite Monitoring (`/api/views/monitoring`, `web/static/js/monitoring.js`). Keine
neue Tabelle, keine Order, kein Hintergrund-LLM-Lauf.

**Investment Review (v1.7.0):** `tools/trading/investment_review.py` stellt die tatsächlich getroffenen Entscheidungen je Wertpapier und Depot
wieder (Transaktionen gegen die vorausgehenden `analysis_case`-Analysen und die Strategie-/Swing-Zuordnung), vergleicht Ursprungsthese,
Gegenthese und spätere Neubewertungen und trennt Entscheidungsqualität vom späteren Ergebnis. Es wiederverwendet die vorhandenen
Performance-, Monitoring- und Konstruktionsfunktionen; keine zweite Bewertungs-, Risiko- oder Reasoning-Engine, keine neue Tabelle, keine
Order. `review_cockpit.py` aggregiert die Blöcke für den MCP-Reader (`get_investment_review_cockpit`, `get_investment_review`, Profil `read`)
und die Web-Seite Review (`/api/views/review`, `web/static/js/review.js`). Historische Datenlücken werden als solche ausgewiesen.
Seit v1.7.1 ist die Positionsfolge eine vollständige Wiederholung der Historie je Depot und Wertpapier mit `apply_cost_basis` und den
Split-Faktoren; die Positionsperformance ist `portfolio_history.portfolio_history()` für genau diese Position (Fremdwährung zum EZB-Kurs des
Transaktionstags, Tage ohne Kurs als unbekannt benannt). Analysefälle zählen nur abgeschlossen, zum Transaktionstag verfügbar und depotpassend.

**Depotstrategie (v1.8.0):** `tools/trading/depot_strategy.py` liefert je Depot die bestehende `StrategyConfig` mit den eigenen Werten der Tabelle
`depot_strategy` (NULL = Standardwert; Migration `Migrate-TradingDepotStrategy.py`) sowie Anlageziel, Horizont, Ausrichtung und Grundsätze als Text.
`config_for(conn)` folgt dem Depotkontext der Verbindung; die Gesamtsicht wird zusammengesetzt (Reserve = Summe, Anteile und Grenzen nach
Depotwert gewichtet, Anzahl Nachkäufe = Minimum, externe Finanzierung nur, wenn jedes Depot sie erlaubt). Verwender: `trading_orchestrator`,
`capital_state`, `investment_decision_support`, `portfolio_construction`, `sector_overview`, `portfolio_monitor`, `viper_reasoning`, Monitoring- und
Review-Cockpit, READ-Werkzeug `get_depot_strategy`, Web `/api/depot-strategy`. Die Strategiezuordnung einzelner Wertpapiere (`strategy_assignment`)
bleibt davon getrennt.

**Manuelle Transaktionen (v1.8.0):** `tools/trading/manual_transactions.py` erzeugt aus einem Formular eine Buchung und schickt sie durch die
Import-Pipeline (`transaction_import`, Adapter `manual`): Vorschau auf einer In-Memory-Kopie, Schreiben mit Durchschnittskosten, Strategie- und
Kampagnenabgleich. Steueraufteilung, Devisenkurs, Nettobetrag, Referenz und Notiz liegen in den JSON-Notizen der Transaktion (keine
Schemaänderung). Korrektur und Storno rechnen Bestand, Einstand und die realisierten Ergebnisse aller späteren Verkäufe neu; die Depot-Historie
liest die geänderten Transaktionen direkt. Web `/api/manual-transactions*`, Seite Transaktionen. Keine Broker-Anbindung, keine Order.

**Datenpflege und universeller Import (v1.10.0):** Alle Wege enden in der vorhandenen Import-Pipeline. Die Mehrfacherfassung
(`manual_transactions.batch`) bucht jede Zeile über `create`, prüft auf einer In-Memory-Kopie und stellt bei einem Fehler auf der echten
Datenbank den Stand davor wieder her. `tools/trading/universal_import.py` liest beliebige CSV-Dateien (Kodierung, Trennzeichen, Zahlen- und
Datumsformat je Spalte, Zuordnung von Spalten und Arten, Profile in `import-profiles.json` im App-Ordner) und schreibt aus den gültigen
Zeilen eine kanonische Datei für `CANONICAL_ADAPTER`; Unbekanntes wird nie geraten, Ein-/Auszahlungen, Splits und Stornos nie importiert.
Ein Anfangsbestand ist ein `TRANSFERIN` mit Herkunft `opening_takeover` in den Notizen; `portfolio_history` bewertet ihn als Zufluss zum
Marktwert des Stichtags. Cash und Splits laufen über `Manage-TradingCapitalState.record_cash` und
`Manage-TradingCorporateActions.split_and_rebuild`. `tools/trading/broker_reconciliation.py` vergleicht den Depotauszug (Stück, Einstand,
Cash) mit `portfolio_position` und `capital_state` und nennt mögliche Doppelerfassungen, nur lesend. Web Seite Kapital, `/api/capital-state`,
`/api/corporate-actions*`, `/api/reconciliation`, `/api/manual-transactions/batch`, `/api/import/universal/*`, `/api/import/profiles`,
`/api/import/template`.

**Handbuch (v1.8.0):** Markdown in `docs/handbook/de|en` mit Bildern in `docs/handbook/images`; eine Quelle für Repository und Weboberfläche.
Das Paket enthält es als `viper_ai.handbook`; `web/app.py` stellt es unter `/handbook` bereit, `web/static/js/handbook.js` rendert es (Inhalt,
Suche, DE/EN, Hilfe-Knopf je Seite).

**Runtime-Root:** Eine Quelle für alle Startwege und Betriebssysteme: `tools/trading/runtime_paths.py` (Standard Windows `C:\tools\Viper-AI`,
Linux `$XDG_DATA_HOME/viper-ai` bzw. `~/.local/share/viper-ai`; Override `VIPER_TRADING_ROOT`). Seit v1.5.0 gilt dazwischen der
Installationsordner des Windows-Installers: Er liegt über `sys.prefix` (`<Ordner>\.venv`) und ist an der Markierung
`viper-ai-install.json` erkennbar; Reihenfolge `VIPER_TRADING_ROOT` > Installationsordner > Standard. Die Task-Prüfung vergleicht mit
derselben Reihenfolge. Web-Einstellungen, MCP-Server (`server.py`,
`viper-ai-mcp`, Valve der Fassade), Tasks und Skripte leiten Root, Datenbank, Logs, Task-Zustand und Einstellungsordner daraus ab;
ausdrückliche Overrides (`--db`, `TRADING_DB_PATH`, gespeicherte Einstellungen) haben Vorrang. Kein anderes Modul enthält einen
Windows-Pfad (`viper_ai/runtime.py` findet nur die Code-Ordner der Installation).

### 4.4 Reasoning-Orchestrierung – eigenständig für VIPER

**REAPER und VIPER benötigen unterschiedliche Prozessmodelle:** REAPER bearbeitet primär ausführbare Arbeitsaufträge mit überprüfbarem Endzustand. VIPER wertet Unsicherheit aus, entwickelt Hypothesen, prüft Gegenthesen und hält Investmentthesen über längere Zeiträume aktuell.

Vorgeschlagener fachlicher Ablauf:

```text
Daten/Ereignis oder manueller Analyseauftrag
                     │
                     ▼
             Datenlage bewerten
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
   Quantitative Analyse    Qualitative Analyse
   (deterministisch)       (LLM + Belege)
         └───────────┬───────────┘
                     ▼
         Hypothese und Gegenthese
                     ▼
       Evidenz / Datenlücken prüfen
                     ▼
         Risiko / Portfolio-Kontext
                     ▼
     Begründeter Handlungsvorschlag
                     ▼
   Analyse speichern / Wiedervorlage
                     │
       Neue relevante Informationen
                     └────► Neubewertung
```

**Reasoning ist kein globaler Ein/Aus-Schalter.** Das Modell wird für Interpretation, Hypothesenbildung, Gegenargumente und begründete Abwägung eingesetzt. Rechenbare Kennzahlen, Risikoregeln und Datenoperationen bleiben deterministisch. Einzelne Analyseschritte dürfen parallel laufen, wenn es sinnvoll ist; eine permanente Multi-Agent-Schleife ist nicht vorgegeben.

Analysezustände sollten mindestens Auftrag/Instrument, Datenstand, Eingangsbefunde, Annahmen, Evidenzquellen, Gegenargumente, Unsicherheit, Ergebnis, Status und Zeitstempel nachvollziehbar halten. Die konkrete Schemaerweiterung erfolgt erst beim Implementieren des ersten End-to-End-Falls.

**Umsetzungsstand (M4):** `tools/trading/viper_reasoning.py` mit LangGraph als technischer Grundlage (Vorgabe), ohne eigene Workflow-Engine.

```text
observe -> assess_data --(unzureichend)--> finalize
                       |--> quantitative (deterministisch) --.
                       `--> qualitative  (LLM + Belege) -----+--> hypothesis (LLM) -> evidence_check --(Lücken, einmal)--> hypothesis
                                                                                                  `--> risk_context -> decide (LLM) -> review -> finalize
```

- Geprüft und genutzt aus LangGraph 1.2.17: `StateGraph`, Conditional Edges (Datenlage, Rücksprung der Belegprüfung), parallele Zweige mit
  Zusammenführung (quantitativ und qualitativ), Checkpointing mit `SqliteSaver` (`langgraph-checkpoint-sqlite` 3.1.2) und Recovery: ein
  abgebrochener Fall läuft mit `resume` ab dem letzten Checkpoint weiter, fertige Schritte werden nicht wiederholt.
- REAPER-AI nutzt `StateGraph` ebenfalls, speichert Checkpoints aber in einem eigenen Store und bildet einen Coding-Ablauf ab; beides wird
  nicht übernommen. VIPER nutzt den Checkpointer von LangGraph.
- Deterministisch (Engine, nur lesend): Snapshot (`analysis_engine`), Engine-Entscheidung und Planner (`trading_orchestrator`), Bestand und
  Gewicht (`portfolio_history`), Sektor und Guard (`sector_overview`), Meldungen und Ereignisse. Daraus entsteht ein Belegkatalog
  (`metric:*`, `fundamental:*`, `engine:action`, `portfolio:*`, `news:<id>`, `event:<id>`).
- LLM (Anbieter über `viper_ai/shared/services/llm_client.py`, JSON-Antworten): Meldungslage, These und Gegenthese mit Annahmen,
  Unsicherheit und Datenlücken, begründeter Vorschlag. Jede Aussage zitiert Beleg-IDs; unbekannte IDs schickt `evidence_check` einmal zurück.
  Jeder Modellschritt bekommt nur das Ergebnis des vorigen: `qualitative` die Meldungen (gleiche Schlagzeilen einmal), `hypothesis` Kennzahlen,
  Meldungslage und die Beleg-IDs statt des ganzen Katalogs, `decide` These, Prüfergebnis und Risikokontext; geprüft wird gegen den ganzen Katalog.
- `review` prüft deterministisch: zulässige Aktion für den Bestand (gehalten: HOLD/ADD/TRIM/SELL, sonst WATCH/BUY/NO_ACTION), Abweichung
  von der Engine-Aktion, Konfidenz bei eingeschränkter Datenlage höchstens mittel, Gültigkeit höchstens 90 Tage. Ein Vorschlag ist nie eine Order.
- Speicherung: Fachergebnis in zwei additiven Tabellen der Trading-Datenbank (`analysis_case`, `analysis_step`; `analysis_store.py`,
  Migration `Migrate-TradingAnalysisCases.py`), getrennt von Portfolio- und Transaktionsdaten. Die Checkpoints von LangGraph (`SqliteSaver`,
  Tabellen `checkpoints` und `writes`) liegen ebenfalls in der Trading-Datenbank; die Migration legt sie an. Keine zusätzliche Datenbank.
- Neubewertung: Jeder Fall speichert einen Fingerabdruck seiner Eingangsdaten; `staleness` nennt neue Kurse, Meldungen, Ereignisse, eine
  geänderte Position oder die abgelaufene Gültigkeit. Ein Folgefall verweist mit `supersedes_id` auf den vorherigen. Kein Dauer-Loop.

### 4.5 Datenhaltung und externe Anbindungen

- Bestehende SQLite-Trading-Datenbank als fachliche Datenquelle beibehalten.
- Analysezustände logisch von Portfolio-/Transaktionsdaten trennen; additive Schemaänderungen bevorzugen.
- Vorhandene Markt- und FX-Datenquellen wiederverwenden.
- Optional MCP für ergänzende Daten- und Recherchetools, wenn die direkte vorhandene Integration nicht ausreicht.
- Keine zusätzliche Datenbank, Broker- oder Cloud-Abhängigkeit ohne echten Bedarf.

## 5. Daten- und Entscheidungsregeln

1. **Eine fachliche Wahrheit:** Enginewerte werden in der API/UI angezeigt und nicht neu berechnet.
2. **Zeitbezug:** Bewertungen nennen Daten- und Analysezeitpunkt; historische Aussagen nutzen die damals gültige Datenbasis.
3. **Nachvollziehbarkeit:** Empfehlungen referenzieren Eingangsgrößen, Quellen, Annahmen und Gegenargumente.
4. **Trennung von Vorschlag und Aktion:** Ein KI-Handlungsvorschlag ist keine Depotbuchung oder Order. Tatsächliche Transaktionen folgen ausschließlich bestehenden, expliziten Funktionen bzw. Nutzeraktionen.
5. **Neubewertung statt Endlosschleife:** Neue relevante Informationen oder Benutzeraufträge lösen gezielte Analysen aus.
6. **Autarkie:** VIPER startet und arbeitet ohne laufendes REAPER.

## 6. Technologieentscheidung

| Bereich | Ziel |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend/API | Python / FastAPI |
| Portfolio- und Dashboardcharts | Apache ECharts, falls benötigt |
| Finanzzeitreihen | TradingView Lightweight Charts, falls benötigt |
| Live-Status | SSE nach Bedarf |
| Datenhaltung | Bestehendes SQLite |
| Tradingberechnung | Bestehende VIPER-Engine |
| Reasoning | VIPER-eigene Fachorchestrierung mit bestehender lokaler LLM-Anbindung, soweit geeignet |
| Installation | Windows-Installer (Inno Setup, eigener CPython-Runtime, relocatable venv), Ordner frei wählbar, Standard `C:\tools\Viper-AI`; alternativ pip |

Die konkrete Frontend-Bibliothekswahl wird anhand von Funktion und Wartungsaufwand entschieden; sie darf nicht zum eigenständigen Großprojekt werden.

## 7. Migration von Qt auf Web (abgeschlossen mit v1.0.0)

1. Ist-Zustand und Kopplungen erfassen.
2. API ohne Änderungen an der fachlichen Berechnung einziehen.
3. Portfolio-Dashboard auf echten Daten aufbauen.
4. Bestehende Workflows im Web vervollständigen.
5. Qt-Funktionsparität gezielt prüfen.
6. Web als Standardstart setzen; Qt anschließend aus dem Regelbetrieb entfernen.

Reasoning-Orchestrierung und Intelligence-Ansichten können parallel entworfen und nach dem Webfundament unabhängig ergänzt werden. Qt darf nicht allein deshalb länger benötigt werden, weil Intelligence-Funktionen noch in Entwicklung sind.

Die Workflow-Liste der Qt-Oberfläche steht in [ROADMAP.md (M0)](ROADMAP.md#m0--bestand-und-architekturgrenzen-p0--erledigt).

## 8. Bewusst ausgeschlossen

- VIPER als REAPER-Modul oder REAPER als VIPER-Laufzeitvoraussetzung.
- Eine gemeinsame generische REAPER/VIPER-Orchestrierung als Selbstzweck.
- Vorauseilendes Multi-Agent-Framework, Microservices, Kubernetes oder Message-Broker.
- Vollständiges Kopieren der Parqet-Funktionslandschaft.
- Neue große Testsuite und abstrakte Schichten ohne konkreten Bedarf.

## 9. Abnahme und Pflege

Maßgeblich sind funktionierende Depotkennzahlen, die Funktionsparität des Webs zur früheren Qt-Oberfläche, unveränderte Trading-Daten, ein belegbarer End-to-End-Reasoning-Fall und reproduzierbarer lokaler Start. Dokumentation (`README.md`, `ROADMAP.md`, `ARCHITECTURE.md`) wird mit den jeweiligen Änderungen gepflegt und vor dem Release abgeglichen.

**Detaillierte Umsetzungsfolge:** siehe [`ROADMAP.md`](ROADMAP.md).
