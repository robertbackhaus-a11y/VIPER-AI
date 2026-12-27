# Fachliche Abnahme – Risiko & Szenarien (RS06)

Stand: v1.9.0, Freigabe durch den Nutzer am 27.12.2026 (GO). Reale Depotwerte, Depotnamen und Positionsangaben stehen bewusst nicht in diesem Bericht (öffentliches
Repository); die Nachrechnung auf echten Daten lief auf einer Kopie der Produktionsdatenbank, die danach gelöscht wurde.

## 1. Grundlage

- Module: `portfolio_risk_profile`, `portfolio_stress`, `historical_stress_phases`, `risk_cockpit`; MCP-Tool `get_risk_scenarios`;
  Seite `#/risk`; Risikokontext der Intelligence-Analyse.
- Testsuite: 117 Tests grün, darunter die gezielten Regressionstests
  `test_portfolio_risk_profile`, `test_portfolio_risk_contributions`, `test_portfolio_stress`, `test_historical_stress_phases`
  (inklusive eines Tests über die echte Nutzlast von `risk_cockpit` bis in das Viewmodel).
- Keine neue Abhängigkeit, keine neue Tabelle, keine Datenbankschreibung, keine Orderausführung.

## 2. Berechnungsbeispiele (handnachgerechnet, in den Tests festgehalten)

| Fall | Erwartung | Ergebnis |
| --- | --- | --- |
| Zwei Positionen je 10.000 €, eine in USD notiert; Markt −10 %, USD −10 % | 9.000 € + 8.100 € = 17.100 €, −2.900 € (−14,5 %) | bestätigt |
| Kombinierter Kurs- und FX-Schock −20 % / −10 % | Faktor 0,8 × 0,9 = 0,72 je USD-Position, −28 % | bestätigt |
| Risikobeiträge, drei Positionen mit bekannten σ und ρ | Summe der Anteile = 100 %, Depotvolatilität aus w′Σw | bestätigt |
| ETF mit Look-through, Sektor- und Einzelwertschock | Faktor 1 + Σ Anteil × (Faktor − 1), Bestandteil einmal | bestätigt |
| Tag mit unbekanntem Fluss | keine Rendite für diesen Tag | bestätigt |
| Verkauf im Betrachtungszeitraum | kein Drawdown auf dem flussbereinigten Index | bestätigt |
| Kursreihe beginnt erst im historischen Fenster | als Teilfenster benannt, nicht verwendet | bestätigt |

## 3. Nachrechnung auf echten Daten (qualitativ)

Geprüft für Gesamt und beide Depots:

- Die Depotvolatilität aus der Tagesreihe liegt jetzt nahe an der Volatilität aus Gewichten, Volatilitäten und Korrelationen; der
  frühere Abstand (Nulltage an Wochenenden) ist beseitigt.
- Der maximale Drawdown wird nicht mehr von Verkäufen vertieft.
- Der Technologieschock erreicht die ETF-Bestandteile: im Depot mit großem ETF-Anteil wird der IT-Anteil der ETFs jetzt
  mitgeschockt, das Tech-Szenario wirkt entsprechend stärker. Ein ETF ohne Bestandsdaten wird sichtbar „als Block“ geschockt und unter Hinweise genannt.
- Fremdwährungsbestände (Kostenwährung EUR, Notierung USD) werden in allen Szenarien bewertet; die zuvor zusätzlich eingeführte Änderung
  der Positionsbewertung in `analysis_engine` war dafür nicht nötig und ist zurückgenommen.
- Historische Phasen: 2008 nicht rekonstruierbar, 2020 und 2022 teilweise, der freie Zeitraum teilweise; Sicht (a) und (b) getrennt.
- Kompakte MCP-Antwort deutlich unter der Grenze von 40.000 Zeichen des Chats; die Seite erhält die vollständige Nutzlast.

## 4. Depotstrategien

Befunde gegen die Depotstrategie erscheinen je Depot (auch in der Gesamtsicht) und als neue Befunde je Szenario. Die Kennzahl
„Depotstrategie“ zählt die Befunde aller Depots.

## 5. Browserprüfung

Mit einer Demodatenbank (fiktive Wertpapiere) auf der Arbeitskopie geprüft: Kennzahlen, Risikobeiträge, eigenes Szenario über das
Formular (Einzelwert und Währung), freier Zeitraum, Vergleichstabelle, Fehlermeldung bei ungültigem Schock mit Rücksprung,
Depotwechsel, Hilfe-Link auf das Handbuchkapitel, Risikopanel der Intelligence-Übersicht. Dabei gefunden und behoben: ein
Syntaxfehler im Risikopanel der Intelligence-Übersicht, leere Kennzahlkacheln (Serialisierung des Viewmodels), zu breite
Schock-Spalte, doppelte Hinweise. Screenshot: `docs/images/web-risk-scenarios.png`, `docs/handbook/images/risk-scenarios.png`
(Kopfzeile v1.9.0, Demodaten).

## 6. Grenzen

- Volatilität und Drawdown beschreiben die Vergangenheit; keine Monte-Carlo-Simulation, kein VaR.
- Risikobeiträge brauchen Kurshistorie und Korrelationen; Positionen ohne beides werden genannt und aus der Basis genommen.
- Volatilität je Position in Handelswährung; das Währungsrisiko zeigen Währungsexposure und Währungsszenarien.
- ETFs ohne Bestandsdaten reagieren nur auf den Marktschock.

## 7. Release-Durchführung (Freigabe erteilt, 27.12.2026)

| Nr. | Schritt | Ergebnis |
| --- | --- | --- |
| 1 | Commit und Integration | `0abdade` „Release v1.9.0: Risiko- und Stressszenarioanalyse“, Autor/Committer Robert Backhaus, keine AI-Attribution; Fast-Forward `main`, Push `ae5ae17..0abdade` |
| 2 | Tag | annotierter Tag `v1.9.0` auf `0abdade`, gepusht |
| 3 | Installer | `VIPER-AI-Setup-v1.9.0.exe` aus dem getaggten Stand, 37,4 MB, SHA256 `dd39e426d9d17938fd3e0e889ac61fc63be680ba5a91aeeffe895b78af52a893` |
| 4 | GitHub Release | https://github.com/robertbackhaus-a11y/VIPER-AI/releases/tag/v1.9.0 mit Installer und `SHA256SUMS.txt` |
| 5 | PROD-Update | Setup still, Exit 0, Datensicherung `backup\update-1.9.0-*`, keine Reste `*.update-old`; `viper-ai-install.json` 1.9.0; keine Migration nötig |
| 6 | Abschlussprüfung | Weboberfläche neu gestartet, `/api/status` Version 1.9.0; Risiko & Szenarien für Gesamt und beide Depots ohne Fehler (Look-through aktiv), kompakte MCP-Antwort unter 40.000 Zeichen, Risikopanel der Intelligence-Übersicht, keine Konsolenfehler; `PRAGMA integrity_check` ok, keine Fremdschlüsselverletzung, Zeilenzahlen aller 36 Tabellen gleich der Sicherung vor dem Update; sieben Aufgaben `Trading-*` Ready |
