---
title: Personen in Teams
summary: Wie Standardschicht, Tageshöchstmaß, planbarer Anteil, Abwesenheiten und Schichtausnahmen einer Person bestimmen, mit wie vielen Minuten die Planung rechnet, und wer was davon ändern darf.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/crew/people.py
  - backend/src/modules/fulfillment/domain/services/crew_rules.py
  - backend/src/modules/fulfillment/domain/services/crew_capacity.py
  - backend/src/modules/fulfillment/domain/entities/person_planning.py
  - frontend/src/features/crews/components/PeopleTable.vue
  - frontend/src/features/crews/components/PersonShiftExceptionsDialog.vue
lastVerified: 2026-12-11
---

Die Liste **Personen** im Tab Teams zeigt jedes Mitglied eines Teams einmal, mit seinen **Teams**, **Standardschicht**, **Tageshöchstmaß** und **Planbarer Anteil**. Zusammen bestimmen sie, mit wie vielen Minuten am Tag die [Teamauslastung](/handbook/production/crew-load) bei dieser Person rechnet.

## Standardschicht, Tageshöchstmaß und Anteil {#planning}

**Planung bearbeiten** öffnet drei Felder. **Standardschicht** ist die Schicht, die die Person normalerweise arbeitet. Sie ist optional, aber ohne sie hat die Person keine Minuten zum Planen, außer an Tagen mit einer Schichtausnahme. **Tageshöchstmaß (Minuten)** ist ebenfalls optional und begrenzt jeden Tag auf 1 bis 1440 Minuten. **Planbarer Anteil (%)** ist der Teil der Schicht, mit dem die Planung rechnet, 70 Prozent, solange du nichts änderst.

Wie sich daraus die Minuten eines Tages ergeben, steht unter [Teamauslastung](/handbook/production/crew-load#minutes).

## Abwesenheiten {#absences}

**Abwesenheiten** listet die Tage des Zeitraums, den du mit **Von** und **Bis** einstellst. Für eine neue wählst du den **Tag** und lässt **Ganzer Tag** angehakt, oder du nimmst den Haken weg und trägst die **Minuten abwesend** ein, 1 bis 1440, und klickst auf **Abwesenheit hinzufügen**. Ein Tag hat höchstens eine Abwesenheit, ein zweiter Eintrag am selben Tag ersetzt also den ersten.

## Schichtausnahmen {#shift-exceptions}

**Schichtausnahmen** hält Tage fest, an denen eine Person anders arbeitet. Unter **Ein Tag** wählst du den **Tag** und eine andere Schicht, **Zusätzliche Minuten** am Ende der Schicht des Tages oder beides, und klickst auf **Ausnahme speichern**.

Eine gewählte Schicht braucht an diesem Wochentag Stunden, denn einen freien Tag trägst du als Abwesenheit ein. Eine gewählte Schicht gilt für diese Person auch an einem Werksfeiertag. Zusätzliche Minuten allein verlängern die Standardschicht, deshalb werden sie an einem Werksfeiertag abgelehnt und an einem Tag, an dem die Standardschicht keine Stunden hat. Zusätzliche Minuten zählen wie Schichtminuten, also mal dem Anteil und innerhalb des Tageshöchstmaßes. Eine archivierte Schicht kann keine neue Ausnahme nennen, eine Ausnahme, die sie schon nennt, behält sie aber. Ein Tag hat höchstens eine Ausnahme, eine weitere ersetzt sie.

Unter **Ganze Woche** wählst du **Ein Tag der Woche** und eine **Schicht für die Woche** und klickst auf **Woche setzen**. Die Schicht kommt auf jeden Tag dieser Woche, an dem sie Stunden hat und das Werk offen ist. Feiertage und Tage ohne Stunden werden übersprungen und bleiben, wie sie waren. Zusätzliche Minuten, die an den gesetzten Tagen schon eingetragen sind, bleiben erhalten.

## Wer was ändern darf {#permissions}

Standardschicht, Abwesenheiten und Schichtausnahmen ändert, wer **Teams und Schichten schreiben** hat, oder eine Leitung eines Teams der Person mit **Eigene Teams pflegen**. Tageshöchstmaß und planbarer Anteil brauchen **Teams und Schichten schreiben**. Alle anderen können die Dialoge zum Lesen öffnen. Ein Feld oder eine Schaltfläche, die du nicht verwenden darfst, ist deaktiviert, und ein Tooltip nennt die fehlende Berechtigung.

## Beispiele {#examples}

**Ein begrenzter Tag.** Eine Person arbeitet eine Schicht von 7,5 Stunden, also 450 Minuten, mit 90 Prozent **Planbarer Anteil (%)**, das ergibt 405 Minuten. Ein **Tageshöchstmaß (Minuten)** von 360, also sechs Stunden, begrenzt den Tag auf 360 Minuten.

**Ein halber Tag abwesend.** Dieselbe Person ist am Vormittag weg. Nimm den Haken bei **Ganzer Tag** weg, trag 240 bei **Minuten abwesend** ein und klick auf **Abwesenheit hinzufügen**. Die Planung rechnet an diesem Tag mit 120 Minuten.

**Eine Woche Spätschicht.** Eine Person aus der Frühschicht übernimmt eine Woche lang die Spätschicht, und der Donnerstag dieser Woche ist ein Feiertag. Wähl unter **Ganze Woche** irgendeinen Tag dieser Woche, nimm die Spätschicht und klick auf **Woche setzen**. Montag, Dienstag, Mittwoch und Freitag bekommen die Spätschicht, der Donnerstag bleibt geschlossen, und das Wochenende bleibt frei, weil die Spätschicht dort keine Stunden hat.
