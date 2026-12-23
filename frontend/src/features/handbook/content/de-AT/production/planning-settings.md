---
title: Planungseinstellungen
summary: Was jedes Feld des Reiters Planung unter Systemeinstellungen bewirkt, mit Standardwert und Grenzen, von der nächtlichen Basislinie bis zur Terminzusage, den gelernten Schätzungen und dem Planer.
sourceRefs:
  - frontend/src/features/production/components/AdminSettingsTabPlanning.vue
  - backend/src/modules/fulfillment/domain/entities/admin_settings/planning.py
  - backend/src/modules/fulfillment/application/use_cases/admin_settings/update_planning_settings.py
  - backend/src/modules/fulfillment/application/use_cases/production_plan/record_plan_baseline.py
  - backend/src/modules/fulfillment/application/use_cases/production_plan/purge_expired_plans.py
lastVerified: 2026-12-15
---

Der Reiter **Planung** unter Systemeinstellungen enthält die Einstellungen der Planungsfunktionen, die neben dem Planer laufen: die nächtliche Basislinie, die Buchungsqualität, die Terminzusage der Lose, die gelernten Schätzungen und den Planer. Alle, die die Einstellungen öffnen dürfen, können den Reiter lesen. Zum Ändern brauchst du **Einstellungen schreiben**, ohne diese Berechtigung sind alle Felder und **Speichern** deaktiviert und zeigen einen Tooltip. Jedes Speichern steht danach unter **Audit-Protokolle**.

## Basislinie und Aufbewahrung {#baseline}

Jede Nacht hält das System fest, welche Termine der Planer für jeden offenen Auftrag geplant hat, der innerhalb des Horizonts aus **Festgelegter Horizont (Arbeitstage)** startet, und wann jedes offene Los fertig werden soll. Das ist die Basislinie, mit der sich spätere Tage mit dem Plan vergleichen lassen, wie ihn die Werkstatt an diesem Morgen gesehen hat. Sie ändert keinen Termin, und bisher zeigt keine Ansicht sie an. Der Horizont steht standardmäßig auf 5 und nimmt 1 bis 20 Arbeitstage. Ein Arbeitstag ist ein Tag mit Arbeitszeit im Standardkalender der Produktionseinstellungen, Feiertage ausgenommen, und heute zählt mit, wenn heute einer ist.

**Aufbewahrung der Pläne (Tage)** legt fest, wie lange gespeicherte Pläne, darunter die Basislinie, erhalten bleiben. Der Standard ist 400, erlaubt sind 30 bis 3650 Tage, und ältere Pläne werden im selben nächtlichen Lauf gelöscht.

## Beginn der Buchungsqualität {#booking-quality}

**Buchungsqualität seit** lässt sich nur lesen. Es zeigt den Zeitpunkt, zu dem diese Einstellungen zum ersten Mal angelegt wurden, und der Bereich **Buchungsqualität** im Reiter [KPIs](/handbook/production/kpi#booking-quality) zählt Pausen ohne Ursache erst ab dann, weil davor keine Ursache wählbar war. Der Zeitpunkt lässt sich nicht ändern, damit der Bereich nie versteckt oder wieder hervorholt, was er einmal gemeldet hat.

## Terminzusage {#promise}

**Sicherheitsreserve (Arbeitstage)** steht standardmäßig auf 2 und nimmt 0 bis 20, **Haltezeit einer Farbe (Minuten)** steht auf 120 und nimmt 0 bis 1440, und **Angenommene Materiallieferzeit (Tage)** steht auf 10 und nimmt 0 bis 365. **Uhrzeit der Morgenübersicht** steht auf 06:00, und **Morgenübersicht per Mail** ist standardmäßig aus und verschickt nur, solange Mail aktiviert ist. Was jedes dieser Felder bewirkt, erklärt [Terminzusage](/handbook/production/promise).

## Gelernte Schätzungen {#learning}

**Gelernte Schätzungen** steht standardmäßig auf **Nur Anzeigen**, das stellt den gelernten Wert neben jede Schätzung, ohne damit zu planen, und **Aus** blendet ihn aus. Stichproben werden in jedem Fall erfasst. **Ankergewicht (Aufträge)** steht auf 2 und nimmt 0 bis 50, **Halbwertszeit einer Stichprobe (Tage)** steht auf 182 und nimmt 7 bis 3650, **Revisionsschwelle** steht auf 25 % und nimmt 0 bis 100 %, und **Mindestanzahl Stichproben** steht auf 3 und nimmt 1 bis 100. [Gelernte Schätzungen](/handbook/production/learned-estimates#settings) erklärt sie.

## Planer {#scheduler}

**Zeitbudget der Engine** begrenzt einen Lauf des Planers standardmäßig auf 10 Sekunden, erlaubt sind 1 bis 120. Ein längerer Lauf wird als fehlgeschlagen erfasst, die Plantermine des letzten erfolgreichen Laufs bleiben, und der Zeitplan gilt als veraltet, bis der nächste Lauf gelingt.

**Mit Personen planen** ist standardmäßig eingeschaltet. Eingeschaltet wartet der Planer auf Teammitglieder in Schicht, die noch Minuten frei haben, und ausgeschaltet terminiert er nur nach den Maschinen.

## Freigabe der Lose {#release}

**Freigabe der Lose** legt fest, wer ein Los für die Fertigung freigibt. **Automatisch**, die Voreinstellung, gibt ein Los frei, sobald sein Material im Haus ist oder bis zum Ende des Zusagezeitraums erwartet wird, **Manuell** überlässt das der Planung, und **Aus** zählt jedes Los als freigegeben. [Lose freigeben](/handbook/production/lot-release) erklärt, was eine Freigabe ändert.

## Beispiele {#examples}

**Den Horizont lesen.** Der Horizont ist 5 Arbeitstage, und der Standardkalender arbeitet von Montag bis Freitag. Die Basislinie, die an einem Donnerstag entsteht, umfasst die Aufträge, die vor dem nächsten Donnerstag starten.

**Die Aufbewahrung verkürzen.** Eine Administratorin senkt **Aufbewahrung der Pläne (Tage)** von 400 auf 200 und klickt auf **Speichern**. Im nächsten nächtlichen Lauf wird jeder gespeicherte Plan gelöscht, der älter als 200 Tage ist, und er lässt sich nicht zurückholen.

**Das Lernen ausschalten.** Die Werkstatt will die Losseiten eine Zeit lang ohne gelernte Werte sehen. Ein Administrator stellt **Gelernte Schätzungen** auf **Aus** und speichert. Die gelernten Werte verschwinden, Stichproben werden weiter erfasst, und mit **Nur Anzeigen** kommen die Werte wieder.
