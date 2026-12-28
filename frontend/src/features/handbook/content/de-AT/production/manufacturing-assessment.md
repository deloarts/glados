---
title: Fertigungsbewertung
summary: Wann die Fertigungsbewertung fragt, wie ein fertiger Fertigungsauftrag wirklich gelaufen ist, was du einträgst, wo sie danach steht und was nach einem Storno passiert.
sourceRefs:
  - frontend/src/features/production/queue/components/ManufacturingAssessmentDialog.vue
  - frontend/src/features/production/lots/components/lot-detail/LotProductionOrderRecord.vue
  - frontend/src/features/production/lots/utils/timeComparison.ts
  - frontend/src/features/production/orders/views/ProductionOrderDetailView.vue
  - backend/src/modules/fulfillment/application/use_cases/production_order/record_manufacturing_assessment.py
  - backend/src/modules/fulfillment/domain/services/manufacturing_assessment_rules.py
lastVerified: 2026-12-11
---

Die **Fertigungsbewertung** fragt die Person, die einen Fertigungsauftrag fertiggestellt hat, wie lange er wirklich gedauert hat. Die Schätzungen auf einem Los kommen aus Zeichnung und Verfahren, die Bewertung hält fest, was die Werkstatt tatsächlich gebraucht hat. So lassen sich spätere Schätzungen damit vergleichen und verbessern.

## Wann sie gefragt wird {#when}

Der Dialog öffnet sich von selbst, wenn eine Fertigmeldung den Auftrag fertig macht, er also **Abgeschlossen** ist. Das passiert nach **Abschließen** in der Warteschlange oder auf der Seite einer Maschine und nach **Ergebnis erfassen** an einer QS-Aufgabe, wenn das Ergebnis die letzten Stück abdeckt. Eine Fertigmeldung, nach der noch Stück offen sind, fragt nicht, und eine Fertigmeldung von der Losseite aus auch nicht. Zum Speichern der Bewertung brauchst du **Fertigungsaufträge schreiben**, dieselbe Berechtigung wie für die Fertigmeldung, und bei einem angehefteten Auftrag zusätzlich **Fertigungsaufträge verwalten**. Schaltflächen, für die dir die Berechtigung fehlt, sind deaktiviert und zeigen einen Tooltip.

## Was du einträgst {#fields}

**Tatsächliche Minuten pro Stück** ist Pflicht und nimmt bis zu zwei Nachkommastellen, 3,25 heißt also drei Minuten und fünfzehn Sekunden. **Tatsächliche Rüstminuten** ist optional und nimmt ganze Minuten. Auch **Ohne Bedienung gelaufen (%)** ist optional: Das ist der Anteil der Bearbeitung, der ohne Person an der Maschine lief, so wie du es gesehen hast, von 0 bis 100. **Komplexität** steht auf **Normal**, du kannst auch **Niedrig** oder **Sehr komplex** wählen, ihre Tooltips beschreiben jede Stufe. In **Notiz** schreibst du, was beim nächsten Mal hilft. **Bewertung speichern** geht, sobald die Minuten pro Stück eingetragen sind.

## Überspringen {#skip}

**Überspringen** schließt den Dialog und speichert nichts. Anders lässt sich der Dialog nicht schließen, und es gibt keine Stelle, an der du die Bewertung später nachträgst. Ein übersprungener Auftrag bleibt also ohne Bewertung. Er erscheint dann als **Keine Fertigungsbewertung** im Bereich **Buchungsqualität** des Reiters [KPIs](/handbook/production/kpi#booking-quality).

## Wo sie zu sehen ist {#measured-actuals}

Auf der Losseite bekommt die Karte des Auftrags einen Block **Gemessene Ist-Werte**. Er vergleicht **Geschätzt** und **Tatsächlich** für **Rüsten**, **Pro Stück** und **Gesamt**, und **Abw.** zeigt, wie weit die tatsächliche Zeit über oder unter der Schätzung lag. Die tatsächliche Gesamtzeit ist das Rüsten plus die Menge des Auftrags mal die Minuten pro Stück. Unter der Tabelle stehen **Komplexität**, **Bewertet von** mit dem Zeitpunkt und deine **Notiz**. Der Dialog des Auftrags zeigt dieselben Werte.

## Nach einem Storno {#reversal}

Ein Auftrag hat eine Bewertung. Wird eine Fertigmeldung eines bewerteten Auftrags storniert, siehe [Eine Fertigmeldung korrigieren](/handbook/production/production-order-lifecycle#reverse), läuft der Auftrag wieder. Die nächste Fertigmeldung, die ihn fertig macht, fragt erneut nach der Bewertung, und die neue ersetzt die frühere. Die frühere Bewertung bleibt gespeichert, die Losseite zeigt aber nur die neue. Überspringst du an dieser Stelle, gilt die frühere Bewertung weiter.

## Beispiele {#examples}

**Eine normale letzte Fertigmeldung.** Eine Bedienerin erfasst in der Warteschlange die letzten Stück eines Auftrags über 20. Der Dialog öffnet sich, und sie trägt 3,25 Minuten pro Stück und 15 Rüstminuten ein. **Gemessene Ist-Werte** zeigt eine tatsächliche Gesamtzeit von 80 Minuten.

**Eine Korrektur nach einem Storno.** Eine Planerin storniert die letzte Buchung über 5 Stück desselben Auftrags, weil sie einen Tag zu früh gebucht wurde. Der Bediener erfasst die 5 Stück am nächsten Tag erneut, der Dialog öffnet sich wieder, und er trägt 3,5 Minuten pro Stück und 15 Rüstminuten ein. Die Losseite zeigt jetzt die neuen Werte mit einer tatsächlichen Gesamtzeit von 85 Minuten.

**Überspringen.** Ein Bediener schließt einen Auftrag am Schichtende ab und drückt **Überspringen**. Der Auftrag steht für diesen Zeitraum unter **Keine Fertigungsbewertung** in der **Buchungsqualität**.
