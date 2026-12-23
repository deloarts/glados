---
title: Lose freigeben
summary: Was es heißt, ein Los für die Fertigung freizugeben, wie die Einstellung Freigabe der Lose bestimmt, wer freigibt, und wie du Lose auf der Plantafel oder auf der Seite des Loses freigibst.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/lot_release.py
  - backend/src/modules/fulfillment/application/services/lot_release.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/release_lots.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_release_candidates.py
  - frontend/src/features/production/planning/components/ReleaseLotsDialog.vue
lastVerified: 2026-12-23
---

Ein Los freizugeben heißt, es für die Fertigung zu öffnen. Die Aufträge eines freigegebenen Loses werden vor den Losen eingeplant, die noch warten, und nur freigegebene Lose werden zugesagt, wenn du die Zusage verlängerst. Ein nicht freigegebenes Los wird trotzdem eingeplant, hinter der freigegebenen Arbeit, damit seine Prognose sichtbar bleibt. Die Freigabe blockiert nie die Arbeit: Ein Bediener kann einen Auftrag eines nicht freigegebenen Loses starten.

## Automatisch, Manuell oder Aus {#mode}

**Freigabe der Lose** im Reiter Planung der Systemeinstellungen legt fest, wer freigibt. **Automatisch** ist die Voreinstellung. Damit wird ein Los freigegeben, sobald es bereit ist, also sein Material im Haus ist oder bis zum Ende des Zusagezeitraums erwartet wird. Glados prüft das jedes Mal, wenn es neu plant, deshalb wird ein Los bald freigegeben, nachdem sein Material eingetroffen ist oder einen Termin bekommen hat. **Manuell** überlässt jede Freigabe der Planung. **Aus** zählt jedes Los als freigegeben, so wie die Werkstatt vor der Freigabe gearbeitet hat.

## Lose auf der Plantafel freigeben {#board}

**Lose freigeben** in der Steuerleiste des Reiters Planung listet die offenen Lose, die noch nicht freigegeben sind. **Material** sagt, ob das Material des Loses **Im Haus** ist, mit seinem Termin **Erwartet** wird oder **Ohne Termin** ist. **Prognose Start** ist der Zeitpunkt, zu dem sein erster Auftrag voraussichtlich beginnt, und **Bereit** sagt, ob das Los automatisch freigegeben würde. Hak die Lose an und drück **Auswahl freigeben**. Eine Warnung nennt die angehakten Lose, die nicht bereit sind, weil ihr Material vielleicht nicht rechtzeitig da ist, aber du kannst sie trotzdem freigeben.

Eine Freigabe markiert nur das Los. Seine Aufträge rücken sofort vor die wartenden Lose, und **Zusage verlängern** sagt die zu, die im Horizont liegen.

## Ein einzelnes Los freigeben {#lot}

Ein offenes Los, das noch nicht freigegeben ist, zeigt **Los freigeben** in der Steuerleiste seiner Seite. Die Übersicht des Loses zeigt **Freigegeben** mit dem Datum und sagt, ob das automatisch geschah, oder nennt die Person, die es freigegeben hat.

## Ein nicht freigegebenes Los erkennen {#marks}

Ein nicht freigegebenes Los trägt das Tag **Nicht freigegeben** in seiner Kopfzeile, auf seinen Blöcken der Plantafel, auf seinen Karten in der Warteschlange, in der Abarbeitungsliste einer Maschine und auf dem Infoscreen, wo seine Aufträge zuletzt stehen. Legst du einen seiner Aufträge auf einem Tag der [Plantafel](/handbook/production/planning-moves) ab, wird das Los ebenfalls freigegeben.

## Berechtigungen {#permissions}

Zum Freigeben brauchst du **Fertigung planen**. Ohne diese Berechtigung sind **Lose freigeben** und **Los freigeben** deaktiviert, mit einem Tooltip, der die Berechtigung nennt.

## Beispiele {#examples}

Das Stangenmaterial für ein Los kommt am Dienstag, und seine Lieferung wird gebucht. Mit **Automatisch** gibt der nächste Planungslauf das Los frei, und das nächste **Zusage verlängern** sagt seine Aufträge zu.

Ein Kunde drängt auf ein dringendes Teil, dessen Material noch keinen Termin hat. Die Planerin gibt das Los trotz Warnung unter **Lose freigeben** frei, damit seine Aufträge vor die wartenden Lose rücken.

Eine Werkstatt, die keine Freigabe will, stellt **Freigabe der Lose** auf **Aus**. Jedes Los zählt als freigegeben, und die Planung arbeitet wie bisher.
