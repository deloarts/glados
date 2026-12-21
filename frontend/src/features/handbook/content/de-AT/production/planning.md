---
title: Planung
summary: Wie du die Plantafel im Reiter Planung liest, was zugesagt und vorläufig bedeutet und wie du von dort die Zusage verlängerst oder Auto-Planen startest.
sourceRefs:
  - frontend/src/features/production/planning/views/ProductionPlanningView.vue
  - frontend/src/features/production/planning/utils/planningBoardLanes.ts
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/get_schedule_board.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_commitment_overview.py
lastVerified: 2026-12-21
---

Der Reiter **Planung** unter Produktion zeigt die Arbeitstage der nächsten vier Wochen als Tafel, mit einer Bahn pro Maschine und jedem eingeplanten, laufenden und pausierten Auftrag als Block an den Tagen, an denen er geplant ist. Du siehst, was der Fertigung zugesagt ist, was noch Prognose ist und wo Leute fehlen. Die Tafel aktualisiert sich von selbst, wenn sich ein Auftrag, ein Los oder eine Maschine ändert. Blöcke ziehst du hier nicht; den Plan änderst du in der [Warteschlange](/handbook/production/queue), mit Auto-Planen oder indem du die Zusage verlängerst.

## Zugesagt und vorläufig {#committed}

Der Balken über den Tagen zeigt, wie weit der Plan zugesagt ist. Die Fertigung arbeitet die zugesagten Tage in fester Reihenfolge ab, deshalb ist ein zugesagter Block voll gefärbt. Spätere Tage sind eine Prognose, die sich mit jeder Änderung verschiebt. Ein vorläufiger Block ist deshalb blass mit gestricheltem Rand, und dort ist nur der Termin jedes Loses zugesagt. Eine Linie markiert, wo die zugesagten Tage enden.

Ein Block mit rotem Rand ist nach dem Tag prognostiziert, für den er zugesagt wurde. Die Fertigung hat weiter den zugesagten Tag, prüf also, ob der Auftrag aufholen kann oder ob der Termin seines Loses wackelt.

Ein Block mit rotem Balken links ist überfällig: Er hätte vor heute enden sollen und ist noch offen. Er steht am ersten Tag der Tafel, und wenn du darüberfährst, siehst du den Tag, an dem er hätte enden sollen.

Die Infoleiste zeigt **Zugesagt bis** mit dem Datum und der Länge des Horizonts in Arbeitstagen sowie die letzte Zusage. Ein rotes Tag zählt die Ressourcen, deren Zusage ausläuft, und nennt sie, wenn du darüberfährst.

## Die Bahnen lesen {#lanes}

Zuerst kommen die Maschinen. Ein Maschinenpool hat eine eigene Bahn für die Aufträge, die noch keine Maschine übernommen hat, und seine Maschinen folgen darunter. Ein Poolblock nennt die Maschine, auf der er voraussichtlich läuft, oder sagt, dass jede Maschine des Pools ihn nehmen kann. **Keine Zuweisung** sammelt die Handarbeit und die Aufträge ohne Maschine oder Pool. **Teams über ihren Stunden** zeigt pro Woche jedes Team, das mehr Stunden braucht, als seine Leute haben, und **Fremdbearbeitung** zeigt die Lieferantenschritte offener Lose vom Bestelltag bis zur erwarteten Lieferung.

Klick auf einen Block, um seinen Fertigungsauftrag zu öffnen. Klick auf den Namen einer Maschine, eines Pools oder auf **Keine Zuweisung**, um alle ihre Aufträge in einem Dialog zu sehen.

Scroll seitwärts, um spätere Tage zu sehen; die Namen der Bahnen und die Tage bleiben stehen. In der Ansichtsleiste zeigt **Zeitraum** andere Tage, weiter vorne oder zurück, und **Bahnen** schaltet einzelne Bahnen aus und ein. Dieser Browser merkt sich, welche Bahnen du ausgeschaltet hast. **Zurücksetzen** zeigt wieder jede Bahn und die nächsten vier Wochen.

## Die Zusage verlängern {#extend}

**Zusage verlängern** sagt jeden offenen Auftrag, der innerhalb des Horizonts beginnt, für seinen Prognosetag zu, zusammen mit den Terminen seiner Lose. Dafür brauchst du **Fertigung planen**, sonst ist die Schaltfläche deaktiviert und ein Tooltip nennt die fehlende Berechtigung. **Auto-Planen** ordnet die Warteschlangen neu, wie unter [Auto-Planen](/handbook/production/auto-plan) beschrieben, und braucht **Fertigungsaufträge schreiben**. Beide Schaltflächen stehen in der Steuerleiste dieses Reiters.

## Beispiele {#examples}

Am Montag zeigt die Infoleiste zugesagt bis Freitag. Zusage verlängern nimmt die Aufträge vom nächsten Montag und Dienstag dazu, und ihre Blöcke werden voll gefärbt.

Ein Block einer Drehmaschine hat einen roten Rand. Der Auftrag davor hat länger gedauert, deshalb liegt seine Prognose nach dem zugesagten Tag. Rückst du ihn in der Warteschlange der Drehmaschine nach vorne, holst du ihn zurück.

Die Teambahn zeigt das Montageteam in der kommenden Woche sechs Stunden drüber. Verschiebst du Handarbeit in die Woche danach oder kommt eine Schicht dazu, verschwindet der Block.
