---
title: Terminzusage
summary: Was dir die Terminzusage eines Loses und eines Projekts sagt, wo sie erscheint, wann eine Farbe zählt und wer von einer Änderung erfährt.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/promise.py
  - backend/src/modules/fulfillment/application/services/promise_service.py
  - backend/src/modules/fulfillment/application/services/promise_material.py
  - backend/src/modules/fulfillment/application/use_cases/production_promise/notifications.py
  - backend/src/modules/fulfillment/application/use_cases/production_promise/send_promise_digest.py
  - frontend/src/shared/promise/PromiseStatusTag.vue
  - frontend/src/features/workspace/components/ProjectOverviewTab.vue
lastVerified: 2026-12-30
---

Jedes offene Los hat eine Terminzusage: eine Prognose, wann die Teile seines letzten Schritts fertig sind, gemessen an seinem Zieltermin. Sie baut auf den Terminen der Planung auf, schätzt, was diese offen lassen, und folgt jeder Änderung am Plan. Sie liest den Plan nur und verschiebt nie einen Auftrag.

## Was die Farben bedeuten {#statuses}

Der Zieltermin ist der eigene Termin des Loses unter **Gewünschte Lieferung**, sonst der früheste Termin seiner Bedarfe, sonst der **Liefertermin (Eigenfertigung)** seines Projekts. **Sicher** wird mindestens die Sicherheitsreserve an Arbeitstagen vor dem Zieltermin fertig, **Knapp** innerhalb dieser Reserve und **Gefährdet** erst nach dem Zieltermin. **Unbekannt** heißt, dass ein Schritt keine Grundlage für eine Prognose hat. Ein Lieferantenschritt, den noch niemand bestellt hat, zählt frühestens ab heute. Ist er an der Reihe, rückt sein Termin also jeden Tag um einen Tag weiter, bis er bestellt ist. **Kein Zieltermin** heißt, dass es keinen Zieltermin gibt.

## Wo du sie siehst {#where}

Das Tag steht in der Losliste unter dem Datum in der Spalte **Gewünschte Lieferung**, auf der Seite eines Loses neben dem Status und im Losdialog in der Kopfzeile. Die Hinweise daneben, etwa **Im Plan** oder **Verspätet**, lesen nur die geplanten Termine und können von der Terminzusage abweichen. Der Tooltip der Terminzusage sagt, was den Termin bestimmt, und ergänzt bei Bedarf **Die Prognose beruht auf Schätzungen.** oder **Die Prognose beruht auf einem angenommenen Materialtermin.**

Ein abgeschlossenes Los behält seine Terminzusage, wie sie war, und der Tooltip sagt **So festgehalten, wie es beim Abschluss des Loses stand.**

## Wann eine Farbe zählt {#hold-time}

Eine neue Farbe zählt erst, wenn sie die Haltezeit lang gehalten hat, standardmäßig zwei Stunden. Bis dahin behält das Tag die alte Farbe, und der Tooltip sagt zum Beispiel **Wird Gefährdet, sobald das hält.** Springt die Prognose rechtzeitig zurück, ändert sich nichts. Die offenen Aufträge eines Loses, das **Gefährdet** ist, zeigen **Lieferung verspätet**. Das kommt und geht mit der Farbe, also nach derselben Wartezeit.

## Alle Fertigungsteile bereit {#project}

Die **Übersicht** eines Projekts zeigt **Alle Fertigungsteile bereit**. Die späteste Prognose seiner offenen Lose entscheidet, **Bestimmt durch Los** nennt dieses Los, und ein Hinweis wie **3 von 5 Losen grün** zählt die Lose im Plan. Gemessen wird am **Liefertermin (Eigenfertigung)** des Projekts.

## Zusage rot und Verspätet {#late}

Der Reiter **Ausnahmen** listet ein Los, dessen Terminzusage verspätet ist, als **Zusage rot** neben **Verspätet**. **Verspätet** liest nur die Termine der Planung und den eigenen Termin des Loses oder den seines Bedarfs. Die Terminzusage schätzt zusätzlich Arbeit ohne Termin und das Rohmaterial und greift auch auf den Projekttermin zurück. **Zusage rot** wartet die Haltezeit ab, und **Seit** sagt, wann das Los rot wurde.

## Wer davon erfährt {#signals}

Alle mit **Fertigung planen** bekommen eine Benachrichtigung in der App, nie per Mail, wenn eine Terminzusage zwischen **Sicher**, **Knapp** und **Gefährdet** wechselt. Beruht die Prognose auf Schätzungen oder einem angenommenen Materialtermin, steht das dabei. Die Seite **Aufgaben** listet jedes Los mit verspäteter Terminzusage als Blocker. Eine Morgenübersicht listet die verspäteten, knappen und unbekannten Lose.

Die Reserve, die Haltezeit, die angenommene Materiallieferzeit und die Morgenübersicht stellst du unter Einstellungen, **Planung** ein, siehe [Planungseinstellungen](/handbook/production/planning-settings).

## Beispiele {#examples}

**Innerhalb der Reserve.** Die Reserve ist 3 Arbeitstage, der Zieltermin Freitag, 22. Jänner. Die Prognose endet am Mittwoch, 20. Jänner, zwei Arbeitstage früher, also ist die Terminzusage **Knapp**.

**Ein angenommener Materialtermin.** Das Rohmaterial eines Loses ist noch nicht bestellt. Die Terminzusage nimmt an, dass es nach der Standard-Lieferzeit von 10 Tagen kommt, und sagt **Die Prognose beruht auf einem angenommenen Materialtermin.**

**Zusage rot, aber nicht verspätet.** Der zweite Schritt eines Loses hat noch keinen Fertigungsauftrag. Die Termine der Planung enden rechtzeitig, also gibt es kein **Verspätet**, aber die Schätzung für diesen Schritt endet nach dem Zieltermin.
