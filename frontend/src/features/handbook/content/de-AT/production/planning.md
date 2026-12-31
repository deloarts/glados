---
title: Planung
summary: Wie du die Plantafel im Reiter Planung liest, was zugesagt und vorläufig bedeutet, welcher Termin für wen zählt und wie du von dort die Zusage verlängerst oder Auto-Planen startest.
sourceRefs:
  - frontend/src/features/production/planning/views/ProductionPlanningView.vue
  - frontend/src/features/production/planning/utils/planningBoardLanes.ts
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/get_schedule_board.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_commitment_overview.py
lastVerified: 2026-12-23
---

Der Reiter **Planung** unter Produktion zeigt die Arbeitstage der nächsten vier Wochen als Tafel, mit einer Bahn pro Maschine und jedem eingeplanten, laufenden und pausierten Auftrag als Block an den Tagen, an denen er geplant ist. Den Plan änderst du hier, indem du [einen Block verschiebst](/handbook/production/planning-moves), mit Auto-Planen oder indem du die Zusage verlängerst.

## Zugesagt und vorläufig {#committed}

Das Band über den Tagen zeigt **Zugesagt bis** mit dem letzten zugesagten Tag. Die Fertigung arbeitet die zugesagten Tage in fester Reihenfolge ab, deshalb ist ein zugesagter Block grün. Spätere Tage sind eine Prognose, die sich mit jeder Änderung verschiebt. Ein vorläufiger Block ist deshalb grau mit gestricheltem Rand, und dort sind nur die Termine der Lose zugesagt. Die Legende unter der Tafel sagt, wann zuletzt zugesagt wurde.

Ein oranger Block ist noch nicht gestartet und verpasst den Tag, für den er zugesagt wurde. Die Fertigung hat weiter den zugesagten Tag, prüf also, ob der Auftrag aufholen kann oder ob der Termin seines Loses wackelt. Eine Uhr auf einem Block sagt, dass sein Los den Zieltermin nicht hält, und wenn du auf den Block zeigst, siehst du den Termin. Ein Block mit rotem Balken links ist überfällig: Er hätte vor heute enden sollen, steht am ersten Tag der Tafel, und sein Tooltip nennt diesen Tag.

## Die Bahnen lesen {#lanes}

Jeder Block zeigt Projekt, Teil und Gesamtzeit des Auftrags. Eine Nadel in der Ecke heißt, dass jemand seinen Tag festgelegt hat, und **Nicht freigegeben** heißt, dass sein Los noch nicht [für die Fertigung freigegeben](/handbook/production/lot-release) ist und deshalb hinter der freigegebenen Arbeit eingeplant wird. Ein Maschinenpool hat eine Bahn für die Aufträge, die noch keine Maschine übernommen hat, mit seinen Maschinen darunter. **Keine Zuweisung** sammelt die Handarbeit und die Aufträge ohne Maschine oder Pool. **Teams über ihren Stunden** zeigt jedes Team, das in einer Woche mehr Stunden braucht, als seine Leute haben, und **Fremdbearbeitung** zeigt die Lieferantenschritte offener Lose.

Klick auf einen Block, um seinen Fertigungsauftrag zu öffnen, oder auf den Namen einer Bahn, um alle ihre Aufträge in einem Dialog zu sehen. In der Ansichtsleiste zeigt **Zeitraum** andere Tage, und **Bahnen** schaltet Bahnen aus und ein, was sich dieser Browser merkt. **Veraltete anzeigen** lässt nur die Bahnen stehen, die eine neue Zusage brauchen. **Hervorheben** markiert die Aufträge eines Projekts, Kunden, Loses, Artikels, einer Priorität oder eines Konflikts und blendet die anderen ab. **Zurücksetzen** hebt all das wieder auf.

## Die Zusage verlängern {#extend}

**Zusage verlängern** sagt jeden offenen Auftrag, der innerhalb des Horizonts beginnt, für seinen Prognosetag zu, zusammen mit den Terminen seiner Lose. Dafür brauchst du **Fertigung planen**, sonst ist die Schaltfläche deaktiviert und ein Tooltip nennt die fehlende Berechtigung. **Auto-Planen** ordnet die Warteschlangen neu, wie unter [Auto-Planen](/handbook/production/auto-plan) beschrieben, und braucht **Fertigungsaufträge schreiben**.

## Welcher Termin zählt {#dates}

Jeder Termin eines Auftrags hat seine Leser. Das geplante Zeitfenster ist die Prognose der Planung, die Planer lesen und die sich mit jeder Änderung verschiebt. Der zugesagte Tag ist das, was der Fertigung gesagt wurde, und er bleibt bis zur nächsten Zusage. Die Terminzusage sagt, ob ein Los bis zu seinem Zieltermin fertig wird, und ist das, was das Büro dem Kunden sagt, siehe [Terminzusage](/handbook/production/promise). Die Basislinie ist der Plan, wie er jeden Morgen stand, aufbewahrt für spätere Vergleiche, siehe [Planungseinstellungen](/handbook/production/planning-settings#baseline).

## Beispiele {#examples}

Am Montag zeigt das Band über den Tagen zugesagt bis Freitag. Zusage verlängern nimmt die Aufträge vom nächsten Montag und Dienstag dazu, und ihre Blöcke werden grün.

Ein Block einer Drehmaschine ist orange. Der Auftrag davor hat länger gedauert, deshalb liegt seine Prognose nach dem zugesagten Tag. Rückst du ihn in der Warteschlange nach vorne, holst du ihn zurück.

Die Teambahn zeigt das Montageteam in der kommenden Woche sechs Stunden drüber. Verschiebst du Handarbeit in die Woche danach oder kommt eine Schicht dazu, verschwindet der Block.
