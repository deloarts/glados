---
title: Aufträge auf der Planung verschieben
summary: Wie du einen Fertigungsauftrag auf der Plantafel ziehst oder mit Verschieben bewegst, was ein Ablegen auf einem Tag oder einer Poolbahn bewirkt und wie Rückgängig funktioniert.
sourceRefs:
  - frontend/src/features/production/planning/composables/useBoardPlacement.ts
  - frontend/src/features/production/planning/components/MoveOrderDialog.vue
  - backend/src/modules/fulfillment/application/use_cases/production_order/place_production_order.py
lastVerified: 2026-12-23
---

Auf der [Plantafel](/handbook/production/planning) kannst du einen eingeplanten Auftrag auf einen anderen Tag oder eine andere Maschine verschieben. Ein Verschieben ist eine Entscheidung, die du triffst, weil du etwas weißt, was Glados nicht weiß, etwa einen Termin, den ein Kunde gerade durchgegeben hat. Deshalb ist es verbindlich: Der Auftrag bleibt, wo du ihn hingelegt hast, bis du ihn wieder verschiebst.

## Einen Block ziehen {#drag}

Zieh einen eingeplanten Block auf einen anderen Tag oder eine andere Maschine. Die Tage, auf denen du ablegen kannst, zeigen beim Ziehen einen gestrichelten Rahmen. Legst du ihn auf einem Tag ab, wird der Auftrag dort angeheftet, damit die Planung ihn nie verschiebt, und für diesen Tag zugesagt, damit die Fertigung es sofort erfährt. Die übrigen Aufträge der Maschine plant Glados dann um ihn herum.

Leg einen Block auf der eigenen Bahn eines Pools ab, um ihn an die Planung zurückzugeben, die Maschine und Tag neu wählt. Der Auftrag kommt ans Ende der Warteschlange des Pools. Ein zugesagter Auftrag behält dabei seinen zugesagten Tag.

Ein Ablegen auf einem Tag gibt auch das Los des Auftrags frei, wenn es noch nicht [für die Fertigung freigegeben](/handbook/production/lot-release) war, und die Meldung nach dem Verschieben sagt das.

## Was abgelehnt wird {#refused}

Der Block springt sofort an die neue Stelle, während Glados das Verschieben prüft. Eine Maschine, die das Teil nicht fertigen kann, ein Tag ohne freie Arbeitszeit und Maschinenarbeit auf **Keine Zuweisung** werden abgelehnt, und der Block geht mit einer Meldung zurück, die den Grund nennt. Ziehen kannst du nur eingeplante Aufträge. Hat jemand anderes den Auftrag gerade eben geändert, wird das Verschieben ebenfalls abgelehnt, und die Tafel lädt den aktuellen Stand.

## Rückgängig {#undo}

Die Meldung nach einem Verschieben bietet ein paar Sekunden lang **Rückgängig** an. Damit kommt der Auftrag dorthin zurück, wo er war, mit seinem alten Platz in der Warteschlange, außer ein anderer Auftrag hat diesen Platz inzwischen genommen. Rückgängig stellt auch wieder her, ob der Auftrag vorher angeheftet und zugesagt war. Eine Freigabe, die das Ablegen ausgelöst hat, bleibt, denn eine Freigabe wird nie zurückgenommen.

## Verschieben {#move-to}

Statt zu ziehen kannst du auf den Namen einer Bahn klicken, den Auftrag im Dialog suchen und **Verschieben** wählen. Wähl die **Bahn** und bei einer Maschine den **Tag**, dann drück **Verschieben**. Ein Pool steht als eigene Option da und gibt den Auftrag an die Planung zurück, so wie ein Ablegen auf der Poolbahn.

## Berechtigungen {#permissions}

Zum Verschieben brauchst du **Fertigungsaufträge schreiben**, **Fertigungsaufträge verwalten** und **Fertigung planen**. Ohne sie kannst du nicht ziehen, und **Verschieben** ist deaktiviert, mit einem Tooltip, der die fehlende Berechtigung nennt.

## Beispiele {#examples}

Ein Kunde ruft mit einem festen Termin für Donnerstag an. Ziehst du den Auftrag auf der Fräse auf Donnerstag, wird er dort angeheftet und zugesagt, und die anderen Aufträge der Fräse werden um ihn herum geplant.

Eine Planerin zieht einen Auftrag auf eine Drehmaschine, die den Durchmesser des Teils nicht drehen kann. Der Block springt zurück, und die Meldung nennt den Grund.

Ein Auftrag liegt auf einer Fräse, die nächste Woche einen Stillstand hat. Legst du ihn auf der Poolbahn ab, geht er an die Planung zurück, die Maschine und Tag neu wählt.

Ein Planer legt einen Auftrag auf dem falschen Tag ab und drückt in der Meldung **Rückgängig**. Der Auftrag kommt auf seinen alten Tag und Platz in der Warteschlange zurück.
