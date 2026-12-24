# Intelligence und Analyse

## Zweck und fachlicher Hintergrund

**Intelligence** erstellt für ein Wertpapier eine nachvollziehbare **Investmentthese**: Was spricht dafür, was dagegen, was ist zu tun, wie sicher ist das, und wann muss neu bewertet werden? Die Zahlen kommen aus der Engine (Kurse, Kennzahlen, Fundamentaldaten, Bewertung, Portfolio- und Risikokontext, Nachrichten). Die Abwägung übernimmt das lokale Sprachmodell (Ollama) in festen Schritten. Jede Aussage muss sich auf Belege stützen; eine Belegprüfung verwirft unbelegte Aussagen.

Maßstab der Abwägung ist die [Depotstrategie](depot-strategy.md) des Depots, in dessen Kontext die Analyse läuft: Anlageziel, Horizont, Ausrichtung, Grundsätze, Korridore und Grenzen. Dieselbe Position kann daher in einem Vorsorgedepot anders bewertet werden als in einem Wachstumsdepot.

Ein Vorschlag ist **keine Order** und ändert keine Engine-Aktion.

## Oberfläche

![Intelligence](../images/intelligence.png)

1. **Analyse starten**: Wertpapier wählen (gehaltene sind markiert), optional eine eigene Frage
2. **Aktive Investmentthesen**: Vorschlag, Engine-Aktion, Entscheidungskonfidenz, Datenstand, gültig bis, Stand; **Neu bewerten**
3. **Analysen und Prozesse**: alle Analysefälle mit Depot, Status, Auslöser, Dauer und Vorschlag

Darunter stehen die **Letzten Ereignisse** des Market-Intelligence-Berichts.

![Ergebnis einer Analyse](../images/analysis.png)

1. **These** mit aufklappbaren Belegen
2. **Gegenthese** mit Belegen
3. **Begründung des Vorschlags** und Auslöser für eine Neubewertung

Der Kopf des Analysefalls zeigt Vorschlag, Engine-Aktion, Entscheidungskonfidenz, Datenlage, Gültigkeit und ob Analyse und Engine übereinstimmen. Weiter unten folgen Meldungslage, Annahmen, Unsicherheit, Datenlücken, Unternehmensqualität, Bewertung, Portfolio-Eignung, Risiko- und Portfoliokontext, Belegkatalog und die tatsächlichen Transaktionen seit der Analyse.

![Schrittprotokoll](../images/analysis-protocol.png)

1. **Schrittprotokoll**: jeder Schritt mit Beginn, Ende, Dauer und Ergebnis oder Fehler (technische Auditansicht)

## Schritt für Schritt

1. Oben das Depot wählen, in dessen Kontext analysiert werden soll (Gesamt = gesamtes Vermögen).
2. **Analyse starten**: Wertpapier wählen, optional eine Frage formulieren (Standard: „Wie ist die Investmentthese zu bewerten und was ist zu tun?“), starten.
3. Die Analyse läuft im Hintergrund: Beobachten → Analyse → These/Gegenthese → Belegprüfung → Risiko → Vorschlag → Prüfung. Das Schrittprotokoll zeigt den aktiven Schritt mit laufender Dauer; **Analyse abbrechen** beendet den laufenden Modellaufruf.
4. Nach Abschluss den Fall öffnen: Kopf, These, Gegenthese, Begründung, Datenlücken lesen.
5. Bei „Analyse weicht von der Engine ab“ beide Begründungen vergleichen.
6. **Neu bewerten** startet einen neuen Fall, der den alten ersetzt; der alte bleibt im Verlauf.
7. Ein abgebrochener Fall lässt sich **fortsetzen**.

## Kennzahlen, Berechnung und Datenquellen

| Feld | Bedeutung |
|---|---|
| Vorschlag | Kaufen (BUY), Nachkaufen (ADD), Halten (HOLD), Reduzieren (TRIM), Verkaufen (SELL), Beobachten (WATCH) |
| Engine | Aktion der regelbasierten Engine zum selben Zeitpunkt |
| Entscheidungskonfidenz | niedrig, mittel, hoch: wie klar die Belege den Vorschlag tragen |
| Datenlage | ausreichend, eingeschränkt, unzureichend: Vollständigkeit und Frische der Eingangsdaten |
| Datenstand | Stand der jüngsten verwendeten Marktdaten |
| Gültig bis | Datum, bis zu dem die These ohne neue Daten als aktuell gilt |
| Neubewertung auslösen bei | konkrete Bedingungen (Kursmarken, Ereignisse, Kennzahländerungen) |
| Belege | jede Aussage mit Quelle: Kennzahl, Fundamentalwert, Nachricht, Portfolio-Kontext |

Eingangsdaten: technische Kennzahlen (SMA50/200, RSI 14, Volatilität 60 Tage, Drawdown 52 Wochen, Momentum), Fundamentaldaten (Wachstum, Margen, Verschuldung, Cash Conversion), Bewertung (KGV, KUV, KBV, EV/EBITDA, FCF-Rendite und Historie), Portfolio-Kontext (Gewicht, Strategie, Ergebnis, Sektor, Effective Exposure, Korrelationscluster, Befunde gegen die Depotstrategie), Nachrichten der letzten Tage, Depotstrategie.

## Ergebnisse richtig lesen

- **These und Gegenthese** sind gleichrangig. Eine starke Gegenthese bei mittlerer Konfidenz heißt: Die Lage ist offen.
- **Abweichung von der Engine** ist kein Fehler. Die Engine wendet feste Regeln an; die Analyse wägt zusätzlich Fundamentaldaten, Bewertung, Nachrichten und Strategie ab.
- **Datenlage eingeschränkt**: Die Warnung nennt kurz die Gründe; technische Codes sind aufklappbar.
- **Belegprüfung bestanden (Versuch n)**: Unbelegte Aussagen wurden im Versuch davor verworfen.
- **Thesen-Stand „veraltet“**: Gültigkeit abgelaufen oder neue Daten; [Monitoring](monitoring.md) zeigt die Gründe.

## Beispiel

Analyse #3, Voltchip Semiconductor (VCHP), Depot Wachstum: Vorschlag **Reduzieren (TRIM)**, Engine **Halten (HOLD)**, Konfidenz mittel, Datenlage ausreichend, gültig bis 23.01.2027. Die These stützt sich auf 31 % Umsatz- und Gewinnwachstum, schuldenfreie Bilanz und ein KGV von 14,2. Die Gegenthese nennt die Überhitzung (19 % über SMA50, RSI 65) und vor allem den Depotanteil von 53,6 %. Die Begründung verweist auf die Einzelwertgrenze von 30 % und den Swing-Korridor von höchstens 40 % der Depotstrategie Wachstum. Die Engine sieht keinen TRIM, weil das Gewinnziel 1 (20 % über Einstand) noch nicht erreicht ist; die Analyse gewichtet das Klumpenrisiko höher.

## Zusammenspiel mit anderen Funktionen

- Maßstab: [Depotstrategie](depot-strategy.md).
- Engine-Aktion: [Planner](planner.md).
- Veränderungen seit der Analyse: [Monitoring](monitoring.md).
- Rückblick auf Thesen und Entscheidungen: [Review](review.md).
- Fragen in eigenen Worten: [Chat](chat.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| „Ollama Fehler“, Analyse startet nicht | Ollama nicht erreichbar | Ollama starten, Modell in den [Einstellungen](settings.md) prüfen |
| „Ollama-Timeout nach 300 s“ | Modell zu groß oder Rechner ausgelastet | Kleineres Modell wählen, Fall fortsetzen |
| Datenlage unzureichend | Kurse veraltet, Fundamentaldaten fehlen | [Aufgaben](tasks.md) und [Stammdaten](masterdata.md) prüfen |
| Belegprüfung mehrfach fehlgeschlagen | Modell hält sich nicht an die Belege | Neu bewerten; ggf. leistungsfähigeres Modell |

Das Sprachmodell kann irren. Prüfen Sie die Belege; die Analyse ersetzt keine eigene Entscheidung und keine Anlageberatung.
