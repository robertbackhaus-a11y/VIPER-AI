# Risiko & Szenarien

## Zweck und fachlicher Hintergrund

**Risiko & Szenarien** beantwortet vier Fragen zum gewählten Depot oder zum Gesamtportfolio: Wie stark schwankt der Depotwert? Wie tief war der größte Rückgang und wie lange dauerte die Erholung? Welche Position trägt wie viel zum Risiko bei, unabhängig von ihrem Kapitalgewicht? Und was würde ein definierter Schock auf Markt, Sektor, Einzelwert oder Währung rechnerisch bewirken?

Alle Zahlen stammen aus den gespeicherten Transaktionen, Kursen und EZB-Kursen und aus den vorhandenen Modulen (Depothistorie, Korrelationen, ETF-Look-through, Portfolio-Konstruktion, Depotstrategie). Es gibt keinen Gesamtrisiko-Score, keinen VaR und keine Monte-Carlo-Simulation.

> **Simulation, keine Prognose.** Stressszenarien und die historische Rechnung auf heutigen Beständen verändern keine Bestände, Transaktionen oder Cash-Werte. VIPER-AI führt keine Orders aus.

## Oberfläche

![Risiko & Szenarien](../images/risk-scenarios.png)

1. **Kopf**: Depot oder Gesamt (Auswahl oben in der Kopfzeile), Stichtag, Basiswährung
2. **Kennzahlen**: investierter Marktwert, annualisierte Volatilität, maximaler Drawdown, Nicht-EUR-Anteil, größte Einzelposition, Stand gegenüber der Depotstrategie
3. **Volatilität** und **Maximaler Drawdown und Erholung** mit ihrer Berechnungsgrundlage
4. **Risikobeiträge je Position**, darunter nach **Sektor** und nach **Strategie**
5. **Konzentration**, **Währungsexposure**, **Abweichungen von der Depotstrategie**
6. **Eigene Szenarien und freier Zeitraum**: Eingabe eigener Schocks und eines historischen Zeitraums
7. **Stressszenarien im Vergleich**, **Wirkung je Position**, **Verschiebung der Aufteilung**, **Neue Befunde gegen die Depotstrategie**
8. **Historische Stressphasen** mit aufklappbarer **Datenabdeckung je Phase und Position**
9. **Hinweise und Datenlücken**

## Schritt für Schritt

1. Depot oder Gesamt wählen.
2. Kennzahlen lesen: Volatilität und Drawdown zeigen das bisherige Schwankungsverhalten.
3. **Risikobeiträge**: Positionen suchen, deren Risikobeitrag deutlich über dem Kapitalgewicht liegt (Spalte **Gewicht vs. Risiko**, gelb markiert ab dem 1,5-Fachen).
4. **Stressszenarien im Vergleich** lesen. Die fünf Vorlagen sind immer dabei.
5. Eigenes Szenario anlegen: Name, Marktschock, Sektor mit Schock, Einzelwert mit Schock und/oder Währung mit Schock eintragen, **Szenario hinzufügen**. Mehrere eigene Szenarien stehen nebeneinander im Vergleich; **Eigene Szenarien entfernen** setzt zurück.
6. Für einen eigenen historischen Zeitraum Beginn und Ende wählen, **Zeitraum auswerten**. Er erscheint als **Freier Zeitraum** unter den Stressphasen.
7. Eigene Szenarien und Zeitraum stehen in der Adresse der Seite; ein Lesezeichen hält sie fest.

## Kennzahlen, Berechnung und Datenquellen

**Investierter Marktwert**: Marktwert der offenen Positionen in EUR, ohne Cash. Szenarien beziehen sich auf diesen Wert.

**Annualisierte Volatilität**: aus den Tagesrenditen des Depotwerts an Handelstagen (Tage, an denen für einen gehaltenen Wert ein Kurs gespeichert ist), über die letzten 60 Renditetage:

```
r_t   = (V_t − Fluss_t + Dividende_t) / V_(t−1) − 1
σ_ann = Standardabweichung(r_t) × √252
```

Käufe, Verkäufe und Dividenden zwischen zwei Handelstagen werden herausgerechnet, ein Verkauf ist also kein Verlust. Ist der Fluss eines Tages unbekannt (z. B. fehlender EZB-Kurs), entsteht für diesen Tag keine Rendite. Bei weniger als 60 Renditetagen bleibt die Kennzahl leer.

**Maximaler Drawdown**: auf dem flussbereinigten Wertindex (Start 100, fortgeschrieben mit r_t) der letzten 252 Handelstage:

```
Drawdown_t = Index_t / Höchststand bis t − 1
```

Gezeigt werden Tiefe, Hoch- und Tiefdatum, Tage Hoch → Tief und Tief → Erholung. Ist das frühere Hoch noch nicht wieder erreicht, steht **noch nicht erholt**.

**Risikobeitrag je Position**: Anteil der Position an der Varianz des Depots:

```
Kov_ij = ρ_ij × σ_i × σ_j
σ_p²   = Σ_i Σ_j w_i × w_j × Kov_ij
RB_i   = w_i × (Kov × w)_i / σ_p²        (Summe aller RB_i = 100 %)
Marginal_i = (Kov × w)_i / σ_p           (Prozentpunkte Depotvolatilität je Prozentpunkt Gewicht)
```

`w_i` ist das Gewicht innerhalb der berechenbaren Positionen, `σ_i` die annualisierte Volatilität der Position **in ihrer Handelswährung** (ohne Wechselkurseffekt), `ρ_ij` die Korrelation der gespeicherten Kursreihen. Positionen ohne Kurshistorie oder mit fehlenden Korrelationspaaren werden aus der Rechnung genommen und unter **Hinweise** genannt, zusammen mit dem abgedeckten Anteil des Marktwerts. Sektor und Strategie summieren die Beiträge ihrer Positionen; die **Differenz** ist Risikobeitrag minus Kapitalgewicht in Prozentpunkten.

**Konzentration**: größte Positionen, Unternehmen inklusive ETF-Anteilen und Sektoren, wie in der [Portfolio-Konstruktion](construction.md).

**Währungsexposure**: Marktwert je **Notierungswährung** der Position mit dem verwendeten EZB-Kurs und Kursdatum. Eine Position ohne aktuellen EZB-Kurs wird genannt.

**Stressszenarien**: Schock auf den heutigen Marktwert jeder Position:

```
Kursfaktor  = (1 + Markt %) × (1 + Sektor %) × (1 + Einzelwert %)
Wert danach = Wert heute × Kursfaktor × (1 + Währung %)
```

- Der Marktschock trifft alle Positionen, der Sektorschock die Positionen des gewählten Sektors, der Einzelwertschock den gewählten Wert, der Währungsschock alle Positionen, die in dieser Währung notieren.
- **ETFs** werden über ihre Bestandteile geschockt (Look-through): `ETF-Faktor = 1 + Σ Anteil_k × (Kursfaktor_k − 1)`. Ein Bestandteil zählt dabei einmal, auch wenn er in mehreren Sektorlisten steht. Ohne Look-through-Daten wirkt nur der Marktschock; die Spalte **Methode** sagt, wie eine Position gerechnet wurde (direkt, Look-through, ETF als Block).
- Prozentwerte von −99 bis +500. Höchstens 12 Szenarien gleichzeitig.
- Je Szenario: Wert danach, Änderung in € und %, Wirkung je Position mit Gewicht vorher → nachher, Verschiebung von Strategie- und Sektoranteilen ab 0,1 Prozentpunkten und die Befunde gegen die [Depotstrategie](depot-strategy.md), die erst durch das Szenario entstehen.

Vorlagen: Gesamtaktienmarkt −20 %, Technologiesektor −30 % (Halbleiter, Hardware, Software und der GICS-Sektor Information Technology der ETF-Bestandteile), Einzelwert NVDA −40 %, USD −10 % gegenüber EUR und die Kombination aus Markt, Tech und USD.

**Historische Stressphasen**: Finanzkrise 2008, Corona-Crash 2020, Zinswende 2022 und der freie Zeitraum. Zwei getrennte Sichten:

- **(a) Tatsächliche Depotentwicklung**: das damalige Depot aus den Transaktionen und gespeicherten Kursen, zeitgewichtete Rendite (TWR) und größter Rückgang im Zeitraum. Hielt das Depot damals nichts, steht der Grund da.
- **(b) Heutige Bestände mit damaligen Renditen**: die Kursänderung jeder Position im Zeitraum, angewendet auf ihren heutigen Wert. Eine Position zählt nur, wenn ihre Kursreihe den Beginn des Zeitraums erreicht (höchstens 5 Tage später) und für eine Fremdwährung ein EZB-Kurs vorliegt. Beginnt die Reihe erst im Zeitraum, wird sie als **Teilfenster** genannt und nicht verwendet; die Änderung bezieht sich dann auf den abgedeckten Anteil des heutigen Werts.

**Rekonstruierbar**: vollständig (alle Positionen abgedeckt), teilweise, nicht rekonstruierbar (keine).

## Ergebnisse richtig lesen

- Ein hoher Risikobeitrag bei kleinem Gewicht heißt: die Position schwankt stark oder läuft mit anderen gleich. Das ist ein Befund, keine Empfehlung.
- Die Volatilität je Position ist in Handelswährung gerechnet; das Währungsrisiko zeigen **Währungsexposure** und die Währungsszenarien.
- Szenarien zeigen eine Rechnung, keine Wahrscheinlichkeit.
- Sicht (b) einer historischen Phase ist gegenfaktisch: die heutigen Bestände gab es damals so nicht. Sicht (a) und (b) werden nie verrechnet.

## Beispiel

Zwei Positionen zu je 10.000 €: A notiert in EUR, B in USD. Eigenes Szenario „Markt −10 %, USD −10 %“:

| Position | Wert heute | Faktor | Wert danach | Änderung |
| --- | ---: | ---: | ---: | ---: |
| A | 10.000 € | 0,90 | 9.000 € | −1.000 € |
| B | 10.000 € | 0,90 × 0,90 = 0,81 | 8.100 € | −1.900 € |
| Depot | 20.000 € | | 17.100 € | −2.900 € (−14,5 %) |

Risikobeitrag bei gleichem Gewicht (je 50 %), σ_A = 20 %, σ_B = 40 %, ρ = 0,5: Kov_AB = 0,5 × 0,2 × 0,4 = 0,04; σ_p² = 0,25 × 0,04 + 0,25 × 0,16 + 2 × 0,25 × 0,04 = 0,07, σ_p = 26,5 %. RB_A = 0,5 × (0,5 × 0,04 + 0,5 × 0,04) / 0,07 = 28,6 %, RB_B = 71,4 %. B trägt bei halbem Kapital fast drei Viertel des Risikos.

ETF-Look-through: ein ETF zu 10.000 € mit 25 % Bestandteilen aus Information Technology. Szenario „Technologiesektor −30 %“: ETF-Faktor = 1 + 0,25 × (0,70 − 1) = 0,925, Änderung −750 €.

## Zusammenspiel mit anderen Funktionen

- [Depotstrategie](depot-strategy.md): Grenzen und Korridore, gegen die Bestand und Szenarien geprüft werden.
- [Portfolio-Konstruktion](construction.md): Konzentration und Was-wäre-wenn für geplante Umschichtungen.
- [Intelligence](intelligence.md): Die Analyse einer Position erhält den Risikokontext (Depotvolatilität, Drawdown, Gewicht und Risikobeitrag der Position, größte Risikotreiber, Nicht-EUR-Anteil). Die Übersicht zeigt die Kennzahlen dieser Seite.
- [Chat](chat.md): Das Tool `get_risk_scenarios` liefert dieselben Zahlen kompakt; eigene Szenarien und ein freier Zeitraum lassen sich als Parameter übergeben.

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache und Lösung |
| --- | --- |
| Volatilität oder Drawdown leer | zu wenige bewertete Handelstage; Kurse aktualisieren oder abwarten |
| Risikobeiträge beziehen sich nur auf einen Teil des Werts | Positionen ohne Kurshistorie oder Korrelation; unter **Hinweise** benannt |
| ETF reagiert nicht auf einen Sektorschock | keine Look-through-Daten für den ETF (Methode „ETF als Block“); ETF-Daten aktualisieren |
| Phase „nicht rekonstruierbar“ | keine gespeicherten Kurse für den Zeitraum; VIPER-AI ersetzt fehlende Historie nicht |
| Position als „Teilfenster“ | Kursreihe beginnt erst im Zeitraum und wird nicht verwendet |
| Sektor fehlt in der Auswahl | die Auswahl enthält nur Sektoren des Bestands und der ETF-Bestandteile |

Volatilität und Drawdown beschreiben die Vergangenheit. Keine Monte-Carlo-Simulation, kein VaR, keine Orderausführung.
