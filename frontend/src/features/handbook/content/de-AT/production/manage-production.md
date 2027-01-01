---
title: Produktion verwalten
summary: Wie du Lospositionen auf einer Maschine oder in einem Maschinenpool an die hauseigene Fertigung vergibst, und wo die konkrete Maschine gewählt wird.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_order/assign_internal_position.py
  - backend/src/modules/fulfillment/application/use_cases/production_order/reassign_production_order_machine.py
  - backend/src/modules/fulfillment/domain/services/production_order_rules.py
  - backend/src/modules/fulfillment/domain/services/lifecycle/intents.py
lastVerified: 2027-01-01
---

Mit „Produktion verwalten“ vergibst du Lospositionen an die hauseigene Fertigung. Klick im Tab Lose auf **Produktion verwalten**, um Schritte über viele Lose hinweg abzuarbeiten. Bei einem einzelnen Los klickst du auf **Verwalten** und öffnest **Produktion verwalten**, oder du klickst bei einer Position auf **Intern vergeben**, das **Position intern vergeben** öffnet. Jede Vergabe legt eingeplante Fertigungsaufträge für die Werkstatt an. **Produktion verwalten** braucht **Fertigungslose schreiben** und **Fertigungsaufträge schreiben**, weil das Vergeben Fertigungsaufträge anlegt, und ist ohne sie deaktiviert, mit einem Tooltip, der die fehlende Berechtigung nennt.

## Der übliche Ablauf {#flow}

Eine Position, die eine Maschine braucht, wird an eine Maschine oder, häufiger, an einen Maschinenpool vergeben. Die Warteschlange des Pools bekommt dann echte Termine aus den Kalendern seiner Maschinen. Die konkrete Maschine wird spätestens beim Start des Auftrags gewählt.

## Eine Position vergeben {#commit}

Wähl unter **Maschine oder Pool** eine Maschine oder einen Pool, und jede ausgewählte Zeile geht dorthin. Schritte, die du vorher ausgewählt hast, bleiben ausgewählt, wenn sie dort gefertigt werden können. Mit eingeschaltetem **Smart-Filter** schränkt die Wahl die Liste außerdem auf Lose ein, die sie fertigen kann. Wählst du nichts, geht jede Zeile an ihren am besten passenden Pool, der neben der Zeile steht, und ein Hinweis sagt das, bevor du auf **Zuweisen** klickst. Eine Zeile, die sich nicht zuweisen lässt, sagt warum, zum Beispiel dass kein Pool ihre Verfahren abdeckt oder dass ihr Auftrag eine Maschine braucht. **Zuweisen** schickt alle anderen Zeilen ab, und eine abgelehnte Zeile bleibt mit ihrem Grund in der Liste. Eine Position mit nur manuellen Schritten nimmt **Ohne Maschine einplanen**, und eine Prüfposition geht nur an eine QS-Maschine. Hast du eine QS-Maschine gewählt, kannst du auch Prüfschritte anklicken, deren Auftrag noch keine Maschine hat.

**Menge** nimmt ganze Stück bis zur offenen Menge. Im Tab Lose werden archivierte Maschinen und Pools nicht angeboten, weil sie keine neuen Aufträge annehmen. Bei einem einzelnen Los und beim Start eines Auftrags stehen sie mit ihrem Tag am Ende der Liste und lassen sich nicht wählen. In **Position intern vergeben** kannst du eine Position mit **Maschine hinzufügen** auf mehrere Maschinen aufteilen, jede mit eigener **Menge**, während **Zugewiesen** und **Verbleibend** zeigen, was übrig ist. Positionen, deren Fertigungsauftrag noch keine Maschine hat, stehen unter **Benötigt eine Maschine**.

## Zeiten korrigieren {#times}

Im Tab Lose zeigt jede neue Vergabe auch **Rüstzeit (min)**, **Zeit/Stück (min)** und **Ohne Bedienung (%)** ihres Schritts, bei einer Position mit mehreren Schritten für jeden Schritt. **Zuweisen** speichert zuerst die geänderten Zeiten und legt dann den Auftrag an, er startet also mit der richtigen Dauer. Lassen sich die Zeiten nicht speichern, wird die Zeile nicht zugewiesen und bleibt mit ihrem Grund stehen.

Die Zeiten gehören zum Schritt dieses Loses. Eine Änderung gilt auch für die anderen eingeplanten und pausierten Aufträge des Schritts, auch wenn du nur einen Teil der Stück vergibst, aber nicht für das Fertigungsteil. Das nächste Los beginnt also mit den Zeiten des Teils. Ein leeres Feld **Ohne Bedienung (%)** übernimmt den Standard der Maschine, siehe [Anteil ohne Bedienung eines Schritts](/handbook/production/lots#unattended). Eine Zeile, die nur einem bestehenden Auftrag eine Maschine gibt, zeigt keine Zeiten.

## Aus der Schrittliste {#step-list}

Nachdem du auf der Losseite auf **Verwalten** geklickt hast, vergibt die Spalte **Maschine / Bestellung** der Schrittliste eine Position nach der anderen. Für eine nicht zugewiesene Position bietet sie geeignete Maschinen und Pools, offene Bestellungen, **Bestellung anlegen…** und, für manuelle Positionen, **Ohne Maschine einreihen**. Eine Wahl vergibt alle offenen Stück, und eine Bestellposition zählt in Stück, ohne Preis und ohne Termine. Bei einem eingeplanten oder pausierten Auftrag ändert dieselbe Spalte seine Maschine oder seinen Pool, außer der Auftrag ist angeheftet. Deine Wahl wartet, bis du auf **Speichern** klickst. Nur eine neue Bestellung wird sofort angelegt.

## Die Maschine festlegen {#resolve}

Ein Poolauftrag steht auf dem Board in der Spalte seines Pools und trägt in der Liste ein Tag **Pool**, bis er eine Maschine hat, die auf einem von vier Wegen gewählt wird. Der Dialog **Fertigungsauftrag starten** fragt nach der **Maschine** und bei einem gemeinsamen Konto auch nach dem **Bediener**. Du kannst die Karte auf dem [Board](/handbook/production/orders#board) in eine Maschinenspalte ziehen, in der Schrittliste eine Maschine wählen oder [Auto-Planen](/handbook/production/auto-plan) auf der Ebene **Maschinen** ausführen.

Ein Auftrag kann nur starten, solange sein Los nicht pausiert ist und Stück aus dem vorherigen Schritt oder Rohmaterial verfügbar sind.

## Aufträge ohne Maschine {#no-machine}

Ein Auftrag, der eine Maschine braucht, aber weder Maschine noch Pool hat, bekommt keine Termine. Er steht in der Spalte **Keine Maschine zugewiesen** der Warteschlange mit einer Warnung, bis ihn jemand vergibt, zum Beispiel unter **Benötigt eine Maschine**.

## Beispiele {#examples}

Eine Position über 20 Stück wird in **Position intern vergeben** aufgeteilt, 12 auf eine Drehmaschine und 8 auf eine andere. Zwei eingeplante Aufträge entstehen, einer je Maschine.

Eine Fräsposition geht an den Fräspool. An ihrem Tag klickt der Bediener auf **Starten**, wählt die freie Maschine, und der Auftrag läuft dort.
