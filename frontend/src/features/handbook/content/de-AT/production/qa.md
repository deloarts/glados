---
title: QS-Prüfungen
summary: Wie du die Prüfungen unter den Fertigungsaufträgen findest, eine startest, Nachweise anhängst und ihr Ergebnis erfasst.
sourceRefs:
  - frontend/src/features/production/orders/views/ProductionOrderDetailView.vue
  - frontend/src/features/production/orders/components/detail/OrderDetailControls.vue
  - backend/src/modules/fulfillment/adapters/outbound/persistence/repositories/production_order_repository.py
lastVerified: 2026-12-30
---

Eine Prüfung ist eine Position eines Loses wie jede andere, mit einem eigenen Fertigungsauftrag. Der Auftrag wird eingeplant, sobald das Los angelegt ist. Ist **Qualitätsprüfung erforderlich** unter Systemeinstellungen, Produktion eingeschaltet, bekommt jedes neue Los, dessen Arbeitsplan nicht mit einer Prüfung endet, eine angehängt.

## Prüfungen finden {#list}

**Nur Prüfungen** in der Ansichtsleiste der [Fertigungsaufträge](/handbook/production/orders#views) behält die Prüfaufträge. Schalte **Nicht bereite ausblenden** dazu, um nur die zu sehen, die jetzt starten können. Die Spalte **Nachweise** zeigt die Dateien, die zu jedem Auftrag hochgeladen sind, und ein Klick auf eine öffnet sie. Sie braucht **Qualitätsprüfungen erfassen**.

## Die Seite der Prüfung {#task}

Ein Prüfauftrag öffnet die [Seite, die jeder Fertigungsauftrag hat](/handbook/production/orders#order), mit ein paar Ergänzungen. Rechts stehen zuerst die Prüfmethode, ihre Prüfanweisung und ob sie einen Nachweis braucht, und die Nachweisdateien stehen unter den Ergebnissen. Nachweise sehen nur Personen mit **Qualitätsprüfungen erfassen**.

**Starten**, oder **Fortsetzen** bei einem pausierten Auftrag, startet die Prüfung. Das braucht **Fertigungsaufträge schreiben** und **Qualitätsprüfungen erfassen** und wartet, bis der Schritt davor Stück fertig hat. **Ergebnis erfassen** öffnet den Dialog mit **Angenommen** und **Zurückgewiesen**, erklärt in [Fertigmeldungen erfassen](/handbook/production/completions#rejects). Deckt das Ergebnis die letzten Stück ab und schließt den Auftrag ab, öffnet sich die [Fertigungsbewertung](/handbook/production/manufacturing-assessment), wie in der Warteschlange. **Dokument hinzufügen** nimmt Fotos oder Dateien direkt in die Nachweise, und **Prüfbericht** druckt den Bericht des Loses. Ohne die Berechtigungen sind diese Schaltflächen deaktiviert, und ihr Tooltip nennt die Berechtigung, die sie brauchen.

## Nachweise {#evidence}

Verlangt die Prüfmethode einen Nachweis, lässt sich das Ergebnis erst erfassen, wenn ein Messprotokoll hochgeladen ist. Die Seite des Auftrags zeigt das als Warnung. Lad das Protokoll im Nachweisbereich hoch oder fotografier es mit **Dokument hinzufügen** am Tablet oder Handy. Ist ein Ergebnis gebucht, bleibt das letzte Protokoll: Lad zuerst das richtige hoch und lösch dann das falsche. Der Verlauf des Loses nennt jedes gelöschte Protokoll.

## Beispiele

Ein Los mit 12 Wellen ist fertig gedreht. Sein Prüfauftrag zeigt **Bereit**. Öffne ihn, klick auf **Starten**, miss die Wellen und erfasse mit **Ergebnis erfassen** 12 **Angenommen**.

Eine Prüfung warnt, dass ein Nachweis fehlt. Öffne sie, lad das Messprotokoll im Nachweisbereich hoch, und **Ergebnis erfassen** kann das Ergebnis speichern.

Du willst die Prüfungen der letzten Woche sehen. Schalte **Nur Prüfungen** und **Fertiggestellte zeigen** ein und filtere **Geplantes Ende** nach der Woche.
