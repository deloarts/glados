---
title: Fertigungsteile
summary: Was der Fertigungsteilkatalog enthält, wie Revisionen funktionieren und welche Felder eines Teils aus PDM kommen und welche du im Web bearbeitest.
sourceRefs:
  - frontend/src/features/made-items/components/MadeItemsCatalogueControls.vue
  - frontend/src/features/made-items/composables/useMadeItemsCatalogueActions.ts
  - frontend/src/features/made-items/components/MadeItemDetailDialog.vue
  - frontend/src/features/catalogue/views/MadeItemDetailView.vue
  - backend/src/modules/catalogue/domain/policies/item_field_ownership.py
  - backend/src/modules/catalogue/domain/policies/pdm_ownership.py
  - frontend/src/features/production/learning/components/MadeItemLearnedEstimates.vue
  - frontend/src/features/catalogue/components/CatalogueItemCostsCard.vue
  - frontend/src/features/catalogue/components/EngineeringTimeDialog.vue
  - backend/src/modules/fulfillment/domain/services/made_item_cost_rules.py
lastVerified: 2027-01-02
---

Der Fertigungsteilkatalog listet die Teile, die deine Werkstatt selbst fertigt. Jede Revision eines Teils ist eine eigene Zeile, damit ein Bedarf oder ein Los immer genau die Revision nennt, die es baut. Die Liste ist der Reiter **Fertigungsteile** im Katalog und zeigt die neueste Revision jedes Teils; **Alle Revisionen anzeigen** listet auch die älteren. Ein Klick auf eine Zeile öffnet die Seite des Teils, auf der eine Auswahl neben der Teilenummer zwischen seinen Revisionen wechselt.

## In der Liste arbeiten

**Neu** legt ein Teil an, außer deine Nummerierungseinstellungen überlassen Fertigungsteile dem PDM. **Bearbeiten** schaltet die Liste in den Bearbeitungsmodus, um mehrere Teile auf einmal zu ändern. **Exportieren** speichert die gefilterte Liste als Excel-Datei, siehe [Katalog exportieren](/handbook/catalogue/catalogue-export). Das Zeilenmenü bietet **Bearbeiten**, **Kopieren**, **Neue Revision**, **Zusammenführen**, **Archivieren** oder **Wiederherstellen**, **Zum Bedarf hinzufügen**, **Bedarfs- / Fertigungshistorie**, **Etikett drucken** und **Änderungsprotokoll anzeigen**. Bearbeiten, Kopieren und neue Revisionen brauchen **Fertigungsteile schreiben**, Zusammenführen und Archivieren brauchen **Fertigungsteile archivieren**.

## Die Seite eines Teils

Die Seite zeigt das Teil, seinen **Arbeitsplan**, seine **Materialquelle**, seine **Bedarfe**, **Bestellungen** und **Lose**, seine **Dateien**, seine **Verwendung** und sein **Änderungsprotokoll**. Oben kannst du **Artikel bearbeiten**, **Bedarf anlegen**, wofür du **Bedarfsteile schreiben** brauchst, und mit **Drucken** ein Etikett oder einen Laufzettel drucken. **Zur Bestellung hinzufügen** bleibt ausgegraut, denn ein Fertigungsteil wird über die Schrittliste eines Loses bestellt.

## Gelernt je Stück {#learned-per-piece}

Solange das Lernen eingeschaltet ist, listet **Gelernt je Stück** im **Arbeitsplan** jede Prozessgruppe mit dem, was ein Stück voraussichtlich braucht, dahinter die Begründung, die [Gelernte Schätzungen](/handbook/production/learned-estimates) erklärt. Der Wert enthält die Rüstzeit einmal. Eine Gruppe mit 20 Minuten Rüstzeit und 3 Minuten je Stück wird ausgehend von 23 Minuten korrigiert, nicht von 3, lies ihn also als ein einzeln gefertigtes Stück. Er lernt aus der PDM-Schätzung des Teils und aus früheren Aufträgen, nie aus der erwarteten Komplexität eines Loses. Eine Gruppe ohne genug Aufträge zeigt **Noch zu wenige Proben**, und die Schätzung in PDM bleibt, wie sie ist.

## Was ein Fertigungsteil wirklich gekostet hat {#real-cost}

**Kosten** auf der Seite des Teils zeigt, was diese Revision gekostet hat. **Kosten je Gutteil** zählt die fertigen Lose zusammen und teilt durch ihre Gutteile, Ausschuss macht ein Stück also teurer. Laufende Lose stehen in der Liste, zählen aber noch nicht mit. Die Summe hat vier Teile. **Rohmaterial** und **Fremdbearbeitung** kommen aus den Preisen deiner Bestellungen, samt ihrem Anteil an Versand und anderen Zusatzkosten. **Maschine** und **Personal** kommen aus der gebuchten Zeit und den [Stundensätzen](/handbook/resources/machines#hourly-rates) des Tages, an dem die Arbeit fertig wurde, und ein späterer Satz ändert sie nicht.

Material aus dem Lager zählt mit dem letzten Preis, der davor dafür bezahlt wurde, und das Los ist als teilweise geschätzt markiert. Was keinen Preis oder Stundensatz hat, zählt nie stillschweigend als null: Es steht ein Strich da, und ein gelber Hinweis sagt, was fehlt. Ein Auftrag, der zur Gänze außerhalb der Arbeitszeiten gefertigt wurde, hat keine Kosten, bis jemand seine Zeit bewertet. Die Kosten sind Herstellkosten ohne Gemeinkosten.

**Konstruktion** ist die Zeit, die in den Entwurf des Teils geflossen ist. Sie fällt einmal an, steht darum getrennt von den Kosten je Stück, und ihr Anteil sinkt mit jedem Stück, das du fertigst. **Konstruktionszeit** oben listet die Einträge und legt neue an, mit Person, Tag und Stunden. Der Stundensatz der Konstruktion dieses Tages bleibt beim Eintrag. Gibt es noch keinen, kommen die Kosten, sobald du einen einträgst.

### Was es heute kosten würde {#expected-cost}

**Bei Fertigung heute** auf derselben Karte schätzt ein Los, das heute gefertigt würde. Gib bei **Stück im Los** die Stückzahl ein, und die Tabelle rechnet mit: Das Rüsten zählt einmal, ein größeres Los macht also jedes Stück günstiger. Nimm es für ein Angebot oder um ein altes Teil mit den heutigen Sätzen zu vergleichen.

Die Zeiten kommen aus dem Arbeitsplan des Teils, die Stundensätze sind die heutigen, und Rohmaterial und Fremdbearbeitung zählen mit dem letzten Preis, den du bezahlt hast. Jeder Schritt zählt auf der Maschine oder beim Lieferanten, wo er zuletzt gemacht wurde. Ein Schritt, der noch nie gemacht wurde, geht an einen Lieferanten, wenn seine Methode üblicherweise vergeben wird, und sonst auf die erste Maschine der Liste, die ihn kann. Schau darum auf **Gefertigt auf**. Was keinen Satz, keine Zeit oder keinen Preis hat, zeigt einen Strich, und ein gelber Hinweis nennt es. Ausschuss, Konstruktion und Gemeinkosten sind nicht dabei.

Kosten siehst du nur mit **Kosten lesen**. Konstruktionszeit eintragen braucht **Fertigungsteile schreiben**.

## Felder aus PDM und Felder aus dem Web

Ein in SolidWorks modelliertes Teil zeigt **PDM** als **Datenquelle**. Teilenummer, Revision, Revisionsdatum und Revisionsnotiz kommen aus PDM. Artikelname, Material, Masse, Grundgröße, Notiz, Weblink, Artikelgruppen, Kundendaten, Arbeitsplan und Materialquelle werden in der SolidWorks-Datei geschrieben und kommen mit jeder freigegebenen Version. Sein Status folgt dem PDM-Workflow. Solange dein Administrator PDM-Teile schreibgeschützt hält, sind diese Felder gesperrt mit „Von PDM verwaltet", und du änderst sie in der Datei. Eine Ausnahme ist ein Rohblock als Materialquelle: Den kannst du im Web ändern, und deine Wahl bleibt, bis die Konstruktion in der Datei einen anderen setzt. Nachfolger, Dateien und hochgeladene Fotos bleiben bei dir.

Ein im Web angelegtes Teil zeigt **Web**, und du bearbeitest alles hier. Standardmäßig ändern sich manche Felder, etwa das Material, nur über **Neue Revision**, die die nächste Revision mit deinen Werten anlegt und fragt **Was passiert mit der aktuellen Revision?**: **Ersetzt**, **Inaktiv** oder **Aktiv**. Bearbeitet wird nur die neueste Revision; bei einer älteren lässt sich nur der Status ändern. Bei einem Teil aus PDM ist **Neue Revision** ausgegraut, weil seine Revisionen aus PDM kommen.

## Beispiele

**Ein Webteil bekommt ein neues Material.** Das Materialfeld ist im Bearbeiten-Dialog gesperrt. **Neue Revision** legt Revision B mit dem neuen Material an, und Revision A wird auf **Ersetzt** gesetzt.

**Ein Teil aus PDM.** Der Artikelname ist gesperrt mit „Von PDM verwaltet". Die Konstruktion korrigiert ihn in der SolidWorks-Datei, und die nächste Freigabe bringt ihn herein.

**Ist ein zweites Los günstiger?** Das erste Los mit 4 Stück hat 200,00 gekostet, also 50,00 je Stück. Das zweite mit 16 Stück hat 400,00 gekostet, also 25,00 je Stück. **Kosten je Gutteil** zeigt 30,00, das sind 600,00 auf 20 Stück.

**Was kosten 50 Stück?** Das Rüsten dauert 30 Minuten und jedes Stück 20 Minuten, zu 110,00 pro Stunde für Maschine und Personal zusammen. Eine Stange kostet 23,00. Für 10 Stück zeigt **Bei Fertigung heute** 65,17 je Stück, für 50 Stück 60,77, weil sich das Rüsten auf mehr Stück verteilt.

**Eine andere Stange für ein PDM-Teil.** Du wählst im Web einen anderen Rohblock als Materialquelle. Er bleibt, bis die Konstruktion in der Datei einen anderen setzt.
