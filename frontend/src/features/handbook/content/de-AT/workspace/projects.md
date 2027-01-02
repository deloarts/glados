---
title: Projekte
summary: Wie die Projektliste und die Seite eines Projekts seine Bedarfe, Bestellungen, Kosten und Dokumente zeigen, und wer ein Projekt anlegen, bearbeiten und löschen darf.
sourceRefs:
  - backend/src/modules/workspace/domain/services/project_rules.py
  - backend/src/modules/workspace/domain/policies/project_activity.py
  - backend/src/modules/workspace/application/use_cases/project/create_project.py
  - backend/src/modules/workspace/application/use_cases/project/update_project.py
  - backend/src/modules/workspace/application/use_cases/project/delete_project.py
  - frontend/src/features/projects/components/ProjectFormDialog.vue
  - frontend/src/features/workspace/views/ProjectDetailView.vue
  - frontend/src/features/workspace/components/ProjectOverviewTab.vue
lastVerified: 2027-01-02
---

Workspace, **Projekte** listet jedes Projekt: einen Kundenauftrag, eine Maschine oder einen Teil davon zu bauen, zu dem Bedarfe, Lose, Bestellungen, Berechnungen und Prüflisten gehören. Ein Projekt gehört meist zu einem [Produkt](/handbook/workspace/products), der Maschine, die es baut, und mehrere Projekte können ein Produkt teilen. Am Handy bietet Workspace nur die Projekte an, und ein Projekt nur seine Übersicht.

## Die Projektliste {#list}

Die Spalten filtern nach Status, Nummer, Produkt, Kunde, Beschreibung, Lieferterminen, zuständigem Benutzer und Erstelldatum, und die Ansichtsleiste sortiert und gruppiert nach **Kunde** oder **Status**. Ein Klick auf eine Zeile öffnet die Seite des Projekts. Ein Rechtsklick bietet **Projektdetails**, **Projekt bearbeiten**, **Artikel anzeigen** und **Löschen** an. **Artikel anzeigen** listet die Zukaufteile des Projekts mit **Menge angefragt** und **Menge geliefert**.

## Ein Projekt anlegen und bearbeiten {#create}

**Projekt erstellen** braucht **Projekte schreiben**. Die **Projektnummer** muss zum **Muster für Projektnummer** unter Einstellungen, **Nummerierung** passen. Ein **Produkt** ist Pflicht, außer **Projekte ohne Produkt zulassen** ist unter Einstellungen, **Allgemein** eingeschaltet. **Zuständiger Benutzer** bist du, und nur wer **Projekte verwalten** hat, kann eine andere Person wählen. **Fertigungszeitbudget** ist optional und gibt der Planung die für das Projekt verkauften Fertigungsminuten. **QS-Zeitbudget** ist ebenfalls optional und hält die für das Projekt verkauften Prüfminuten fest, die Glados nur mit der gebuchten Prüfzeit vergleicht und nie verplant. **Liefertermin (Eigenfertigung)** und **Liefertermin (Zukaufteile)** belegen neue Bedarfe des Projekts vor. Änderst du einen davon, fragt Glados, ob du ihn **Für alle übernehmen** willst oder **Nur dieses Projekt** änderst.

Ein Projekt bearbeitet seine zuständige Person oder jede Person mit **Projekte verwalten**. Für alle anderen ist **Projekt bearbeiten** ausgegraut, und sein Tooltip sagt, warum. Den **Status** zu ändern braucht **Projekte verwalten**, und ein Status, in den das Projekt nicht wechseln kann, ist ausgegraut und nennt darunter den Grund, wie unter [Lebenszyklus eines Projekts](/handbook/workspace/project-lifecycle) beschrieben.

## Die Seite eines Projekts {#project-page}

Die **Übersicht** zeigt die Details, die Zahlen zu Beschaffung und Fertigung wie **Gesamt bestellt** und **Gesamt geliefert** und Links zu den anderen Reitern. **Stückliste** listet Zukaufteile, Fertigungsteile und Rohblöcke mit dem Status ihres Bedarfs, eine Zeile je Artikel und Einheit. **Bestellungen** listet die Lieferantenbestellungen mit den Kosten für das Projekt, und **Kosten** teilt sie nach Lieferanten auf. **Berechnungen** und **Prüflisten** erscheinen, solange diese Funktionen eingeschaltet sind, und enthalten die Dokumente des Projekts, mit **Neue Berechnung** und **Neue Prüfliste**; siehe [Revisionen und Freigabe](/handbook/workspace/document-revisions).

Für den Tab **Kosten** und alle Kostenangaben brauchst du die Berechtigung **Kosten lesen**.

## Alle Fertigungsteile bereit {#promise}

Solange die Fertigungsplanung eingeschaltet ist, zeigt die **Übersicht** **Alle Fertigungsteile bereit**, die Terminzusage des ganzen Projekts. Sie nimmt die späteste Prognose der offenen Lose des Projekts, das Los, das zuletzt fertig wird, entscheidet also, und **Bestimmt durch Los** nennt es. Gemessen wird diese Prognose am **Liefertermin (Eigenfertigung)** des Projekts, nicht an den eigenen Terminen der Lose, mit denselben Farben wie bei einem Los: **Im Plan**, **Knapp**, **Verspätet**, **Unbekannt** und **Kein Zieltermin**. Ein Hinweis wie **3 von 5 Losen grün** zählt die offenen Lose, deren Terminzusage im Plan ist. Ist ein Los **Unbekannt**, ist es auch das Projekt. Ein Projekt ohne Lose zeigt einen Strich, und nach dem Abschluss seines letzten Loses behält es seine letzte Terminzusage. Siehe [Terminzusage](/handbook/production/promise#project).

## Zeit gegenüber dem Verkauften {#time-against-sold}

Die **Übersicht** zeigt **Fertigung gebucht** und **QS gebucht**, die Stunden, die auf die Fertigungsaufträge des Projekts gegangen sind. Hinter jeder Zeile stehen die verkauften Stunden und ein Prozentwert, der über 100 % orange wird, oder **Kein Budget**, wenn das Projekt keines hat. Die Fertigung wird mit dem **Fertigungszeitbudget** verglichen und die QS mit dem **QS-Zeitbudget**, und ein Auftrag zählt zur QS, wenn jeder Schritt seiner Position eine Prüfung ist. Wie die Zeile **Zählt nur abgeschlossene Aufträge** sagt, trägt ein offener Auftrag noch nichts bei. Ein abgeschlossener Auftrag kommt innerhalb von etwa fünf Minuten dazu, eine zurückgenommene Fertigmeldung nimmt ihn wieder heraus, und stornierte Aufträge zählen nie. Die Zeit ist die Bewertung des Bedieners, wo es eine gibt, sonst die innerhalb der Arbeitszeit gebuchte Zeit. Die Zeilen erscheinen unabhängig davon, ob die gelernten Schätzungen ein- oder ausgeschaltet sind, aber nur, solange die Produktionsplanung eingeschaltet ist.

**Kosten der Eigenfertigung** darunter zeigt, was dieselben abgeschlossenen Aufträge gekostet haben, Maschine und Personal zusammen und getrennt, zu den Sätzen ihrer Abschlusstage. Ein gelbes Schild zählt die Aufträge ohne Kosten, die echte Summe ist dann höher. Material und Fremdbearbeitung stehen im Reiter **Kosten**. Du siehst die Zeile nur mit **Kosten lesen**.

## Ein Projekt löschen {#delete}

**Löschen** braucht **Projekte verwalten** und ein Projekt ohne offene Arbeit: keine offenen Lose, Fertigungsaufträge, Bestellpositionen, Bedarfe oder Anfragen. Sonst ist die Schaltfläche ausgegraut, und ihr Tooltip nennt, was fehlt, oder zählt die offene Arbeit auf.

## Beispiele {#examples}

**Ein neuer Kundenauftrag.** Du legst Projekt 24-118 für Produkt M-2045 an, setzt den Liefertermin für Zukaufteile auf den 3. März und legst die Bedarfe an. Jeder neue Bedarf an Zukaufteilen beginnt mit dem 3. März.

**Ein Liefertermin verschiebt sich.** Der Kunde verschiebt die Maschine um zwei Wochen. Du änderst **Liefertermin (Eigenfertigung)** und wählst **Für alle übernehmen**, und jeder offene Bedarf an Fertigungsteilen des Projekts wandert mit.

**Ein versehentlich angelegtes Projekt.** Es hat noch keine Bedarfe, also löscht es jemand mit **Projekte verwalten** aus der Liste.
