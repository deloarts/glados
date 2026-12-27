---
title: Erwartete Rüstzeit
summary: Wie du die Rüstzeit einträgst, die du für einen einzelnen Fertigungsauftrag erwartest, was sie im Plan ersetzt und was zu tun ist, wenn sich der Auftrag davor ändert.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_order/set_expected_setup.py
  - backend/src/modules/fulfillment/domain/services/expected_setup.py
  - frontend/src/features/production/components/ExpectedSetupDialog.vue
lastVerified: 2026-12-23
---

Die Rüstzeit eines Fertigungsauftrags kommt aus den Schritten seines Loses und ist einmal für das Teil geschätzt. In der Werkstatt hängt die echte Rüstzeit oft davon ab, was davor gelaufen ist: Eine Fräse, die gerade dieselbe Teilefamilie gemacht hat, braucht ein paar Minuten, eine, auf der etwas anderes lief, eine Stunde. Mit **Erwartete Rüstzeit** trägst du die Rüstzeit ein, die du für diesen einen Lauf erwartest, und der Plan rechnet damit statt mit der Schätzung.

## Wo du sie einträgst {#where}

Öffne **Weitere Aktionen** auf der Zeile oder Karte des Auftrags unter [Fertigungsaufträge](/handbook/production/orders) und wähl **Erwartete Rüstzeit**, oder drück **Erwartete Rüstzeit** im Dialog des Fertigungsauftrags. Trag die Minuten unter **Rüstzeit** ein, zwischen 0 und 1440, und speichere. Der Dialog des Auftrags zeigt den Wert dann unter **Erwartete Rüstzeit**.

Nur ein eingeplanter Auftrag nimmt eine erwartete Rüstzeit, weil ein laufender schon gerüstet ist. Dafür brauchst du **Fertigungsaufträge schreiben**, und **Fertigungsaufträge verwalten**, wenn der Auftrag angeheftet ist. Ein Menüeintrag oder eine Schaltfläche, für die dir die Berechtigung fehlt, ist deaktiviert und nennt die Berechtigung.

## Was sie ändert {#effect}

Die geplante Dauer des Auftrags wird seine geschätzte Zeit mit deiner Rüstzeit statt der geschätzten, und sie ist nie kürzer als deine Rüstzeit. Die Planung rechnet ab dem nächsten Lauf mit dieser Dauer, deshalb rücken die Aufträge dahinter auf der Maschine früher oder später. Die Schätzung auf den Schritten des Loses bleibt, wie sie war, und andere Aufträge desselben Teils rechnen weiter damit.

**Entfernen** im Dialog löscht deinen Wert, und die geschätzte Rüstzeit zählt wieder.

## Wenn sich der Auftrag davor ändert {#predecessor}

Glados merkt sich, welcher Auftrag auf der Maschine davor stand, als du den Wert eingetragen hast, weil die Rüstzeit davon abhängt. Kommt durch Umreihen, Verschieben oder Teilen ein anderer Auftrag davor, zeigt die Karte **Rüstzeit nach anderem Auftrag geschätzt**. Dein Wert zählt weiter. Prüf, ob er noch zum neuen Auftrag davor passt, und trag einen neuen Wert ein oder entferne ihn.

## Beispiele {#examples}

Zwei Lose desselben Halters folgen auf der Fräse aufeinander. Die Schätzung sagt 45 Minuten Rüstzeit, aber die Vorrichtung bleibt gespannt. Die Planerin trägt für den zweiten Auftrag 10 Minuten ein, und die Aufträge dahinter rücken vor.

Ein Planer entfernt die erwartete Rüstzeit eines Auftrags, der jetzt auf einer anderen Maschine geplant ist, damit wieder die geschätzten 45 Minuten zählen.

Der Auftrag vor einem mit erwarteter Rüstzeit wird auf einen anderen Tag verschoben. Die Karte zeigt **Rüstzeit nach anderem Auftrag geschätzt**, und die Planerin prüft den Wert gegen den Auftrag, der jetzt davor läuft.
