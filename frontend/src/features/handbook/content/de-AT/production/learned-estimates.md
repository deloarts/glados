---
title: Gelernte Schätzungen
summary: Was der Wert Gelernt neben einer Schätzung bedeutet, wie du seine Begründung liest, aus welchen Aufträgen er lernt und was die erwartete Komplexität einer Losposition beiträgt.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/estimate_learning.py
  - backend/src/modules/fulfillment/domain/services/learning_samples.py
  - backend/src/modules/fulfillment/application/use_cases/learning/sync_learned_estimate_samples.py
  - backend/src/modules/fulfillment/application/use_cases/learning/learned_estimates.py
  - backend/src/modules/fulfillment/application/use_cases/production_lot/position_complexity.py
  - frontend/src/features/production/learning/components/LearnedEstimateValue.vue
  - frontend/src/features/production/lots/components/lot-detail/LotPositionLearning.vue
lastVerified: 2026-12-11
---

Glados vergleicht die tatsächliche Zeit jedes abgeschlossenen Fertigungsauftrags mit seinen Schätzungen und lernt aus dem Unterschied. Das Ergebnis steht als **Gelernt** auf der Seite eines Loses unter den Schritten jeder internen Position, im Dialog des Fertigungsauftrags unter **Geschätzt** und als **Gelernt je Stück** im **Arbeitsplan** eines Fertigungsteils. Geplant wird damit nicht, die Schritte, Auto-Plan und die Terminzusage behalten die Schätzung. Willst du einen gelernten Wert nutzen, trag ihn im Schritt ein.

## Den gelernten Wert lesen {#reason}

Nach dem Wert kommt eine Begründung wie „PDM × 1.20 · 5 Aufträge · gleiche Verfahren“. Der erste Teil nennt die korrigierte Schätzung: **PDM**, **Glados-Schätzung**, wenn die Planung die Schritte geändert hat, **Budgetanteil** aus dem Zeitbudget des Projekts, **Dauer der Planung**, wenn jemand die Dauer des Auftrags eingetippt hat, oder **Ist-Minuten**, wenn es keine Schätzung gibt. × 1.20 heißt, die Arbeit hat ein Fünftel länger gedauert als diese Schätzung. Bei **Ist-Minuten** steht stattdessen eine Zahl Minuten je Stück. Danach kommen die Aufträge, auf denen der Wert beruht. Von mehreren Schätzungen zeigt Glados die beständigste.

## Wie weit das Lernen reicht {#levels}

Der letzte Teil nennt die Stufe, vom feinsten an. **dieses Teil** mischt frühere Aufträge desselben Teils mit denselben Schritten ein. **gleiche Verfahren und Komplexität** nimmt Aufträge mit derselben Folge von Verfahren und derselben **Erwartete Komplexität**, **gleiche Verfahren** lässt die Komplexität weg, **ein gemeinsames Verfahren** nimmt jeden Auftrag, der mindestens ein Verfahren teilt, und **ganze Fertigung** nimmt alle Aufträge. Prüfaufträge lernen nur aus Prüfaufträgen.

Eine Stufe zählt, sobald sie so viele Aufträge hat wie **Mindestanzahl Stichproben**, von Haus aus drei, und ältere Aufträge zählen mit der Zeit weniger. Hat keine Stufe genug, steht **Noch zu wenige Proben** da, und die Schätzung bleibt, wie sie ist.

## Welche Aufträge zählen {#samples}

Alle fünf Minuten holt sich Glados die abgeschlossenen Fertigungsaufträge, auch ältere. Die tatsächliche Zeit ist die Bewertung des Bedieners, sonst die gebuchte Zeit innerhalb der Arbeitszeit. Eine zurückgenommene Fertigmeldung nimmt den Auftrag wieder heraus. Stornierte Aufträge zählen nie, und aus einem gekürzten Auftrag oder einem ohne Stücke oder Minuten lernt Glados nicht. Erfasst wird auch bei ausgeschaltetem Lernen.

## Erwartete Komplexität {#complexity}

**Erwartete Komplexität** ist optional und steht unter den Schritten einer internen Position im Reiter **Ausführung** des Loses. Wähl **Niedrig**, **Normal** oder **Sehr komplex**, wenn ein Teil leichter oder schwerer als üblich ist, dann vergleicht das Lernen es mit Aufträgen derselben Komplexität. [KPIs](/handbook/production/kpi#learned-estimates) zeigt, wie oft deine Wahl zur Bewertung des Bedieners gepasst hat. Du brauchst dafür **Fertigungslose schreiben**, und das Los darf weder abgeschlossen noch storniert sein, sonst ist das Feld deaktiviert und ein Tooltip sagt, warum.

## Einstellungen {#settings}

**Gelernte Schätzungen** unter Einstellungen, **Planung** schaltet zwischen **Aus** und **Nur Anzeigen** um, und vier Felder legen die Gewichtung fest, siehe [Planungseinstellungen](/handbook/production/planning-settings).

## Beispiele {#examples}

**Eine normale Position.** Eine Position über 25 Stück hat laut PDM 30 Minuten Rüstzeit und 4 Minuten je Stück, zusammen 2 h 10 min. Fünf ähnliche Aufträge haben 20 Prozent länger gedauert. Die Position zeigt **Gelernt** 2 h 36 min mit „PDM × 1.20 · 5 Aufträge · gleiche Verfahren und Komplexität“, die Schritte behalten 2 h 10 min.

**Noch zu früh.** Erst zwei Prüfaufträge sind abgeschlossen, also zeigt eine Prüfposition **Noch zu wenige Proben** und behält ihre Schätzung.

**Ein Wiederholteil.** Noch hat keine Stufe genug Aufträge. Ein Teil, das vor ein paar Tagen gefertigt wurde, hat 60 Prozent länger gebraucht als seine PDM-Schätzung. Sein neues Los zeigt „PDM × 1.20 · 1 Auftrag · dieses Teil“. Mit dem vorgegebenen **Ankergewicht (Aufträge)** von 2 zählt die Schätzung wie zwei Aufträge, also bewegt sich der Wert nur ein Drittel des Weges.
