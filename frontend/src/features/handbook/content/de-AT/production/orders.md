---
title: Fertigungsaufträge
summary: Wie der Reiter Fertigungsaufträge jeden Fertigungsauftrag als Liste oder als Board zeigt und wie du Aufträge findest, startest, pausierst, teilst und zusammenführst.
sourceRefs:
  - frontend/src/features/production/orders/views/ProductionOrdersView.vue
  - frontend/src/features/production/orders/components/ProductionOrdersTable.vue
  - frontend/src/features/production/orders/components/ProductionOrdersViewsBar.vue
  - frontend/src/features/production/orders/composables/useProductionOrderRowMenu.ts
  - frontend/src/features/production/orders/utils/productionOrderCellWarnings.ts
  - frontend/src/features/production/orders/views/ProductionOrderDetailView.vue
  - frontend/src/features/production/orders/components/detail/OrderDetailControls.vue
  - frontend/src/features/production/queue/components/ProductionQueueBoard.vue
  - frontend/src/features/production/queue/components/ProductionOrderCard.vue
  - frontend/src/features/production/queue/components/ProductionOrderPauseDialog.vue
  - backend/src/modules/fulfillment/adapters/outbound/persistence/repositories/production_order_repository.py
  - backend/src/modules/fulfillment/application/use_cases/production_order/split_production_order.py
  - backend/src/modules/fulfillment/application/use_cases/production_order/merge_production_orders.py
  - backend/src/modules/fulfillment/domain/value_objects/pause_cause.py
  - frontend/src/features/production/costs/components/OrderCostPanel.vue
lastVerified: 2027-01-02
---

Der Reiter **Fertigungsaufträge** unter Produktion zeigt jeden Fertigungsauftrag, entweder als Liste oder als Board mit einer Spalte je Maschine. Der Reiter öffnet mit der Liste, **Board** wechselt zum Board und **Zurück zur Liste** wieder zurück, und dieser Browser merkt sich die zuletzt gewählte Ansicht. Beide aktualisieren sich von selbst, wenn jemand einen Auftrag ändert.

## Die Liste lesen {#list}

Jede Zeile ist ein Auftrag. **Auftrag** zeigt die Auftragsnummer, eine Stecknadel, wenn der Auftrag angepinnt ist, und darunter das Los und die Position. **Zustand** sagt, ob ein eingeplanter Auftrag **Bereit** zum Start ist, und **Nicht bereit** nennt die Gründe, wenn du darauf zeigst. Ein Auftrag in Arbeit zeigt **Läuft**, ein pausierter **Pausiert**. **Status** zeigt den Status des Auftrags, und wenn du auf **Pausiert** zeigst, erfährst du, seit wann und warum. **Lieferung verspätet** heißt, dass das Los des Auftrags seinen Zieltermin nicht hält. Jeder offene Auftrag dieses Loses trägt es, auch ein erster Schritt, der selbst pünktlich ist, und wenn du darauf zeigst, siehst du den Termin und die Tage. Das Kalenderzeichen neben **Geplanter Start** nennt den Tag, der der Fertigung zugesagt wurde, und wird rot, wenn der Auftrag nicht an diesem Tag startet. **Stk.** zählt die fertigen Stück gegen die Menge, darunter stehen die verlorenen Stück: Ausschuss, Nacharbeit oder zurückgewiesen, solange beides noch nicht feststeht.

Eine Zelle wird orange, wenn etwas an ihr Aufmerksamkeit braucht, zum Beispiel **Geschätzt**, wenn die Zeit aus dem Projektbudget stammt, oder **Geplantes Ende**, wenn ein laufender Auftrag darüber ist. **Geplantes Ende** zeigt auch, wann das Los fällig ist. Ein Die letzten Spalten enthalten Dateien: **Dokumente** die des Artikels und **Nachweise** die zum Auftrag hochgeladenen, die nur Personen mit **Qualitätsprüfungen erfassen** sehen. Klick auf eine Zeile öffnet die Seite des Auftrags. Das Los, der Artikel und das Ausgangsmaterial öffnen ihre eigenen Dialoge, und das Projekt, die Maschine und die Bestellung ihre Seiten.

## Die Seite des Auftrags {#order}

Die Seite zeigt alles zu einem Auftrag. Links steht das Teil mit Los, Projekt, Menge, Fälligkeit und Ausgangsmaterial, darunter sein 3D-Modell und seine Zeichnung, wenn sie hinterlegt sind. Rechts steht die Arbeit mit Maschine, geplanten und tatsächlichen Zeiten, Arbeitsschritten und Notizen, danach folgen die bisher erfassten Ergebnisse, die Pausen und die gemessenen Zeiten. Warnungen und der Grund, warum der Auftrag nicht starten kann, stehen unter **Arbeit**.

Die Leiste oben bietet dieselben Aktionen wie die Karte auf dem Board: **Starten** oder **Fortsetzen**, **Pausieren**, **Abschließen**, **Nach oben anheften**, **Etikett drucken**, **Laufzettel drucken** und den Rest unter **Mehr**. Ein Prüfauftrag bietet **Ergebnis erfassen** statt **Abschließen**, siehe [QS-Prüfungen](/handbook/production/qa#task).

Mit **Kosten lesen** zeigt die Seite auch **Kosten**: Zeit, Maschine und Personal für Rüsten und für Arbeit mit und ohne Bedienung, dazu die verwendeten Stundensätze. Ein offener Auftrag zeigt stattdessen **Erwartete Kosten** aus seiner geplanten Zeit und den heutigen Sätzen. Fehlt etwas, etwa ein Stundensatz, sagt der Bereich, was es ist. Siehe [Stundensätze](/handbook/resources/machines#hourly-rates).

## Aufträge finden {#views}

Die Liste beginnt mit den offenen Aufträgen. Zuerst kommen die mit verspäteter Lieferung, nach Zieltermin, dann die, die ihren zugesagten Tag verpassen. **Fertiggestellte zeigen** und **Stornierte zeigen** nehmen die beendeten Aufträge dazu, **Lieferung verspätet** und **Zugesagter Tag verpasst** behalten je die Aufträge, die auf diese Art verspätet sind, beide zusammen behalten beide Arten, und **Nicht bereite ausblenden** blendet die wartenden Aufträge aus, die noch nicht starten können. **Nur Prüfungen** behält die Prüfaufträge. **Gruppieren nach** und **Sortieren nach** in der Ansichtsleiste gruppieren und ordnen die Zeilen, zum Beispiel nach Maschine, Projekt oder Woche.

Das Suchfeld in der Ansichtsleiste findet einen Auftrag über seine Auftragsnummer, seine Losnummer, seine Projektnummer oder die Teilenummer oder den Namen seines Artikels.

Jede Spalte hat einen Filter in der Filterzeile. **Auftrag**, **Projekt**, **Artikel** und **Ausgangsmaterial** durchsuchen jede ihrer Zeilen getrennt, **Stk.** und **Geschätzt** nehmen ein Minimum und ein Maximum, und die geplanten Termine einen Zeitraum.

## Aktionen in einer Zeile {#actions}

Ein Rechtsklick auf eine Zeile bietet jede Aktion der Karte auf dem Board: den Auftrag, das Los oder den Artikel öffnen, ihn starten, pausieren oder abschließen, ihn anheften, sein Etikett oder seinen Laufzettel drucken, und die Einträge unter **Weitere Aktionen**. Eine Aktion, die der Auftrag gerade nicht ausführen kann, ist deaktiviert und nennt den Grund. **Aktionen anzeigen** in der Ansichtsleiste fügt eine Spalte mit denselben Schaltflächen hinzu.

## Das Board {#board}

Das Board listet die Karten nach Maschine. Du brauchst es, um Aufträge zwischen Maschinen zu ziehen und Aufträge zum Zusammenführen auszuwählen.

## Spalten und Tage {#columns}

**Manuelle Arbeit** sammelt Schritte, die keine Maschine brauchen, und **Prüfung** die QS-Schritte, danach folgen die Pools und Maschinen alphabetisch. **In Bearbeitung** listet die laufenden Aufträge, danach folgen die wartenden nach geplantem Starttag. Der **Zeitraum** reicht anfangs von heute bis Sonntag und umfasst bis zu 31 Tage. Was davor geplant ist, steht unter **Überfällig**, das eine andere Frage beantwortet als die zwei Verspätungszeichen, und was danach geplant ist, bleibt vom Board weg. **Abgeschlossene anzeigen** zeigt die Aufträge der letzten sieben Tage, **Nicht bereite ausblenden** blendet die wartenden Aufträge aus, die nicht starten können, und **Horizontal** und **Vertikal** legen die Anordnung fest. Die Verspätungszeichen auf den Karten ändern nie die Reihenfolge der Arbeit. Ein Klick auf einen Maschinennamen öffnet ihre [Maschinenseite](/handbook/production/machines).

## Verschieben und anheften {#pin}

Zieh eine Karte an ihrem Griff, um die Warteschlange umzuordnen, oder auf eine andere Spalte am selben Tag, sofern diese Maschine oder dieser Pool ihre Fertigungsverfahren abdeckt. Ziehen braucht **Fertigungsaufträge schreiben** und geht auf dem Handy nicht. **Nach oben anheften** hält einen Auftrag fest: Seine Termine bleiben, und Auto-Planen lässt ihn in Ruhe, außer **Überschreiben von manuell geplanten Terminen erlauben** ist an. Anheften braucht **Fertigungsaufträge verwalten**, ebenso das Verschieben, Teilen oder Zusammenführen eines angehefteten Auftrags. Starten, pausieren und fertigmelden kannst du einen angehefteten Auftrag wie jeden anderen.

## Starten und fortsetzen {#start}

**Starten** beginnt einen eingeplanten Auftrag und **Fortsetzen** setzt einen pausierten fort, normalerweise sofort. Der Dialog **Fertigungsauftrag starten** öffnet sich nur, wenn ein gemeinsames Werkstattkonto den **Bediener** wählen muss oder ein Auftrag auf einem Pool seine **Maschine**. Ist Starten deaktiviert, sagt der Tooltip warum, zum Beispiel dass das Los pausiert ist.

## Pausieren {#pause}

**Pausieren** unterbricht einen laufenden Auftrag. **Ursache** und **Grund** sind beide optional, und ein gemeinsames Konto wählt auch den **Bediener**. Zur **Ursache** stehen **Warten auf Material**, **Warten auf Werkzeug oder Vorrichtung**, **Warten auf Zeichnung oder Programm**, **Warten auf QS**, **Maschinenfehler**, **Zu anderer Arbeit abgezogen** und **Schichtende** zur Wahl. Ein Auftrag, der pausiert wurde, weil sein Los pausiert ist, läuft mit dem Los wieder weiter. Eine Pause ohne Ursache zählt im Bereich **Buchungsqualität** des Reiters [KPIs](/handbook/production/kpi#booking-quality).

## Teilen {#split}

**Teilen** unter **Weitere Aktionen** teilt einen eingeplanten Auftrag mit mehr als einem Stück in zwei oder mehr Teile aus ganzen Stück. **Speichern** geht erst, wenn die Teile zusammen die Menge des Auftrags ergeben, und jeder Teil bekommt seine eigene Rüstzeit und reiht sich am Ende derselben Warteschlange ein.

## Zusammenführen {#merge}

**Zusammenführen** auf dem Board vereint eingeplante Aufträge derselben Losposition auf derselben Maschine und demselben Pool. Der Auftrag, der am weitesten vorne steht, übernimmt die Summe, die anderen werden storniert, und die Dauer rechnet wieder mit einer Rüstzeit. Ein Zusammenführen lässt sich nicht rückgängig machen. **Erwartete Rüstzeit** unter **Weitere Aktionen** ersetzt die geschätzte Rüstzeit eines eingeplanten Auftrags, siehe [Erwartete Rüstzeit](/handbook/production/expected-setup).

## Abschließen und stornieren {#assessment}

**Abschließen** öffnet den Dialog aus [Fertigmeldungen erfassen](/handbook/production/completions), und ein fertiger Auftrag fragt danach nach der [Fertigungsbewertung](/handbook/production/manufacturing-assessment). **Stornieren** fragt zuerst nach. Einen Auftrag, den du selbst angelegt hast, kannst du stornieren, für den von jemand anderem brauchst du **Fertigungsaufträge verwalten**. Ein Prüfschritt braucht zusätzlich **Qualitätsprüfungen erfassen**. Eine Schaltfläche, für die dir die Berechtigung fehlt, ist deaktiviert, und ihr Tooltip nennt sie.

## Beispiele {#examples}

Eine Planerin öffnet morgens die Liste. Die Aufträge mit verspäteter Lieferung stehen oben, der dringendste Zieltermin zuerst, und einer zeigt **Nicht bereit**, weil sein Material noch nicht da ist, also geht sie zum nächsten weiter.

Ein Auftrag über 40 Stück wartet auf einem Pool. Der Bediener klickt ihn mit rechts an, wählt **Starten**, nimmt die freie Maschine, und der Auftrag wandert zu dieser Maschine.

Eine Planerin teilt einen Auftrag über 25 Stück in 13 und 12 und zieht den zweiten Teil auf dem Board auf eine andere Maschine.
