---
title: Teamauslastung
summary: Wie die Tabelle Teamauslastung im Tab Kapazität die Personenminuten, die die eingeplante Arbeit braucht, mit den Minuten der Teammitglieder vergleicht, je Team, Schicht und Woche.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/crew_capacity.py
  - backend/src/modules/fulfillment/application/services/crew_load_service.py
  - frontend/src/features/production/planning/components/CrewLoadTable.vue
  - frontend/src/features/production/utils/capacityUtilization.ts
lastVerified: 2026-12-11
---

Die Tabelle **Teamauslastung** steht im Tab [Kapazität](/handbook/production/capacity) unter den Maschinentabellen. Sie zeigt, ob die Teams mit der Arbeit mitkommen, die der Zeitplan eingeplant hat. Jede Wochenzelle zeigt die Personenstunden, die die Arbeit braucht, gegen die Stunden, die die Mitglieder haben. Die Tabelle erscheint, sobald es mindestens ein Team gibt, und sie verschiebt nie einen geplanten Termin.

## Die Minuten einer Person {#minutes}

Die Minuten einer Person an einem Tag sind die Minuten ihrer Schicht an diesem Tag mal ihrem **Planbarer Anteil**, begrenzt durch ihr **Tageshöchstmaß**, abzüglich einer stundenweisen Abwesenheit. Eine ganztägige Abwesenheit, ein Werksfeiertag oder ein Tag ohne Schicht ergibt nichts. Diese Werte stellst du unter [Personen in Teams](/handbook/resources/crew-people#planning) ein.

## Was ein Schritt braucht {#demand}

Ein Schritt braucht sein Rüsten zur Gänze. Seine Bearbeitung braucht nur Personen, solange sie bedient läuft, und dieser Teil wird mit dem **Bedienanteil** der Maschine multipliziert. Der Teil ohne Bedienung, also **Ohne Bedienung (%)** des Schritts oder sonst der Standard der Maschine, braucht niemanden. Ein Schritt ohne Maschine ist durchgehend bedient und bindet eine ganze Person. All das wird mit **Benötigte Personen** des Verfahrens multipliziert. Die Minuten verteilen sich gleichmäßig über die Zeit, in die der Zeitplan den Auftrag gelegt hat, und es zählt nur, was ab jetzt noch kommt.

## Zeilen und Spalten {#rows}

Jedes Team bekommt eine Zeile je Schicht. Eine Person zählt in der Zeile der Schicht, die sie an dem Tag arbeitet, also ihrer Standardschicht oder an einem Tag mit Schichtausnahme der Schicht, die die Ausnahme nennt. Arbeit außerhalb jeder Schicht landet in **Außerhalb jeder Schicht**. Ein Schritt zählt in jedem Team, das sein Verfahren hat, und eine Person in zwei Teams zählt in beiden, eine Teamzeile ist also eine Obergrenze. Die Zeile **Ganzer Betrieb** zählt alle Arbeit und alle Personen einmal und ist genau. **Kein Team qualifiziert** erscheint, wenn Arbeit ein Verfahren hat, das kein Team abdeckt.

Die Wochenspalten folgen dem **Zeitraum** und beginnen heute. **Nächste 4 Wochen** rechnet die 28 Tage ab heute zusammen, egal welcher Zeitraum gewählt ist. Eine Zelle wird ab 70 Prozent orange und über 100 Prozent rot, und sie ist immer rot, wenn Arbeit auf keine verfügbaren Stunden trifft.

## Warum nahe Wochen überlastet wirken {#not-levelled}

Der aktuelle Zeitplan setzt Handarbeit auf ihren frühesten Start, ohne gemeinsame Reihe, deshalb sind die Zeilen je Schicht nicht ausgeglichen und nahe Wochen können überlastet wirken. Beurteil ein Team daher nach **Nächste 4 Wochen**. Personen ohne Standardschicht stehen unter der Tabelle, und sie zählen nur an Tagen mit einer Schichtausnahme.

## Beispiele {#examples}

**Rüsten und Bearbeiten.** Ein Schritt hat 60 Minuten Rüsten und 100 Stück zu je 2 Minuten. Er läuft zu 50 Prozent ohne Bedienung auf einer Maschine mit 100 Prozent **Bedienanteil**, und sein Verfahren braucht 2 bei **Benötigte Personen**. Von den 200 Minuten Bearbeitung bleiben 100 bediente Minuten, der Schritt braucht also 60 plus 100, mal 2, das sind 320 Minuten oder 5,3 Stunden.

**Eine Person in zwei Teams.** Eine Schweißerin ist Mitglied von Schweißen und von Montage. Ihre Stunden zählen in beiden Teamzeilen, und ein Schritt, dessen Verfahren beide Teams haben, zählt ebenfalls in beiden. Die Zeile **Ganzer Betrieb** zählt die Schweißerin und den Schritt einmal, schau also dort nach, wenn sich Teams überschneiden.
