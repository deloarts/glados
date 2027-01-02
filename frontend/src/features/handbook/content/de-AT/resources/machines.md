---
title: Fertigungsmaschinen
summary: Wie du eine Fertigungsmaschine, ihre Arbeitszeiten, Kalenderausnahmen und Stillstände einrichtest und wie sie sich jeweils auf die Planung auswirken.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_machine/create_machine.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/archive_machine.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/working_hours.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/calendar_exceptions.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/downtimes.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/move_machine.py
  - backend/src/modules/fulfillment/domain/services/production_machine_rules.py
  - backend/src/modules/fulfillment/domain/services/production_machine_status_rules.py
  - backend/src/modules/fulfillment/domain/services/machine_downtime_rules.py
  - backend/src/modules/fulfillment/application/use_cases/crew/machine_planning.py
  - backend/src/modules/fulfillment/domain/entities/machine_planning.py
  - frontend/src/features/production-machines/components/MachinePlanningDialog.vue
  - backend/src/modules/fulfillment/application/use_cases/cost_rate/cost_rates.py
  - backend/src/modules/fulfillment/application/use_cases/production_order_cost/sync_production_order_costs.py
  - frontend/src/features/production-machines/components/CostRatesDialog.vue
lastVerified: 2027-01-01
---

Die Liste **Fertigungsmaschinen** enthält jede Maschine, auf der die Planung Arbeit einplanen kann. Eine Maschine sagt, welche Fertigungsmethoden sie kann, wann sie arbeitet und wann sie steht, und die Planung legt einen Auftrag nur auf eine Maschine, die alle seine Schritte kann und Arbeitszeit hat.

## Eine Maschine einrichten

**Interner Name**, **Hersteller** und **Modell** sind Pflicht. **Fähigkeiten** listet die Fertigungsmethoden, die die Maschine kann. **Max. Bauteilgröße** ist optionaler freier Text, etwa 3000 x 1500 mm, und **Notiz** nimmt alles andere. Hak **QS- / Messmaschine** bei einer Messmaschine an: Sie übernimmt nur Prüfarbeit, nie Fertigung, deshalb werden ihre Fähigkeiten geleert und das Feld gesperrt.

## Status

Die Spalte **Status** setzt Glados selbst. Eine Maschine zeigt Steht, solange ein Stillstand offen ist. Sonst zeigt sie Läuft, wenn einer ihrer Aufträge in Arbeit ist, Pausiert, wenn einer pausiert ist, und andernfalls Leerlauf.

## Arbeitszeiten und Ausnahmen {#working-hours}

**Standardkalender** in der Werkzeugleiste legt die Wochenstunden fest, die jede Maschine ohne eigene Zeiten verwendet, und auch Handarbeit wird darin geplant. Zum Speichern brauchst du die Berechtigung **Fertigungsmaschinen schreiben**.

**Kalender verwalten** in einer Zeile öffnet den Kalender einer Maschine. Unter **Arbeitszeiten** folgt **Globalen Standard verwenden** dem Standardkalender, während **Eigene Überschreibung** der Maschine eigene Wochenschichten gibt. **Kalenderausnahmen** ändern ein einzelnes Datum, höchstens eine pro Datum: Hak **Geschlossen** für einen freien Tag an, oder setz einen **Beginn** und die verfügbaren Minuten, 0 bis 1440, für ein Wartungsfenster oder eine Zusatzschicht. Eine Ausnahme öffnet eine Maschine auch an einem Feiertag. Ein Tag, den eine Ausnahme schließt, bleibt auch für Arbeit ohne Bedienung geschlossen.

## Stillstände {#downtimes}

Ein Stillstand hält fest, dass eine Maschine nicht arbeiten kann. **Beginn** ist Pflicht, ein leeres **Ende** heißt, dass er noch läuft, und **Grund** ist Defekt, Wartung, Werkzeugwechsel, Kein Bediener, Kein Material oder Sonstiges, dazu eine optionale **Notiz**. Eine Maschine kann nur einen laufenden Stillstand haben, und beendete Stillstände einer Maschine dürfen sich nicht überschneiden. Die Planung lässt die Zeit aus, in der eine Maschine steht, und Auto-Plan überspringt sie. **Stillstände** in der Werkzeugleiste listet sie für alle Maschinen.

## Planung mit Personen {#planning}

**Planung verwalten** findest du im Menü, das ein Rechtsklick auf die Zeile einer Maschine öffnet. **Bedienanteil** sagt, wie viel einer Person die Maschine bindet, während sie bedient läuft, 100 Prozent, solange du nichts änderst. Wer zwei Maschinen gleichzeitig bedient, zählt also an jeder mit 50 Prozent. **Standardanteil ohne Bedienung** ist der Teil der Bearbeitung, der ohne Personen läuft, 0 Prozent, solange du nichts änderst, und gilt für jeden Losschritt, der keinen eigenen Wert hat. Diese beiden liest die [Teamauslastung](/handbook/production/crew-load) schon heute. **Planbarer Anteil**, 90 Prozent, solange du nichts änderst, und **Zeiten ohne Bedienung**, also wann die Maschine über ihren Kalender hinaus ohne anwesende Person laufen darf, liest nur der neue Planer in seinen Vergleichsläufen, sie verschieben also noch keinen geplanten Termin. Jeder Anteil liegt zwischen 0 und 100 Prozent, und die Zeiten ohne Bedienung sind anfangs an jedem Tag geschlossen. Zum Speichern brauchst du **Fertigungsmaschinen schreiben**; ohne sie sind die Felder gesperrt und **Speichern** ist deaktiviert, mit einem Tooltip.

## Stundensätze {#hourly-rates}

Ein Stundensatz sagt, was eine Stunde kostet, ab dem Tag in **Gültig ab** und bis der nächste Satz beginnt. Ändern sich die Kosten, leg einen neuen Satz an, statt den alten zu ändern. Ein Satz darf in der Vergangenheit beginnen. An einem Tag kann nur ein Satz beginnen.

**Maschinenstundensatz** findest du im Menü, das ein Rechtsklick auf die Zeile einer Maschine öffnet, und auf der Seite der Maschine. Er enthält die Kosten der Maschine allein, etwa Abschreibung, Energie, Raum und Wartung, und wird als **Ohne Personal** angezeigt. **Personalstundensätze** in der Werkzeugleiste enthält, was eine Person pro Stunde kostet, ein Satz für **Fertigung** und einer für **Konstruktion**. **Mit Personal** zählt den Satz der Fertigung zur Maschine dazu, im Ausmaß ihres **Bedienanteils**. Eine Maschine mit 42,00 kostet bei einem Personalstundensatz von 50,00 und einem Bedienanteil von 50 Prozent mit Personal 67,00.

Wenige Minuten nachdem ein Fertigungsauftrag fertig ist, berechnet Glados seine Kosten mit den Sätzen dieses Tages und behält sie. Ein späterer Satz ändert sie nicht. Ein Auftrag, für dessen Tag es noch keinen Satz gibt, bekommt seine Kosten, sobald du einen einträgst, der den Tag abdeckt. Ab dann stehen Betrag und Beginn der verwendeten Sätze fest und du kannst sie nicht löschen, nur ihre Notiz lässt sich noch ändern. Prüf einen neuen Satz also vor dem Speichern, vor allem wenn er in der Vergangenheit beginnt.

Du siehst die Sätze nur mit der Berechtigung **Kosten lesen** und änderst sie mit **Kosten schreiben**.

## Die Liste verwalten

Zum Anlegen und Bearbeiten von Maschinen, ihren Kalendern und Stillständen, zum Verschieben und zum Archivieren oder Wiederherstellen brauchst du die Berechtigung **Fertigungsmaschinen schreiben**. Ohne sie sind die Schaltflächen deaktiviert. Eine Maschine lässt sich nicht archivieren, solange sie noch eingeplante, laufende oder pausierte Fertigungsaufträge hat. Nach dem Bearbeiten, Archivieren und Wiederherstellen wird der Zeitplan neu berechnet. **Maschine ansehen** öffnet die Seite der Maschine.

Die Reihenfolge der Liste ist auch die Reihenfolge der Plantafel und jeder Maschinenliste. Darfst du Fertigungsmaschinen bearbeiten, zeigt die erste Spalte in jeder Zeile einen Griff. Halt den Griff fest und zieh die Zeile an ihren neuen Platz; eine Linie zeigt, wo sie landet. Der Griff erscheint nur, solange keine Sortierung, Suche, kein Filter und kein **Gruppieren nach** aktiv ist, weil die Zeilen dann in einer anderen Reihenfolge stehen. Neue Maschinen kommen ans Ende.

## Beispiele

**Ein neuer Laser.** Leg den Laser mit Hersteller und Modell an und wähl Laserschneiden unter **Fähigkeiten**. Er arbeitet zu den Standardzeiten, und Auto-Plan kann jetzt Laserschritte auf ihn legen.

**Ein zusätzlicher Samstag.** Füg unter **Kalenderausnahmen** der Drehmaschine den nächsten Samstag mit **Beginn** 06:00 und 480 Minuten hinzu. Die Drehmaschine arbeitet an dem Tag von 06:00 bis 14:00, obwohl ihre Wochenstunden den Samstag frei lassen.

**Ein Defekt.** Leg einen Stillstand mit **Grund** Defekt an und lass **Ende** leer. Die Maschine zeigt Steht, und Auto-Plan plant um sie herum. Läuft sie wieder, beende den Stillstand.
