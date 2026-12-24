# Depotstrategie

## Zweck und fachlicher Hintergrund

Jedes Depot verfolgt einen eigenen Zweck: Ein Vorsorgedepot soll über Jahrzehnte stabil wachsen, ein Wachstumsdepot darf schwanken und aktiv gehandelte Swing-Positionen halten. Die **Depotstrategie** legt für jedes Depot fest, woran VIPER-AI es misst:

- **Anlageziel, Anlagehorizont, Investmentausrichtung und Strategiegrundsätze** als Text. Sie rechnen nicht, sind aber der Maßstab für [Intelligence](intelligence.md) und [Chat](chat.md) und erscheinen in [Monitoring](monitoring.md) und [Review](review.md).
- **Long-Term-/Swing-Korridore:** Zielbänder für den Anteil langfristiger und zeitlich begrenzter Positionen.
- **Cash-Reserve und externe Finanzierung:** wie viel Cash nie investiert wird und ob Käufe über das Cash hinaus geplant werden dürfen.
- **Einzelwert-, Sektor- und Korrelationsgrenzen:** wie stark sich das Depot auf eine Firma, einen Sektor oder gleichlaufende Werte konzentrieren darf.
- **Swing-Regeln:** Nachkauf, Stop-Loss und Gewinnziele.

Ein Depot ohne eigene Werte nutzt die **Standardwerte** (die bisherige feste Konfiguration). Jeder einzelne Parameter kann eigen oder Standard sein.

Die Depotstrategie ist **getrennt von der Strategiezuordnung einzelner Wertpapiere**: Ob ein Wertpapier Long-Term oder Swing ist, legen Sie im [Portfolio](portfolio.md) fest. Die Depotstrategie bestimmt, welche Anteile, Grenzen und Regeln für das Depot gelten.

## Oberfläche

### Gesamtsicht

![Depotstrategie in der Gesamtsicht](../images/strategy-total.png)

1. **Hinweis**, wie Gesamt aus den Depots zusammengesetzt wird
2. **Depots** mit Strategieherkunft, Gewicht (Anteil am Gesamtwert), Anlageziel und Horizont
3. **Werte je Depot und Gesamt**: jeder Parameter je Depot, zusammengesetzt und Standard; eigene Werte grün und fett
4. **Gesamt gegenüber der zusammengesetzten Strategie**: Anteile, Cash, Grenzen und Befunde
5. **Jedes Depot gegenüber seiner eigenen Strategie**: zeigt, welches Depot seinen Rahmen verlässt

### Ein Depot

![Depotstrategie eines Depots](../images/strategy-depot.png)

1. **Depot-Umschalter**: Bearbeiten nur, wenn ein einzelnes Depot gewählt ist
2. **Anlageziel und Grundsätze** (Freitext, Horizont in Jahren)
3. **Stand gegenüber der Strategie**: Long-Term- und Swing-Anteil mit Korridor, Cash mit Reserve, Grenzen und Befunde
4. **Long-Term-/Swing-Korridore** und die weiteren Parametergruppen
5. **Herkunft** jedes Parameters: „eigener Wert“ oder „Standard“

![Speichern und Zurücksetzen](../images/strategy-depot-save.png)

1. **Swing-Regeln**
2. **Speichern**: prüft alle Werte und speichert sie
3. **Auf Standard zurücksetzen**: entfernt alle eigenen Werte des Depots

## Schritt für Schritt

### Strategie eines Depots festlegen

1. Oben ein **einzelnes Depot** wählen und **Depotstrategie** öffnen.
2. **Anlageziel**, **Anlagehorizont (Jahre)**, **Investmentausrichtung** und **Strategiegrundsätze** eintragen (je höchstens 4.000 Zeichen).
3. In den Tabellen die gewünschten Werte eintragen. **Ein leeres Feld bedeutet Standardwert**; die Spalte Standard zeigt ihn.
4. **Speichern.** VIPER-AI prüft die Werte als Ganzes; bei einem Widerspruch erscheint eine Meldung und nichts wird gespeichert.
5. Der Block **Stand gegenüber der Strategie** rechnet sofort mit den neuen Werten.

### Zum Standard zurückkehren

- Einen Parameter: Feld leeren und speichern.
- Alle Parameter: **Auf Standard zurücksetzen** und bestätigen. Die Texte werden ebenfalls entfernt.

### Gesamtsicht prüfen

**Gesamt** wählen. Die Tabelle zeigt alle Depots nebeneinander, darunter jedes Depot gegen seine eigene Strategie. In Gesamt wird nichts bearbeitet.

## Kennzahlen, Berechnung und Datenquellen

### Parameter

| Parameter | Standard | Wirkung |
|---|---|---|
| Long-Term mindestens / höchstens | 60 % / 70 % | Zielband des Long-Term-Anteils; Hinweis bei Abweichung |
| Swing mindestens / höchstens | 30 % / 40 % | Zielband des Swing-Anteils; über dem Höchstwert werden neue Swing-Käufe zurückgestellt |
| Cash-Reserve | 10.000 € | Cash, das der Planner nie investiert |
| Externe Finanzierung | nein | ja: Käufe dürfen über das Cash hinaus geplant werden (Planungsgröße, keine Einzahlung) |
| Einzelwertgrenze | 20 % | höchster Anteil einer Firma inklusive ETF-Anteil nach einem Kauf |
| Erstposition Swing | 10 % | höchster Anteil einer neuen Swing-Position |
| Sektorgrenze | 30 % | höchster Anteil eines Sektors nach einem Kauf; gilt auch für Korrelationscluster |
| Korrelationsschwelle | 70 % | ab dieser Korrelation (r = 0,70) zählen Werte zu einem Cluster |
| Nachkauf höchstens | 25 % | Nachkauf einer Swing-Position in Prozent der ursprünglichen Stückzahl |
| Anzahl Nachkäufe | 1 | erlaubte Nachkäufe je Swing-Kampagne |
| Stop-Loss Swing | 15 % | Verlust gegenüber dem Einstand, ab dem die Engine den vollständigen Verkauf vorschlägt |
| Gewinnziel 1 (TP1) | 20 % | Gewinn, ab dem 25 % der ursprünglichen Stücke verkauft werden |
| Gewinnziel 2 (TP2) | 25 % | Gewinn, ab dem bis auf insgesamt 75 % der ursprünglichen Stücke verkauft wird |

### Prüfregeln beim Speichern

- Mindestwert eines Korridors nicht größer als der Höchstwert.
- Long-Term mindestens + Swing mindestens höchstens 100 %.
- Long-Term höchstens + Swing höchstens mindestens 100 % (sonst könnte kein Depot beide Korridore einhalten).
- Erstposition Swing nicht größer als die Einzelwertgrenze.
- Sektorgrenze und Korrelationsschwelle größer als 0; Horizont 1 bis 99 Jahre.

### Zusammengesetzte Gesamtstrategie

Gesamt überschreibt die Depots nicht. Für die Gesamtsicht setzt VIPER-AI die Strategien der aktiven Depots so zusammen:

| Parameter | Regel |
|---|---|
| Cash-Reserve | Summe der Depots |
| Anteile, Grenzen, Schwellen, Stop-Loss, Gewinnziele | nach Depotwert gewichteter Durchschnitt |
| Anzahl Nachkäufe | kleinster Wert |
| Externe Finanzierung | nur, wenn jedes Depot sie erlaubt |

### Wo die Strategie wirkt

| Funktion | Verwendung |
|---|---|
| [Planner](planner.md) und Kapitalallokation | Korridore, Reserve, externe Finanzierung, Einzelwert-, Sektor- und Korrelationsgrenzen, Swing-Regeln des gewählten Depots (Gesamt: zusammengesetzt) |
| [Dashboard](dashboard.md) | Zielbänder und Allokationshinweise im Block „Portfolio laut Engine“ |
| [Entscheidungsunterstützung](decision-support.md) | Portfolio-Eignung gegen die Grenzen und Korridore des Depots |
| [Portfolio-Konstruktion](construction.md) | Zielbänder, Reserve, Grenzen der Befunde und der Was-wäre-wenn-Prüfung |
| [Sektoren](sectors.md) | Sektorlimit der Guard-Spalte |
| [Intelligence](intelligence.md) und [Chat](chat.md) | Ziel, Horizont, Ausrichtung und Grundsätze als Maßstab der Analyse; Chat-Werkzeug `get_depot_strategy` |
| [Monitoring](monitoring.md) und [Review](review.md) | Block „Maßstab: Depotstrategie“ und Exposure-Befunde gegen die Grenzen des Depots |

Datenquelle: Tabelle `depot_strategy` (eine Zeile je Depot, leere Spalten = Standard). Standardwerte: feste Konfiguration des Programms.

## Ergebnisse richtig lesen

- **„Das Depot liegt innerhalb seiner Strategie.“** Kein Befund: Anteile in den Korridoren, Cash über der Reserve, keine Grenze überschritten.
- **Befunde** nennen die überschrittene Grenze mit Wert und Limit, zum Beispiel „Sektor über der Grenze: SEMICONDUCTORS · 53,6 % (Grenze 30,0 %)“. Ein Befund ist keine Verkaufsempfehlung; er erklärt, warum der Planner weitere Käufe in diesem Bereich zurückstellt.
- **Gesamt im Rahmen, ein Depot nicht:** Das ist möglich, weil sich Abweichungen der Depots ausgleichen können. Deshalb listet die Gesamtsicht jedes Depot zusätzlich gegen seine eigene Strategie.
- **Grün und fett** in der Gesamttabelle: eigener Wert des Depots; normal: Standardwert.

## Beispiel

Die Demodaten enthalten zwei Depots mit unterschiedlichen Strategien:

| Parameter | Vorsorge | Wachstum | Gesamt | Standard |
|---|---:|---:|---:|---:|
| Long-Term | 90–100 % | 60–80 % | 83,1–95,4 % | 60–70 % |
| Swing | 0–10 % | 20–40 % | 4,6–16,9 % | 30–40 % |
| Cash-Reserve | 5.000 € | 3.000 € | 8.000 € | 10.000 € |
| Einzelwertgrenze | 15 % | 30 % | 18,4 % | 20 % |
| Sektorgrenze | 35 % | 30 % | 33,9 % | 30 % |
| Stop-Loss Swing | 15 % | 12 % | 14,3 % | 15 % |

Vorsorge hat 77,2 % des Gesamtwerts, Wachstum 22,8 %. Die Gesamt-Einzelwertgrenze ist daher 0,772 × 15 % + 0,228 × 30 % = 18,4 %, die Reserve 5.000 € + 3.000 € = 8.000 €.

Auswirkungen:

- **Vorsorge** meldet „Firma über der Einzelwertgrenze: Rheintal Versicherung AG · 21,7 % (Grenze 15,0 %)“. Mit der Standardgrenze von 20 % wäre der Befund schwächer, mit der Wachstumsgrenze von 30 % gäbe es keinen.
- **Wachstum** hält 68,5 % Swing (Korridor 20–40 %). Der Planner würde dort keinen weiteren Swing-Kauf einplanen. Die Swing-Position Kupferberg Minen liegt 51 % unter Einstand; mit dem Stop-Loss von 12 % schlägt die Engine den vollständigen Verkauf vor.
- **Intelligence** bewertet eine Analyse im Depot Wachstum am Ziel „Überdurchschnittliches Wachstum“ mit 8 Jahren Horizont, im Depot Vorsorge an „Altersvorsorge und Vermögensaufbau“ mit 20 Jahren.

## Zusammenspiel mit anderen Funktionen

Die Depotstrategie ersetzt keine Engine: Sie liefert dieselben Parameter, die bisher fest eingestellt waren, nur je Depot. [Planner](planner.md), [Portfolio-Konstruktion](construction.md), [Entscheidungsunterstützung](decision-support.md), [Sektoren](sectors.md), [Intelligence](intelligence.md), [Chat](chat.md), [Monitoring](monitoring.md) und [Review](review.md) lesen sie aus derselben Quelle.

## Grenzen, typische Fehler und Lösungen

| Meldung oder Beobachtung | Ursache | Lösung |
|---|---|---|
| „Die Datenbank hat noch keine Depotstrategien …“ | Migration fehlt | `viper-ai run Migrate-TradingDepotStrategy.py --write` |
| Felder nicht bearbeitbar | Gesamt gewählt | Ein einzelnes Depot wählen |
| „… ist größer als …“ | Mindestwert über Höchstwert | Korridor korrigieren |
| „Die Obergrenzen … ergeben zusammen weniger als 100 %“ | Korridore schließen sich aus | Höchstwerte anheben |
| „Die Erstposition Swing darf nicht größer sein als die Einzelwertgrenze“ | Widerspruch der Grenzen | Erstposition senken oder Einzelwertgrenze anheben |
| Planner kauft trotz freiem Cash nicht | Swing-Höchstwert, Reserve oder eine Grenze erreicht | Befunde der Seite lesen; Strategie bewusst anpassen oder Bestand umschichten |

Grenzen: Die Texte werden nicht ausgewertet, sondern nur weitergegeben. Steuersätze, Datenalter und die Kennzahlen der Analysen sind nicht je Depot einstellbar. Eine Änderung wirkt ab sofort; frühere Analysen behalten ihren damaligen Stand.
