---
title: So funktioniert Auto-Planen
summary: Wie du Auto-Planen startest, wie du seinen Entwurf prüfst, was die Planungsebene ändert und in welcher Reihenfolge es Aufträge einplant.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/auto_plan.py
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/auto_plan_review.py
  - backend/src/modules/fulfillment/domain/services/scheduling/candidate_ordering.py
  - frontend/src/features/production/components/AutoPlanDialog.vue
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/_redated.py
lastVerified: 2026-12-15
---

Auto-Planen baut die Maschinenwarteschlangen in einem Durchlauf neu auf. Es nimmt die wartenden Aufträge, die es bewegen darf, in einer festen Reihenfolge und legt jeden auf eine Maschine oder einen Pool, rund um die Aufträge, die es nicht anrühren darf. Die Regeln dahinter stehen unter [So plant Auto-Planen Aufträge ein](/handbook/production/auto-plan-rules) und [Wann ein Auftrag starten kann](/handbook/production/auto-plan-timing).

<Message severity="info" :closable="false">
Jeder Lauf endet mit einem Entwurf. Es ändert sich nichts, bis du den Entwurf prüfst und bestätigst.
</Message>

## Ausführen {#run}

Du öffnest Auto-Planen mit dem Button **Auto-Planen** im Tab Lose oder im Tab Kapazität. Der Button braucht **Fertigungsaufträge schreiben** und ist ohne diese Berechtigung deaktiviert, mit einem Tooltip. Im Dialog wählst du die **Planungsebene**, und unter **Einzubeziehende Maschinen** nimmst du das Häkchen bei jeder Maschine weg, die der Lauf in Ruhe lassen soll. **Maschinenzuweisung erlauben** ist standardmäßig aus, ein Auftrag bewegt sich also nur innerhalb seiner Maschine. **Überschreiben von manuell geplanten Terminen erlauben** ist standardmäßig aus, angeheftete Aufträge bleiben also, wo sie sind. **Heute geplante Aufträge ausschließen** ist standardmäßig an, damit die heutige Warteschlange in der Werkstatt nicht durcheinanderkommt. **Reaktionszeit für geplanten Start (Tage)** ist aus der Admin-Einstellung vorbefüllt, und eine Änderung hier gilt nur für diesen Lauf. Sie kommt nach der Lieferung eines Lieferanten und nach der Ankunft des Rohmaterials dazu, nicht nach einem Schritt in der Eigenfertigung.

Es kann immer nur ein Lauf gleichzeitig laufen. Während der Lauf eines anderen läuft, zeigt der Dialog, wer ihn wann gestartet hat, und **Auto-Plan ausführen** bleibt deaktiviert, bis dieser Lauf fertig ist. Schließt du den Dialog während deines eigenen Laufs, läuft der Lauf im Hintergrund weiter, und der Button zeigt ein drehendes Symbol, bis er endet.

## Den Entwurf prüfen {#result}

Ist der Lauf fertig, zeigt der Dialog seinen Entwurf. Noch ist nichts gespeichert, und der Entwurf verfällt nach einer Stunde. Jede Person hat immer nur einen Entwurf. **Entwurf bestätigen** speichert den Entwurf und plant alle Termine neu, dafür brauchst du **Fertigungsaufträge schreiben** und **Fertigung planen**. **Entwurf verwerfen** wirft den Entwurf weg und ändert nichts. Hat jemand inzwischen eine Warteschlange geändert, speichert das Bestätigen nichts, Auto-Planen plant auf den aktuellen Warteschlangen neu, und der Dialog zeigt dir den neuen Entwurf zum Prüfen.

Die Ergebnistabelle zeigt jeden Auftrag, den der Entwurf verschiebt, mit Maschine oder Pool und Zeitfenster **Vorher** und **Nachher**, und jeden Konflikt, den er jetzt hat. Unter der Tabelle nennen zwei Zahlen die Aufträge, die absichtlich unangetastet blieben: angeheftete oder laufende Aufträge und Aufträge, die schon für heute geplant sind.

Aufträge, die der Lauf nicht einplanen konnte, stehen getrennt mit einem Grund darunter. **Wartet auf Material** heißt, das Rohmaterial ist weder eingetroffen noch mit einem Liefertermin bestellt. **Keine geeignete Maschine** und **Kein geeigneter Pool** heißen, nichts im Lauf kann die Arbeit machen. **Kein Pool-Mitglied im Bereich** heißt, es gibt einen geeigneten Pool, aber keine seiner Maschinen war angehakt. **Maschine ausgefallen** heißt, eine geeignete Maschine gibt es, sie hat aber eine offene Ausfallzeit, daher hat der Lauf sie ausgelassen. **Während der Planung geändert** heißt, jemand hat diese Warteschlange während des Laufs geändert, starte Auto-Planen also erneut, um den Auftrag einzuplanen.

**Durch diesen Entwurf neu datiert** listet die Aufträge, die der Lauf nicht eingeplant hat, deren Tag sich aber ändert, sobald der Entwurf gespeichert ist, etwa ein manueller Schritt, der heute beginnen kann, oder ein Schritt nach einer verspäteten Lieferung. Jede Zeile zeigt **Vorher** und **Nachher**, die **Verschiebung** in Tagen und den **Grund** für den neuen Termin. **Alle**, **Früher** und **Später** filtern die Liste, ein Klick auf eine Zeile öffnet den Auftrag, und eine Zeile darunter zählt die Aufträge, die ihren Tag behalten.

**Terminzusagen** listet die Lose und Projekte, deren Terminzusage der Entwurf ändert, mit dem **Zieltermin** und der Zusage **Jetzt** und **Mit dem Entwurf**. Ein Tag **Kippt** markiert eine Zusage, deren Status sich ändert.

## Planungsebene {#planning-level}

Die Planungsebene entscheidet, wie weit der Lauf bei einem Auftrag geht, der noch auf keiner Maschine liegt.

**Pools** ist vorausgewählt. Der Lauf wählt nie eine Maschine, und ein Auftrag, der schon auf einer Maschine liegt, bleibt, wo er ist. Der Lauf darf einen Poolauftrag in einen anderen geeigneten Pool verschieben und gibt einem Auftrag ohne Maschine und ohne Pool einen Pool. Die Werkstatt wählt die Maschine später, wenn der Auftrag gestartet wird.

**Maschinen** behandelt einen Auftrag, der schon auf einer Maschine liegt, so, wie **Maschinenzuweisung erlauben** es sagt, und legt einen Poolauftrag auf jene Maschine seines eigenen Pools, die ihn am schnellsten fertigstellt, hinter die Arbeit, die dort schon wartet. Ein Auftrag ohne Maschine und ohne Pool bekommt nur dann eine Maschine, wenn **Maschinenzuweisung erlauben** an ist.

## In welcher Reihenfolge {#ordering}

Auto-Planen betrachtet die Aufträge in einer festen Reihenfolge. Dringendere Aufträge kommen zuerst. Unter Aufträgen gleicher Dringlichkeit kommt der zuerst, dessen Schritt früher fällig ist, wobei ein Schritt fällig ist, wenn der nächste Schritt seines Loses beginnen muss, zurückgerechnet vom Zieltermin des Loses. Bei jedem weiteren Gleichstand entscheidet die Erstellungsreihenfolge, und die Schritte eines Loses behalten immer ihre Reihenfolge. Wo der Lauf eine Maschine wählen darf, kommt jeder Auftrag auf die Maschine oder das Pool-Mitglied, das ihn zuerst fertigstellt, hinter alles, was vor ihm eingeplant wurde. Dieselben Daten mit denselben Optionen ergeben immer denselben Entwurf. Die Einzelheiten stehen unter [So plant Auto-Planen Aufträge ein](/handbook/production/auto-plan-rules).
