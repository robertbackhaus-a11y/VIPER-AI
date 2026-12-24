# Portfolio-Konstruktion

## Zweck und fachlicher Hintergrund

Die **Portfolio-Konstruktion** beantwortet zwei Fragen: Wie ist das Depot heute zusammengesetzt, gemessen an seiner [Depotstrategie](depot-strategy.md)? Und was würde sich ändern, wenn ich kaufe, verkaufe oder Cash bewege? Sie nutzt dieselbe Planungslogik wie der [Planner](planner.md) (Sektor-, Korrelations-, Einzelwert- und Kapitalregeln, Steuerschätzung), schlägt aber selbst nichts vor: Sie rechnet Ihre eigenen Varianten durch.

## Oberfläche

![Zusammensetzung](../images/construction.png)

1. **Kopf** mit Depot, Stand und Hinweis „Simulation: keine Order, keine Buchung, keine Rangfolge“
2. **Befunde**: jede überschrittene Grenze mit Wert und Limit
3. **Konzentration**: größte Position, größte 5 und 10 Positionen, größte Firma inklusive ETFs, Einzelwertgrenze

Über den Befunden stehen Investiert, Cash (mit Anteil und Reserve), Long-Term und Swing (mit Zielband). Darunter folgen Sektoren, größte Firmen, Korrelationscluster, ETF-Überschneidung und Qualität und Bewertung je Position.

![Was-wäre-wenn](../images/construction-whatif.png)

1. **Was-wäre-wenn**: bis zu drei Varianten mit je bis zu zehn Änderungen
2. **Änderung hinzufügen**: Kauf (Betrag oder Stück), Verkauf (Betrag, Stück oder ganze Position), Cash + oder −
3. **Variante hinzufügen**
4. **Varianten vergleichen**

## Schritt für Schritt

1. Ein Depot wählen (oder Gesamt).
2. **Befunde** lesen: Welche Grenze ist heute überschritten?
3. Unter **Was-wäre-wenn** eine Variante benennen und Änderungen hinzufügen, zum Beispiel „Verkauf VCHP 40 Stück“.
4. Optional eine zweite und dritte Variante anlegen, zum Beispiel „Verkauf VCHP 40 Stück + Kauf ABP 1.500 €“.
5. **Varianten vergleichen**. Für jede Variante erscheinen die Kennzahlen neben dem heutigen Stand, die angewendeten Änderungen mit den Prüfungen des Planers, neue und entfallene Befunde und die Sektorverschiebung.
6. Gefällt eine Variante, setzen Sie sie bei Ihrem Broker um und erfassen die Ausführungen in [Transaktionen](transactions.md).

## Kennzahlen, Berechnung und Datenquellen

| Kennzahl | Berechnung |
|---|---|
| Investiert | Marktwert der offenen Positionen |
| Cash, Anteil | Cash des Depots; Anteil = Cash / (Investiert + Cash) |
| Long-Term, Swing | Anteil am investierten Wert, Zielband aus der Depotstrategie |
| Größte Position / Firma | höchstes Gewicht direkt bzw. inklusive ETF-Anteil |
| Sektoren | Anteil je Sektor, davon über ETFs, Status gegen die Sektorgrenze |
| Korrelationscluster | Positionen mit Korrelation ≥ Schwelle (Standard 0,70, mindestens 120 gemeinsame Tage) und ihr gemeinsames Gewicht |
| ETF-Überschneidung | Summe der kleineren Gewichte gemeinsamer Firmen je ETF-Paar |
| Qualität und Bewertung | Datenstatus, KGV (TTM), FCF-Rendite, operative Marge je Position |

Varianten: Käufe in ganzen Stück zum aktuellen EUR-Kurs; Verkäufe netto nach der Steuerschätzung des Planers (26,375 % auf Gewinne gegenüber dem Durchschnittseinstand). Jeder Kauf wird mit den Sektor-, Korrelations- und Kapitalregeln des Planers geprüft; eine verletzte Regel ist ein **Befund, keine Sperre**.

## Ergebnisse richtig lesen

- **Befund ≠ Empfehlung.** „Swing-Anteil über dem Zielband“ beschreibt den Zustand; ob und wie Sie reagieren, entscheiden Sie.
- **Basis „not_applicable“** bei der Konzentration: Es sind keine ETFs mit Holdings im Depot, die effektive Betrachtung ist nicht nötig.
- **Neue und entfallene Befunde** im Vergleich zeigen, welche Grenzen eine Variante löst oder neu verletzt.
- **Verkauf verringert die Steuer nicht automatisch**: Ein Gewinnverkauf mindert den Cash-Zufluss um die geschätzte Steuer.

## Beispiel

Depot Wachstum: investiert 12.396 €, Cash 9.200 € (Reserve 3.000 €), Long-Term 31,5 % (Zielband 60–80 %), Swing 68,5 % (Zielband 20–40 %). Befunde: Semiconductors 53,6 % über der Sektorgrenze von 30 %, Voltchip 53,6 % über der Einzelwertgrenze von 30 %, Swing über und Long-Term unter dem Zielband.

Variante „VCHP halbieren“: Verkauf von 40 der 80 Stück zu rund 83,04 € (98,35 USD) = rund 3.322 € brutto. Der Gewinn gegenüber dem Durchschnittseinstand von 74,22 € beträgt rund 353 €, die geschätzte Steuer rund 93 €. Danach sinkt VCHP auf rund 37 % des investierten Werts; die Befunde zu Sektor und Einzelwert bleiben, sind aber kleiner. Erst mit einem zusätzlichen Kauf einer Long-Term-Position (zum Beispiel ABP) rückt auch der Long-Term-Anteil an das Zielband heran.

## Zusammenspiel mit anderen Funktionen

- Grenzen und Zielbänder: [Depotstrategie](depot-strategy.md).
- Gleiche Regeln wie im [Planner](planner.md) („Eigene Varianten prüfen“ führt hierher).
- „Kauf als Szenario prüfen“ aus der [Entscheidungsunterstützung](decision-support.md).
- Sektoren im Detail: [Sektoren](sectors.md).

## Grenzen, typische Fehler und Lösungen

| Beobachtung | Ursache | Lösung |
|---|---|---|
| Kauf nicht möglich | Kein aktueller EUR-Kurs | Marktdaten/FX-Kurse prüfen |
| Verkauf größer als Bestand | Mehr Stück als gehalten | Menge korrigieren oder „ganze Position“ |
| Korrelation „ohne ausreichende Historie“ | Weniger als 120 gemeinsame Kurstage | Erwartet bei jungen Positionen |
| Steuer weicht später ab | Schätzung ohne Verlusttopf und Freibetrag | Maßgeblich ist die Broker-Abrechnung |

Keine Rangfolge der Varianten und keine Order.
