// Messages for catalogue, merged into the de-AT locale.
export default {
  itemDetail: {
    notFound: 'Dieser Artikel existiert nicht oder wurde gelöscht.',
    loadError: 'Der Artikel konnte nicht geladen werden.',
    sectionError: 'Dieser Abschnitt konnte nicht geladen werden.',
    truncated: 'Es werden nur die ersten {limit} Einträge angezeigt.',
    actions: {
      edit: 'Artikel bearbeiten',
      createDemand: 'Bedarf anlegen',
      engineering: 'Konstruktionszeit',
      addToOrder: 'Zur Bestellung hinzufügen',
      print: 'Drucken',
      printLabel: 'Etikett',
      printDocket: 'Laufzettel',
    },
    media: {
      openFile: '{name} öffnen',
      placeholderName: '3D-Vorschau',
    },
    print: {
      labelSent: 'Etikett an Drucker gesendet.',
      labelFailed: 'Etikett konnte nicht gedruckt werden.',
      docketSent: 'Laufzettel an Drucker gesendet.',
      docketFailed: 'Laufzettel konnte nicht gedruckt werden.',
    },
    cards: {
      item: 'Artikel',
      files: 'Dateien',
      demands: 'Bedarfe',
      orders: 'Bestellungen',
      lots: 'Lose',
      costs: 'Kosten',
      usedIn: 'Verwendung',
      changelog: 'Änderungsprotokoll',
      processes: 'Arbeitsplan',
    },
    demands: {
      empty: 'Keine Bedarfe für diesen Artikel.',
      columns: {
        id: 'Bedarf',
        status: 'Status',
        quantity: 'Menge',
        project: 'Projekt',
        desiredDelivery: 'Wunschtermin',
        created: 'Erstellt',
        alteration: 'Änderung',
        lot: 'Los',
      },
    },
    orders: {
      empty: 'Dieser Artikel wurde noch nicht bestellt.',
      columns: {
        orderNumber: 'Bestellung',
        supplier: 'Lieferant',
        orderStatus: 'Bestellstatus',
        quantity: 'Menge',
        itemStatus: 'Positionsstatus',
        project: 'Projekt',
        orderedDate: 'Bestellt',
        deliveryDate: 'Geliefert',
        price: 'Preis',
      },
    },
    lots: {
      empty: 'Keine Lose für diesen Artikel.',
      columns: {
        lotNumber: 'Los',
        status: 'Status',
        quantity: 'Fertig / Menge',
        project: 'Projekt',
        requiredDelivery: 'Benötigt bis',
        created: 'Erstellt',
      },
    },
    costs: {
      view: 'Welche Kosten angezeigt werden',
      real: 'Echte Kosten',
      expected: 'Bei Fertigung heute',
      perPiece: 'Kosten je Gutteil',
      basis:
        'Über {lots} fertiges Los und {pieces} Gutteile | Über {lots} fertige Lose und {pieces} Gutteile',
      noFinishedLot: 'Noch kein Los ist fertig.',
      engineering: 'Konstruktion',
      engineeringShare: 'macht {amount} je bisher gefertigtem Gutteil',
      kind: 'Kostenart',
      kinds: {
        material: 'Rohmaterial',
        external_work: 'Fremdbearbeitung',
        machine: 'Maschine',
        labour: 'Personal',
      },
      total: 'Gesamt',
      eachPiece: 'Je Stück',
      completed: 'Fertig am',
      goodPieces: 'Gutteile',
      missing:
        'Ein zugekaufter Teil hat keinen Preis, die echten Kosten sind also höher. | {count} zugekaufte Teile haben keinen Preis, die echten Kosten sind also höher.',
      uncostedOrders:
        'Ein fertiger Fertigungsauftrag hat keine Kosten. Entweder deckt kein Stundensatz seinen Tag ab, oder seine Zeit liegt zur Gänze außerhalb der Arbeitszeiten. Neue Kosten kommen wenige Minuten nach dem Abschluss. | {count} fertige Fertigungsaufträge haben keine Kosten. Entweder deckt kein Stundensatz ihre Tage ab, oder ihre Zeit liegt zur Gänze außerhalb der Arbeitszeiten. Neue Kosten kommen wenige Minuten nach dem Abschluss.',
      uncostedEngineering:
        '{hours} Konstruktion haben keine Kosten, weil kein Stundensatz der Konstruktion ihre Tage abdeckt.',
      lotIncomplete: 'Etwas in diesem Los hat noch keine Kosten, die echten Kosten sind also höher.',
      estimated:
        'Teilweise geschätzt, aus einem letzten Einkaufspreis oder einer Aufteilung der Arbeitszeit, die niemand bewertet hat.',
    },
    engineering: {
      title: 'Konstruktionszeit, {item}',
      explain: 'Die Kosten eines Fertigungsteils erklären',
      total: '{hours} insgesamt',
      day: 'Tag',
      person: 'Person',
      hours: 'Stunden',
      cost: 'Kosten',
      note: 'Notiz',
      noRate: 'Diesen Tag deckt noch kein Stundensatz der Konstruktion ab.',
      empty: 'Noch keine Konstruktionszeit.',
      add: 'Neuer Eintrag',
      correct: 'Eintrag korrigieren',
      required: 'Bitte alle Pflichtfelder ausfüllen.',
      saveFailed: 'Der Eintrag konnte nicht gespeichert werden.',
      deleteFailed: 'Der Eintrag konnte nicht gelöscht werden.',
      deleteConfirm: 'Die {hours} von {name} am {date} löschen?',
    },
    files: {
      empty: 'Keine Dateien für diesen Artikel.',
      columns: {
        category: 'Kategorie',
        name: 'Dateiname',
        size: 'Größe',
        uploaded: 'Hochgeladen',
      },
    },
    usedIn: {
      empty: 'Dieser Artikel wird noch in keinem Projekt verwendet.',
      columns: {
        project: 'Projekt',
        product: 'Produkt',
        description: 'Beschreibung',
        status: 'Projektstatus',
        demanded: 'Bedarf',
        fulfilled: 'Erfüllt',
        orders: 'Erfüllte Bestellungen',
      },
      noProduct: 'Kein Produkt',
      noOrders: '-',
    },
    changelog: {
      empty: 'Keine Änderungen erfasst.',
      columns: {
        timestamp: 'Zeitstempel',
        user: 'Benutzer',
        message: 'Änderung',
      },
    },
  },
  cadClaim: {
    header: 'In CAD verwaltet',
    claimed:
      'PDM hat dieses Teil übernommen. Bearbeite es in der SolidWorks-Datei, nicht hier: PDM kann Änderungen aus dem Web überschreiben. Trotzdem fortfahren?',
    claimedMany:
      'PDM hat {count} der ausgewählten Teile übernommen. Bearbeite sie in der SolidWorks-Datei, nicht hier: PDM kann Änderungen aus dem Web überschreiben. Trotzdem fortfahren?',
    claimedMeanwhile:
      'PDM hat dieses Teil übernommen, während du es bearbeitet hast. Bearbeite es in der SolidWorks-Datei, nicht hier: PDM kann Änderungen aus dem Web überschreiben. Trotzdem fortfahren?',
    claimedMeanwhileMany:
      'PDM hat {count} der ausgewählten Teile übernommen, während du sie bearbeitet hast. Bearbeite sie in der SolidWorks-Datei, nicht hier: PDM kann Änderungen aus dem Web überschreiben. Trotzdem fortfahren?',
    continue: 'Fortfahren',
  },
}
