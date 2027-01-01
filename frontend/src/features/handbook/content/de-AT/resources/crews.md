---
title: Teams und Schichten
summary: Wie du Teams mit ihren Mitgliedern, Leitungen und Verfahren anlegst, wie Schichten und ihre Wochenzeiten funktionieren und wer im Tab Teams was ändern darf.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/crew/crews.py
  - backend/src/modules/fulfillment/application/use_cases/crew/shifts.py
  - backend/src/modules/fulfillment/domain/services/crew_rules.py
  - frontend/src/features/crews/views/CrewsView.vue
  - frontend/src/features/crews/components/CrewFormDialog.vue
  - frontend/src/features/crews/components/ShiftFormDialog.vue
lastVerified: 2026-12-30
---

Der Tab **Teams** unter Ressourcen hält fest, wer in der Werkstatt arbeitet, für welche Arbeit die Leute qualifiziert sind und wann sie arbeiten. Die Planung liest ihn für die [Teamauslastung](/handbook/production/crew-load) im Tab Kapazität. Die linke Spalte zeigt die **Teams** und die **Schichten**, die rechte die **Personen** der Teams, erklärt unter [Personen in Teams](/handbook/resources/crew-people). Jede angemeldete Person kann den Tab sehen.

## Ein Team anlegen {#crew}

**Neues Team** öffnet den Teamdialog. **Name** ist Pflicht, **Notiz** ist optional. Unter **Mitglieder** fügst du mit **Personen hinzufügen…** eine Person nach der anderen hinzu. Es erscheinen nur aktive persönliche Konten, nie geteilte Konten oder Dienstkonten. Hak **Leitung** bei den Personen an, die das Team leiten. Ein Mitglied mit deaktiviertem Konto bleibt mit dem Tag **Deaktiviert** im Team und zählt nicht zu dessen Kapazität, bis das Konto wieder aktiv ist.

**Mitglieder übernehmen aus** ist optional und erscheint, sobald es Benutzergruppen gibt. Wähl eine Benutzergruppe, und ihre Personen werden einmal in die Mitgliederliste kopiert. Danach bleibt nichts verknüpft, eine spätere Änderung der Gruppe erreicht das Team also nicht.

## Die Verfahren eines Teams {#methods}

**Fertigungsverfahren** und **Prüfverfahren** sagen, für welche Arbeit die Mitglieder qualifiziert sind. Ein Schritt greift auf jedes Team zu, das sein Verfahren hat, egal ob er auf einer Maschine läuft oder Handarbeit ist. Teams hängen nie an Maschinen. Arbeit, deren Verfahren kein Team hat, erscheint in der Teamauslastung als **Kein Team qualifiziert**.

## Schichten und ihre Zeiten {#shifts}

**Neue Schicht** fragt nach **Name**, **Arbeitszeiten** und einer optionalen **Notiz**. Das Zeitraster hat eine Zeile je Wochentag mit einem **Beginn** und einer **Dauer** in Minuten, höchstens 1440, oder **Geschlossen**. Eine neue Schicht beginnt mit Montag bis Freitag ab 08:00 für 480 Minuten. Die Zeiten sind Ortszeit des Werks, und eine Schicht über Mitternacht zählt zum Tag, an dem sie beginnt.

Werksfeiertage aus Ressourcen, **Feiertage**, schließen jede Schicht. Nur eine Schichtausnahme einer Person öffnet einen Feiertag, und zwar nur für diese Person.

Eine Maschine, die rund um die Uhr läuft, braucht Leute mit Schichten in ihrem Team. Findet ein Auftrag dort 60 Arbeitstage lang niemanden in Schicht, zeigt er **Keine Teamstunden** und bekommt keine Termine.

## Archivieren und wiederherstellen {#archive}

Teams und Schichten werden archiviert, nie gelöscht. **Archivierte anzeigen** listet sie wieder auf, und **Wiederherstellen** holt einen Eintrag zurück. Ein archiviertes Team fällt aus der Personenliste und der Teamauslastung, und seine Leitungen leiten es nicht mehr. Eine archivierte Schicht bleibt die Standardschicht aller, die sie haben, bis jemand eine andere wählt, aber sonst bekommt sie niemand mehr und keine neue Schichtausnahme kann sie nennen.

## Wer was ändern darf {#permissions}

**Teams und Schichten schreiben** ändert hier alles: Teams mit Name, Notiz, Leitungen und Verfahren, ihre Mitglieder und die Schichten. Eine Leitung mit **Eigene Teams pflegen** darf die Teams öffnen, die sie leitet, und Mitglieder hinzufügen oder entfernen, die keine Leitung sind. Name, Notiz, Verfahren und Leitungen bleiben für sie gesperrt, eine Leitung kann also keine Leitung ernennen oder entfernen. Eine Schaltfläche oder ein Feld, das du nicht verwenden darfst, ist deaktiviert, und ein Tooltip nennt die fehlende Berechtigung.

## Beispiele {#examples}

**Ein Frästeam aus einer Benutzergruppe.** Klick auf **Neues Team**, nenn es Fräsen, wähl unter **Mitglieder übernehmen aus** die Benutzergruppe der Fräserei, hak **Leitung** beim Meister an und wähl unter **Fertigungsverfahren** Fräsen. Jeder Frässchritt zählt jetzt gegen dieses Team.

**Eine Leitung nimmt einen neuen Kollegen auf.** Der Meister leitet Fräsen und hat **Eigene Teams pflegen**. Er öffnet das Team mit **Team bearbeiten**, wählt unter **Mitglieder** den neuen Kollegen und speichert.

**Die Spätschicht archivieren.** Die Spätschicht fällt weg, also archivierst du sie in der Liste **Schichten**. Wer sie noch als Standardschicht hat, behält sie, bis jemand unter [Personen in Teams](/handbook/resources/crew-people#planning) eine andere wählt.
