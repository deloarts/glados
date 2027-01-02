---
title: Lose
summary: Wie du auf dem Reiter Lose Fertigungslose anlegst, findest und bearbeitest, und was die Seite eines Loses zeigt und anbietet.
sourceRefs:
  - frontend/src/features/production/lots/views/ProductionLotsListView.vue
  - frontend/src/features/production/lots/components/LotsControls.vue
  - frontend/src/features/production/lots/components/LotsViewsBar.vue
  - frontend/src/features/production/lots/views/LotDetailView.vue
  - frontend/src/features/production/lots/components/lot-detail/LotDetailRecordGrid.vue
  - backend/src/modules/fulfillment/application/use_cases/production_lot/create_lot.py
  - frontend/src/shared/promise/PromiseStatusTag.vue
  - frontend/src/features/production/lots/components/LotStepList.vue
  - frontend/src/features/production/lots/components/lot-detail/LotPositionLearning.vue
  - frontend/src/features/production/lots/components/lot-detail/LotRecordCosts.vue
lastVerified: 2027-01-02
---

Ein Los fertigt ein Fertigungsteil in einer festen Menge für ein Projekt, entlang eines Arbeitsplans aus Positionen. Der Reiter **Lose** unter Produktion listet alle Lose. Ein Klick öffnet ein Los in einem Dialog, und **Los öffnen** in dessen Kopfzeile öffnet die eigene Seite des Loses.

## Lose anlegen und bearbeiten {#create}

**Neues Los** fragt nach **Fertigungsteil**, **Projekt** und **Menge**. **Priorität**, **Notiz** und **Gewünschter Liefertermin** sind optional, und ein hier gesetzter Termin geht dem aus einem Bedarf vor. Das Los übernimmt Arbeitsplan und Materialquelle des Artikels. Ohne Materialquelle wird das Los trotzdem angelegt, sein erster interner Schritt wartet aber auf eine, siehe [Materialquelle](/handbook/production/material-source).

**Bearbeiten** öffnet einen Bereich für die Lose, die du auswählst. Er setzt **Priorität** und **Gewünschte Lieferung** für alle zugleich oder verschiebt einen Schritt: Wähl den **Neu zu planender Schritt** und gib einen **Geplanter Start** an. Lose ohne diesen Schritt werden übersprungen. Beide Schaltflächen brauchen **Fertigungslose schreiben** und sind ohne diese Berechtigung deaktiviert, mit einem Tooltip.

Die vier Verwalten-Schaltflächen öffnen einen Bereich neben der Tabelle, erklärt in [Bestellungen verwalten](/handbook/production/manage-orders), [Angebote verwalten](/handbook/production/manage-quotes), [Produktion verwalten](/handbook/production/manage-production) und [Materialquelle](/handbook/production/material-source). Fehlt dir eine Berechtigung, ist die Schaltfläche deaktiviert und ihr Tooltip nennt die Berechtigung.

## Lose finden {#views}

**Zeitleiste** zeigt die Lose als Balken über die Zeit. Im **Spaltenmodus**, der Vorgabe, hat jeder Schritt eines Loses seine eigene Zeile, der **Einfacher Modus** setzt alle Schritte in eine Zelle, und der **Breitbildmodus** gibt jedem Schritt eigene Spalten. Gruppieren nach Status, Priorität oder Projekt schaltet in den Breitbildmodus. **Fertiggestellt ausblenden**, **Storniert ausblenden**, **Zuweisung erforderlich** und **Freigabe erforderlich** grenzen die Liste ein. **In Arbeit** behält die Lose, die zumindest teilweise geplant und noch nicht fertig sind, also die Lose, deren Stück gerade in der Werkstatt sind. Der **Smart-Filter** ist von Haus aus an und zeigt bei geöffnetem Verwalten-Bereich nur Lose, bei denen dort noch etwas zu tun ist. Auf einem schmalen Bildschirm klappen die Modi und diese Filter in zwei Schaltflächen zusammen, und **Filter** zählt die eingeschalteten.

In der Filterzeile durchsuchen die Spalten Artikel und Quelle ihre beiden Zeilen getrennt, und Menge, Rüstzeit und Stückzeit nehmen ein Minimum und ein Maximum.

## Die Seite eines Loses {#lot}

Die obere Leiste zeigt Losnummer, Status und Hinweise wie **Wartet auf Rohmaterial**, **Wartet auf Qualitätsprüfung** oder **Verspätet**. Die Reiter rechts sind **Ausführung** mit Positionen, Fertigungsaufträgen und Fertigmeldungen, **Material & Bedarf** mit dem Rohmaterial, seinem Bedarf und den Eingängen, **Stückbilanz** mit dem Verbleib jedes Stücks, **Projekt** und **Prüfprotokoll**.

Die Schaltflächen darüber drucken Laufzettel, Etikett, Ausschuss-Etikett oder Prüfbericht und bieten **Verwalten**, **Pausieren**, **Fortsetzen**, **Teile verschrotten**, **Los abschließen** und **Los stornieren**, erklärt in [Lebenszyklus eines Loses](/handbook/production/lot-lifecycle). **Verwalten** braucht **Fertigungslose schreiben** und öffnet Materialquelle, Arbeitsschritte, Positionsgruppierung und die Positionsbereiche. Ein Los zu beenden braucht zusätzlich **Fertigungslose verwalten**, und **Teile verschrotten** braucht **Fertigungsaufträge schreiben**. Fehlt dir die Berechtigung, ist die Schaltfläche deaktiviert und ihr Tooltip nennt sie.

Mit **Kosten lesen** gibt es auch den Reiter **Kosten**. **Bisher** zählt Rohmaterial, Fremdbearbeitung, Maschinen und Personal zusammen, **Noch erwartet** ist, was die offenen Fertigungsaufträge zu den heutigen Sätzen kosten werden. Die beiden werden nie zusammengezählt. Die Liste darunter nennt jeden Einkauf und woher sein Preis kommt. Ein Strich steht für Kosten, die noch niemand kennt, und ein gelber Hinweis sagt, was fehlt. Was die fertigen Lose eines Artikels zusammen gekostet haben, steht auf [der Seite des Artikels](/handbook/catalogue/made-items#real-cost).

## Die Terminzusage {#promise}

Die Terminzusage ist ein farbiges Tag, das sagt, ob ein Los bis zu seinem Zieltermin fertig wird. Es steht in der Liste unter dem Datum in der Spalte **Gewünschte Lieferung**, auf der Seite eines Loses neben dem Status und im Losdialog in der Kopfzeile, und zeigt **Sicher**, **Knapp**, **Gefährdet**, **Unbekannt** oder **Kein Zieltermin**. Sein Tooltip sagt, was den Termin bestimmt und ob die Prognose auf Schätzungen oder auf einem angenommenen Materialtermin beruht. Halte sie von den Hinweisen des Loses wie **Im Plan** oder **Verspätet** auseinander, die nur die geplanten Termine lesen. Die Terminzusage schätzt auch Arbeit, die noch keinen geplanten Termin hat, daher können die beiden voneinander abweichen. Am Handy fehlt die Terminzusage in der Liste. Was jede Farbe bedeutet, steht unter [Terminzusage](/handbook/production/promise).

## Anteil ohne Bedienung eines Schritts {#unattended}

**Ohne Bedienung (%)** in der Schrittliste sagt, welcher Teil der Bearbeitung eines Schritts ohne Personen läuft, von 0 bis 100. Das Feld ist optional: Eine leere Zelle zeigt **Maschinenstandard** und übernimmt den **Standardanteil ohne Bedienung** der Maschine, und ein Schritt ohne Maschine gilt als durchgehend bedient. Du bearbeitest den Wert direkt in der Zeile, bei den Arbeitsschritten unter **Verwalten** auf der Seite des Loses in **Arbeitsschritte bearbeiten** aus dem Rechtsklickmenü der Losliste oder beim Vergeben in [Produktion verwalten](/handbook/production/manage-production#times), wofür du **Fertigungslose schreiben** brauchst. Er wird nie aus dem Prozess des Fertigungsteils übernommen, jedes Los setzt also seinen eigenen. Er ändert nur die Personenminuten in der [Teamauslastung](/handbook/production/crew-load) und lässt Dauer und Termine des Schritts, wie sie sind. Im Reiter **Ausführung** steht der Wert schreibgeschützt unter **Ohne Bedienung**.

## Erwartete Komplexität und gelernter Wert {#learning}

Im Reiter **Ausführung** zeigt jede interne Position unter ihren Schritten die **Erwartete Komplexität** und, solange das Lernen eingeschaltet ist, auch **Gelernt** mit dem, was ähnliche Aufträge tatsächlich gebraucht haben. Der Dialog eines Fertigungsauftrags zeigt **Gelernt** ebenfalls, unter **Geschätzt**. **Erwartete Komplexität** ist optional, braucht **Fertigungslose schreiben** und bleibt änderbar, bis das Los abgeschlossen oder storniert ist. Fehlt dir die Berechtigung, ist das Feld deaktiviert und sein Tooltip nennt sie. Geplant wird mit dem gelernten Wert nicht, die Schritte behalten ihre Schätzung. [Gelernte Schätzungen](/handbook/production/learned-estimates) erklärt die Begründung und ihre Stufen.

## Am Handy {#phone}

Ein Handy listet jedes Los mit Artikel, Status und gewünschter Lieferung. Ein angetipptes Los öffnet seine Seite, wo die Aktionen in einem Menü **Aktionen** liegen. Die Verwalten-Bereiche fehlen dort.

## Beispiele

Ein Kunde braucht 40 Halter. Klick auf **Neues Los**, wähl Fertigungsteil und Projekt, gib 40 ein und speichere. Das Los erscheint in der Liste, und seine Positionen warten auf ihre Zuweisung.

Der Einkauf fragt, welche Lose auf eine Materialentscheidung warten. Schalte **Freigabe erforderlich** ein und gib jede Quelle frei oder lehne sie ab.

Bei drei Losen soll der zweite Schritt eine Woche später laufen. Wähl sie aus, klick auf **Bearbeiten**, wähl Schritt 2 als **Neu zu planender Schritt** und gib den neuen **Geplanter Start** ein.
