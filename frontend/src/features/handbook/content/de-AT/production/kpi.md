---
title: KPIs
summary: Welche Fertigungskennzahlen der Reiter KPIs zeigt, wie Zeitraum und Filter sie eingrenzen und wie du eine Kachel, ein Diagramm und die Tabelle der verspäteten Lose liest.
sourceRefs:
  - frontend/src/features/production/kpi/views/ProductionKpiView.vue
  - frontend/src/features/production/kpi/components/KpiFiltersBar.vue
  - frontend/src/features/production/kpi/utils/periodPresets.ts
  - backend/src/modules/quality/application/use_cases/production_kpi/compute_production_kpis.py
  - backend/src/modules/quality/domain/services/kpi_rules.py
  - frontend/src/features/production/kpi/components/KpiBookingQualityPanel.vue
  - backend/src/modules/quality/domain/services/booking_quality.py
  - frontend/src/features/production/kpi/components/KpiLearnedEstimatesPanel.vue
  - frontend/src/features/production/kpi/components/KpiMachineCostsTable.vue
lastVerified: 2027-01-02
---

Der Reiter **KPIs** unter Produktion misst, wie gut die Fertigung ihre Termine gehalten, ihre Maschinen genutzt und gute Teile gemacht hat. Jede Zahl entsteht aus den bereits erfassten Aufträgen, Fertigmeldungen und Lieferungen, eingeben musst du hier also nichts, und die Kacheln folgen den Definitionen der ISO 22400.

## Zeitraum und Umfang wählen {#filters}

**Zeitraum** wählt **Diese Woche**, **Letzte Woche**, **Dieser Monat**, **Letzter Monat**, **Letzte 90 Tage** oder **Benutzerdefiniert**, und der Reiter öffnet mit Dieser Monat. **Maschine / Pool** grenzt die Zahlen auf eine Maschine oder einen Pool ein, **Projekt** und **Kunde** auf ein Projekt oder einen Kunden. **Zurücksetzen** kehrt zu Dieser Monat ohne Eingrenzung zurück, und **Synchronisieren** lädt die Zahlen neu. Ein benutzerdefinierter Zeitraum umfasst höchstens zwei Jahre. Meldet die Seite, dass der Zeitraum zu lang ist, wähle einen kürzeren.

## Eine Kachel lesen {#tiles}

Die Kacheln oben sind **Terminplantreue**, **Liefertreue**, **Durchlaufzeit**, **Auslastung**, **First Pass Yield**, **Ausschussquote** und **Nacharbeitsquote**. **Verfügbarkeit** und **OEE** kommen dazu, sobald genug Daten für ihre Berechnung da sind. Die Verfügbarkeit zählt nur Stillstand in der Arbeitszeit der Maschine, eine Maschine, die von Freitagabend bis Montagfrüh steht, behält also 100 %. Die Leistung in der OEE zählt die in der Arbeitszeit gebuchte Arbeit und lässt Aufträge ohne Schätzung aus. Arbeit, die ganz außerhalb der Arbeitszeit gebucht ist, etwa an einem ungeplanten Samstag, zählt voll. Fahr mit der Maus über das Info-Symbol einer Kachel, um ihre genaue Definition zu sehen. Die kleine Zeile unter dem Wert sagt, auf wie vielen Aufträgen, Losen oder Stück er beruht.

Die Veränderung neben dem Wert vergleicht ihn mit dem vorherigen Zeitraum gleicher Länge. Sie ist grün, wenn die Zahl besser geworden ist, und rot, wenn sie schlechter geworden ist, eine steigende Ausschussquote ist also rot. Eine Kachel mit **k. A.** hat im Zeitraum nichts zu messen, und die Zeile darunter sagt warum.

## Diagramme und Tabellen {#panels}

Das Wochendiagramm stellt Terminplantreue und Liefertreue je Kalenderwoche nebeneinander, und das Maschinendiagramm zeigt Auslastung und Verfügbarkeit je Maschine. **Schätzgenauigkeit je Fertigungsverfahren** vergleicht die in der Arbeitszeit gebuchte Arbeit mit der Schätzung, ein Verhältnis über 100 % heißt, die Arbeit hat länger gedauert. **Wartezeit zwischen Arbeitsschritten** zeigt, wie lange ein Auftrag wartet, nachdem der Schritt davor bereit ist. **Qualität je Artikel**, **Ausschuss nach Ursache** und **Zurückweisungen bei Wareneingang je Lieferant** zeigen, wo Teile verloren gingen.

**Verspätete & gefährdete Lose** listet die offenen Lose, deren geplantes Ende nach ihrem Zieltermin liegt, die mit den meisten Tagen Verspätung zuerst, zusammen mit der **Ursache**, die sie aufhält. Der Zeitraum gilt hier nicht, weil die Tabelle den Plan zeigt, wie er heute steht.

## Buchungsqualität {#booking-quality}

**Buchungsqualität** zeigt, wie weit du den Buchungen des Zeitraums trauen kannst, mit einer Zeile je Auffälligkeit samt **Auftrag**, **Los** und **Details**. **Außerhalb der Arbeitszeit** heißt, ein Auftrag war mindestens 30 Minuten außerhalb der Arbeitszeit seiner Maschine als laufend gebucht, meist weil ihn am Schichtende niemand pausiert hat. **Keine Fertigungsbewertung** markiert eine letzte Fertigmeldung, deren [Fertigungsbewertung](/handbook/production/manufacturing-assessment) übersprungen wurde. **Pause ohne Ursache** markiert eine manuelle Pause ohne **Ursache**, gezählt ab **Buchungsqualität seit** in den [Planungseinstellungen](/handbook/production/planning-settings#booking-quality). Eine Pause durch ein pausiertes Los zählt nie. **Außerhalb der Schicht** markiert mindestens 30 Minuten, die eine Person außerhalb der Schicht gebucht hat, die sie an diesem Tag gearbeitet hat, also ihrer Standardschicht oder, an einem Tag mit Schichtausnahme, der Schicht und den Zusatzminuten der Ausnahme. **Gebucht trotz Abwesenheit** markiert Arbeit an einem Tag, an dem die Person ganztägig als abwesend eingetragen ist. Beide Prüfungen zu Personen gelten nur für Mitglieder eines Teams, Außerhalb der Schicht nur für jene mit Standardschicht oder einer Schichtausnahme im Zeitraum. Der Bereich folgt dem Zeitraum und den Filtern.

## Gelernte Schätzungen {#learned-estimates}

Der Bereich **Gelernte Schätzungen** zeigt, wie weit jede Art von Schätzung danebenlag, über alle abgeschlossenen Aufträge, aus denen Glados gelernt hat. Anders als **Schätzgenauigkeit je Fertigungsverfahren** gelten Zeitraum und Filter hier nicht, und solange das Lernen auf **Aus** steht, fehlt der Bereich. Die Tabelle nennt jede **Schätzquelle** der Fertigungsaufträge mit ihren **Aufträge**, ihrer **Korrektur**, dem **Median-Verhältnis** und der **Streuung**. Eine Korrektur von × 1.20 heißt, die Ist-Minuten lagen insgesamt ein Fünftel über dieser Schätzung, und eine hohe Streuung heißt, die Aufträge waren sehr unterschiedlich. **Erwartete und bewertete Komplexität** sagt, wie oft die **Erwartete Komplexität** der Losposition zur Bewertung des Bedieners gepasst hat, mit einer Zeile je Paar. **Prüfminuten** zeigt je Prüfmethode die mittleren Minuten je Stück und die mittlere Rüstzeit, mit der Zahl der Aufträge. [Gelernte Schätzungen](/handbook/production/learned-estimates) erklärt die Quellen.

## Kosten je Maschine {#machine-costs}

**Kosten je Maschine und Monat** zeigt, was die im Zeitraum abgeschlossenen Aufträge gekostet haben, mit einer Zeile je Maschine und einer Spalte je Monat. Unter jeder Summe stehen Maschine und Personal getrennt, und **Ohne Maschine** sammelt Handarbeit und Prüfung. Die Filter gelten auch hier. Ein Auftrag zählt im Monat seines Abschlusses, und die Zeile unter dem Titel sagt, wie viele Aufträge noch keine Kosten haben. Du siehst die Tabelle nur mit **Kosten lesen**.

## Beispiele {#examples}

Eine Planerin öffnet den Reiter am ersten Arbeitstag eines Monats. Dieser Monat hat noch kaum Daten, also wechselt sie auf **Letzter Monat**, um den gerade beendeten Monat anzusehen.

Die Terminplantreue zeigt 72 % mit einem roten Pfeil. Stellst du **Maschine / Pool** der Reihe nach auf jede Maschine, siehst du, welche Maschine ihre Aufträge zu spät fertig hatte.

Ein Los steht unter Verspätete & gefährdete Lose mit der Ursache **Material fehlt**. Das Material ist noch nicht da, und das Los bleibt verspätet, bis es eintrifft.
