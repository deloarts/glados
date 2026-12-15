// Messages for productionSchedule, merged into the de-AT locale.
export default {
  tabLabel: 'Kapazität',
  dateRange: 'Zeitraum',
  weekPrefix: 'KW',
  empty: 'Keine Maschinen für diesen Zeitraum.',
  machinesSectionTitle: 'Maschinen',
  staleSince:
    'Änderungen seit {time} werden noch in die gespeicherten Plantermine eingearbeitet. Diese Übersicht ist bereits aktuell.',
  engineFallback:
    'Der Planer konnte diese Übersicht nicht terminieren, deshalb zeigt sie die Plantermine, die der letzte erfolgreiche Lauf gespeichert hat.',
  poolsSectionTitle: 'Maschinenpools',
  poolsEmpty: 'Keine Maschinenpools für diesen Zeitraum.',
  machineOrdersEmpty: 'Keine Aufträge in diesem Zeitraum.',
  overbookedTooltip: '+{hours} überbucht',
  floatingTag: 'Ungelöst',
  floatingTooltip:
    'Dieser Auftrag ist im Pool eingeplant, aber noch keiner bestimmten Maschine zugewiesen; die Termine sind vorläufig und können sich noch ändern.',
  floatingTooltipReserved: 'Auf {machine} reserviert.',
  crewLoad: {
    title: 'Teamauslastung',
    hint: 'Personenminuten, die die eingeplante Arbeit braucht, gegen die Minuten, für die die Mitglieder der Teams eingeplant sind, je Woche.',
    columns: {
      crew: 'Team',
      shift: 'Schicht',
      fourWeeks: 'Nächste 4 Wochen',
    },
    outsideShifts: 'Außerhalb jeder Schicht',
    allShifts: 'Alle Personen einmal',
    shop: 'Ganzer Betrieb',
    uncovered: 'Kein Team qualifiziert',
    notLevelled:
      'Die Zeilen je Schicht sind nicht ausgeglichen: Solange der Planer nicht mit Personen plant, setzt er Handarbeit auf ihren frühesten Start, ohne gemeinsame Reihe, deshalb wirken nahe Wochen überlastet. Ob ein Team mitkommt, zeigen die nächsten vier Wochen. Eine Person in zwei Teams zählt in beiden, eine Teamzeile ist also eine Obergrenze; die Zeile ganzer Betrieb zählt alle einmal.',
    peopleWithoutShift: 'Ohne Standardschicht, daher nur an Tagen mit Schichtausnahme gezählt: {names}',
  },
  columns: {
    machine: 'Maschine',
    orders: 'Aufträge',
    order: 'Auftrag',
    lot: 'Los',
    project: 'Projekt',
    item: 'Artikel',
    step: 'Schritt',
    window: 'Zeitfenster',
    conflicts: 'Konflikte',
  },
  autoPlan: {
    trigger: 'Auto-Planen',
    title: 'Zeitplan automatisch planen',
    description:
      'Schlägt eine an Priorität und Liefertermin orientierte Neu-Reihung für alle geeigneten, wartenden Aufträge als Entwurf vor, den du prüfst und bestätigst. Laufende Aufträge werden nie verändert; angeheftete Aufträge bleiben unangetastet, außer du erlaubst unten, sie zu überschreiben.',
    explain: {
      trigger: 'Erklären',
      tooltip: 'Zeigen, wie Auto-Plan arbeitet',
    },
    machines: 'Einzubeziehende Maschinen',
    assignMachines: 'Maschinenzuweisung erlauben',
    assignMachinesHint:
      'Standardmäßig deaktiviert: Aufträge werden nur innerhalb ihrer bereits zugewiesenen Maschine neu gereiht. Wenn aktiviert, kann auch einem nicht zugewiesenen Auftrag eine Maschine zugewiesen oder ein Auftrag auf eine andere Maschine verschoben werden, je nachdem, welche geeignete Maschine ihn am schnellsten fertigstellt.',
    planningLevel: 'Planungsebene',
    planningLevelOptions: {
      machines: 'Maschinen',
      pools: 'Pools',
    },
    overwritePinned: 'Überschreiben von manuell geplanten Terminen erlauben',
    overwritePinnedHint:
      'Standardmäßig deaktiviert: ein manuell angehefteter Auftrag wird nicht verändert und dient als fester Ankerpunkt. Wenn aktiviert, wird er ebenfalls zum Kandidaten, und ein tatsächlich verschobener angehefteter Auftrag wird dabei gelöst und wieder zu einem normalen, automatisch verwalteten Auftrag.',
    excludeTodaysPlanned: 'Heute geplante Aufträge ausschließen',
    excludeTodaysPlannedHint:
      'Standardmäßig aktiviert: ein Auftrag, der bereits für heute geplant ist, bleibt unangetastet, auch wenn er noch nicht begonnen hat, so wird die Warteschlange der Werkstatt für heute nicht durcheinandergebracht. Deaktivieren, um auch die heutige Warteschlange neu zu planen.',
    responseTimeDays: 'Reaktionszeit für geplanten Start (Tage)',
    responseTimeDaysHint:
      'Puffer, der auf die Ankunft eines Fremdbearbeitungsschritts und von Rohmaterial aufgeschlagen wird, bevor eines davon den frühesten Start des nächsten Schritts einschränken kann. Wird aus der Admin-Einstellung vorbefüllt; eine Änderung hier gilt nur für diesen Durchlauf.',
    run: 'Auto-Plan ausführen',
    before: 'Vorher',
    after: 'Nachher',
    noProposals: 'Keine Aufträge mussten neu geplant werden.',
    skipped:
      'Keine angehefteten oder laufenden Aufträge übersprungen. | 1 angehefteter oder laufender Auftrag übersprungen. | {count} angeheftete oder laufende Aufträge übersprungen.',
    skippedTodaysPlanned:
      'Keine bereits für heute geplanten Aufträge unangetastet gelassen. | 1 bereits für heute geplanter Auftrag unangetastet gelassen. | {count} bereits für heute geplante Aufträge unangetastet gelassen.',
    redated: {
      title: 'Durch diesen Entwurf neu datiert',
      hint: 'Aufträge, die dieser Lauf nicht eingeplant hat, deren Tag sich aber ändert, sobald der Entwurf gespeichert ist.',
      kept: 'Alle anderen offenen Aufträge haben ihren Tag behalten. | 1 weiterer offener Auftrag hat seinen Tag behalten. | {count} weitere offene Aufträge haben ihren Tag behalten.',
      none: 'Kein anderer Auftrag wechselt auf einen anderen Tag.',
      filter: {
        all: 'Alle',
        earlier: 'Früher',
        later: 'Später',
      },
      columns: {
        column: 'Spalte',
        before: 'Vorher',
        after: 'Nachher',
        shift: 'Verschiebung',
        reason: 'Grund',
      },
      shift: {
        earlier: '1 Tag früher | {count} Tage früher',
        later: '1 Tag später | {count} Tage später',
        dated: 'Jetzt datiert',
        undated: 'Kein Termin',
      },
      reason: {
        readyNow: 'Jetzt bereit',
        readyNowDetail: 'Nichts hält ihn auf.',
        queue: 'Nach {order}',
        queueRunning: 'Hinter laufendem {order}',
        queueDetail: 'Der endet {moment}.',
        queueOverrunDetail: 'Überzieht: {processed} von {quantity} gemeldet, {left} offen, endet etwa {moment}.',
        predecessor: 'Nach Position {sequence}',
        predecessorDetail: '{order} endet {moment}.',
        predecessorReadyDetail: 'Position {sequence} ist {moment} bereit.',
        waitAfter: 'Wartezeit nach dem Schritt, {duration}',
        waitAfterDetail: 'Position {sequence} ist {moment} bereit.',
        orderLine: 'Wartet auf Bestellposition #{line}',
        orderLineDetail: 'Erwartet am {date}, plus {days} Tag Reaktionszeit. | Erwartet am {date}, plus {days} Tage Reaktionszeit.',
        orderLineArrivedDetail: 'Angekommen am {date}, plus {days} Tag Reaktionszeit. | Angekommen am {date}, plus {days} Tage Reaktionszeit.',
        orderLineForecast: 'Wartet auf den Schritt bei einem Lieferanten',
        orderLineForecastDetail:
          'Noch kein Termin vom Lieferanten: voraussichtlich zurück am {date}, plus {days} Tag Reaktionszeit. | Noch kein Termin vom Lieferanten: voraussichtlich zurück am {date}, plus {days} Tage Reaktionszeit.',
        orderLineLate: 'Bestellposition #{line} ist überfällig',
        orderLineLateDetail:
          'Erwartet am {date}, nicht geliefert: zählt als heute, plus {days} Tag Reaktionszeit. | Erwartet am {date}, nicht geliefert: zählt als heute, plus {days} Tage Reaktionszeit.',
        rawMaterial: 'Wartet auf Rohmaterial',
        rawMaterialDetail: 'Bereit am {date}, Reaktionszeit eingerechnet.',
        notBefore: 'Nicht vor {date}',
        running: 'Läuft',
        runningDetail: '{processed} von {quantity} gemeldet.',
        runningOverrunDetail: 'Überzieht: {processed} von {quantity} gemeldet, {left} offen.',
        pinned: 'Angeheftet',
        frozen: 'Im fixierten Zeitraum',
        undated: 'Noch kein Termin',
        undatedDetail: 'Ein früherer Schritt oder das Rohmaterial hat noch keinen Termin.',
        walkedMeanwhile: 'Von einem zwischenzeitlichen Planerlauf datiert',
      },
    },
    skippedOrders: {
      title:
        '1 Auftrag konnte nicht eingeplant werden: | {count} Aufträge konnten nicht eingeplant werden:',
      reasons: {
        waiting_on_material: 'Wartet auf Material',
        waiting_on_materialTooltip:
          'Das Rohmaterial dieses Auftrags ist weder eingetroffen noch mit einem Liefertermin bestellt, daher bleibt er unangetastet, bis der Bedarf zugeordnet oder bestellt wurde.',
        no_eligible_machine: 'Keine geeignete Maschine',
        no_eligible_machineTooltip:
          'Innerhalb des ausgewählten Bereichs ist keine für diesen Auftrag geeignete Maschine verfügbar.',
        no_eligible_pool: 'Kein geeigneter Pool',
        no_eligible_poolTooltip:
          'Auf Planungsebene "Pools" ist kein für diesen Auftrag geeigneter Maschinenpool verfügbar.',
        no_eligible_pool_member: 'Kein Pool-Mitglied im Bereich',
        no_eligible_pool_memberTooltip:
          'Ein geeigneter Pool existiert, aber keine seiner Maschinen liegt im ausgewählten Bereich dieses Laufs.',
        machine_down: 'Maschine ausgefallen',
        machine_downTooltip:
          'Eine geeignete Maschine (oder ein Pool-Mitglied) existiert, hat aber gerade eine offene Ausfallzeit und wurde deshalb bei diesem Lauf ausgeschlossen.',
        changed_while_planning: 'Während der Planung geändert',
        changed_while_planningTooltip:
          'Ein Auftrag in der Warteschlange, aus der dieser Auftrag kam oder in die er gehen sollte, hat sich während des Laufs geändert, daher blieb die Warteschlange, wie sie war. Starte Auto-Plan erneut, um ihn einzuplanen.',
        unknown: 'Nicht eingeplant',
        unknownTooltip: 'Der Planer konnte diesen Auftrag nicht einplanen.',
      },
    },
    progress: {
      preparing: 'Vorbereitung…',
      loading_orders: 'Fertigungsaufträge werden geladen…',
      scoring: 'Aufträge werden priorisiert…',
      placing: 'Aufträge werden eingeplant…',
      recomputing: 'Maschinenpläne werden neu berechnet…',
      finalizing: 'Ergebnis wird erstellt…',
      counter: '{current} / {total}',
      skippedTag: 'übersprungen',
      backgroundHint: 'Der Lauf läuft im Hintergrund weiter, wenn du diesen Dialog schließt.',
    },
    errors: {
      unknown: 'Etwas ist schiefgelaufen. Bitte versuche es erneut.',
      connectionLost:
        'Verbindung unterbrochen, der Lauf wird am Server fortgesetzt. Prüfe in Kürze die Plantafel.',
    },
    observer: {
      title: 'Auto-Planung läuft',
      startedBy: 'Gestartet von {user}',
      startedAt: 'um {time}',
      blocked: 'Ein neuer Lauf kann erst gestartet werden, wenn dieser abgeschlossen ist.',
      finished: 'Der von {user} gestartete Lauf ist abgeschlossen.',
    },
    review: {
      intro: 'Prüfe den Entwurf. Noch ist nichts gespeichert.',
      expires: 'Der Entwurf verfällt um {time}.',
      changed:
        'Eine Warteschlange hat sich inzwischen geändert, deshalb wurde nichts gespeichert und Auto-Plan hat neu geplant. Prüfe den neuen Entwurf.',
      confirmed:
        'Entwurf gespeichert. | Entwurf gespeichert: 1 Platzierung. | Entwurf gespeichert: {count} Platzierungen.',
      confirm: 'Entwurf bestätigen',
      discard: 'Entwurf verwerfen',
      promises: {
        title: 'Terminzusagen',
        none: 'Der Entwurf ändert keine Terminzusage.',
        lots: 'Lose',
        projects: 'Projekte',
        target: 'Zieltermin',
        before: 'Jetzt',
        after: 'Mit dem Entwurf',
        turns: 'Kippt',
      },
    },
  },
}
