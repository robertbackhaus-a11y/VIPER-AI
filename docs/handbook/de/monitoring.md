# Monitoring

## Zweck und fachlicher Hintergrund

Eine Investmentthese gilt nur, solange ihre Grundlage gilt. Das **Monitoring** zeigt, **was sich seit der letzten Investmententscheidung verändert hat**: bei den Thesen, den Fundamentaldaten und der Bewertung, im Exposure des Depots gegenüber seiner [Depotstrategie](depot-strategy.md) und bei Unternehmensereignissen. Daraus ergeben sich offene Neubewertungen mit direktem Einstieg in die [Intelligence](intelligence.md)-Analyse.

## Oberfläche

![Monitoring](../images/monitoring.png)

1. **Maßstab: Depotstrategie**: Ziel, Horizont und Ausrichtung des Depots; Long-Term- und Swing-Anteil gegen die Korridore, Cash gegen die Reserve, Zahl der Befunde; Link „Strategie ansehen“
2. **Investmentthesen und Veränderungen seit der letzten Analyse**
3. **Fundamental- und Bewertungsbefund** je Wertpapier mit Datenqualität
4. **Exposure-Veränderung**: Kapital, Vergleichsstand, Befunde gegen die Grenzen der Depotstrategie

Darunter folgen **Unternehmensereignisse**, **Offene Neubewertungen** und **Einstieg in die Intelligence-Analyse**.

## Schritt für Schritt

1. Depot wählen (Gesamt zeigt alle Depots).
2. Block **Maßstab** prüfen: Liegt das Depot in seinem Rahmen?
3. In **Investmentthesen** die Spalte **Veränderung** lesen; „relevant“ verlangt Aufmerksamkeit.
4. **Offene Neubewertungen** abarbeiten: Für jedes Wertpapier über **Intelligence-Analyse öffnen** den letzten Fall ansehen und bei Bedarf **Neu bewerten**.
5. **Exposure-Veränderung** prüfen: neue Befunde seit dem Vergleichsstand.

## Kennzahlen, Berechnung und Datenquellen

### Veränderung einer These

| Klasse | Bedeutung |
|---|---|
| unchanged | Datenlage identisch mit dem Stand der letzten Analyse |
| new_data | nur Kurse, Nachrichten- oder Ereigniszähler haben sich bewegt (tägliche Aktualisierung, keine inhaltliche Änderung) |
| relevant | Position, Engine-Aktion, Fundamentaldaten oder Bewertung weichen ab: die These wurde auf anderer Grundlage gebildet |
| no_reference | es gibt noch keine abgeschlossene Analyse zum Vergleich |

### Fundamental- und Bewertungsbefund

Veränderung der Fundamentalkennzahlen und Multiples gegenüber dem Stand der letzten Analyse; als relevant gilt standardmäßig eine Veränderung ab 10 %.

### Exposure

Für jeden Bereich (Depot) die Zusammensetzung heute und zum Vergleichsstand, mit Befunden gegen die Depotstrategie: Sektor über der Grenze, Firma über der Einzelwertgrenze inklusive ETF-Anteil, Korrelationscluster über der Grenze, Long-Term- oder Swing-Anteil außerhalb des Zielbands.

### Offene Neubewertungen

Ein Wertpapier ist offen, wenn ein Auslöser vorliegt: thesis (These relevant verändert oder abgelaufen), event (neues Unternehmensereignis), fundamental, valuation oder exposure.

Quellen: Analysefälle, Fundamentaldaten, Bewertungskennzahlen, Nachrichten und Termine, Depotzusammensetzung, Depotstrategie.

## Ergebnisse richtig lesen

- **Kapital** in der Exposure-Veränderung ist immer das Gesamtvermögen aller Depots (investiert + Cash), auch wenn ein einzelnes Depot gewählt ist. Die Tabelle darunter zeigt den Wert des gewählten Depots.
- **„kein Vergleichsstand“**: Der erste Vergleich entsteht nach der nächsten Analyse.
- **Unternehmensereignisse „zugeordnet / nicht zugeordnet“**: zugeordnet = einer Position, These oder Watchlist zugewiesen; doppelte Meldungen sind zusammengefasst.
- **Neubewertung empfohlen** ist ein Hinweis, keine Aktion: Ob die These noch trägt, entscheiden Sie nach Lektüre der Analyse.

## Beispiel

Depot Wachstum: Der Maßstab zeigt „Überdurchschnittliches Wachstum · Horizont 8 Jahre“ und 4 Befunde (Swing 68,5 % bei Korridor 20–40 %). Die Thesen zu KBM, SLSW und VCHP sind „unchanged“. Trotzdem stehen alle drei unter **Offene Neubewertungen**: Für SLSW und VCHP liegen neue Unternehmensereignisse vor (Auslöser event), und alle drei Thesen sind zur Überprüfung fällig (Auslöser thesis). Die Exposure-Befunde nennen Semiconductors über der Sektorgrenze und Voltchip über der Einzelwertgrenze.

## Zusammenspiel mit anderen Funktionen

- Thesen erstellen und erneuern: [Intelligence](intelligence.md).
- Grenzen: [Depotstrategie](depot-strategy.md).
- Rückblick: [Review](review.md).
- Nachrichten und Fundamentaldaten: [Aufgaben](tasks.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Alle Thesen „no_reference“ | Noch keine Analysen | [Intelligence](intelligence.md): Analysen starten |
| Keine Ereignisse | Nachrichten-Aufgabe nicht gelaufen | [Aufgaben](tasks.md) prüfen |
| Fundamentalbefund „partial“ | Kennzahlen fehlen teilweise | Stammdaten (SEC-CIK) prüfen |
