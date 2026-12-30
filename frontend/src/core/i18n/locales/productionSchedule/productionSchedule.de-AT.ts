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
    committed: 'Zugesagt',
  },
  commitment: {
    trigger: 'Zusage verlängern',
    title: 'Zusage verlängern',
    intro:
      'Sagt die Maschine, den Platz in der Warteschlange und den Tag jedes offenen Auftrags zu, der bis {date} beginnt, {days} Arbeitstage ab heute. Danach arbeitet die Fertigung nach diesem Plan.',
    columns: {
      resource: 'Ressource',
      committedThrough: 'Letzter zugesagter Tag',
      lastCommit: 'Letzte Zusage',
      status: 'Status',
      newOrders: 'Neue Aufträge',
      forecastDay: 'Prognostizierter Tag',
    },
    manualWork: 'Handarbeit',
    current: 'Aktuell',
    stale: 'Veraltet',
    empty: 'Keine offenen Aufträge zum Zusagen.',
    summary:
      'Noch kein Auftrag zum Zusagen. | 1 Auftrag zum Zusagen auf {resources} Ressourcen. | {count} Aufträge zum Zusagen auf {resources} Ressourcen.',
    shifted:
      'Für 1 zugesagten Auftrag ist ein anderer Tag als der zugesagte prognostiziert. | Für {count} zugesagte Aufträge ist ein anderer Tag als der zugesagte prognostiziert.',
    redate: 'Neu datieren, Reihenfolge behalten',
    redateHint:
      'Sagt diese Aufträge für ihren prognostizierten Tag zu. Es verschiebt sich nichts; ohne diese Option behalten sie den Tag, der der Fertigung zugesagt wurde.',
    extend: 'Zusage verlängern',
    extended: 'Zugesagt bis {date}. Neue Aufträge: {committed}, neu datiert: {redated}.',
    loadFailed: 'Die Zusage konnte nicht geladen werden.',
    extendFailed: 'Die Zusage konnte nicht verlängert werden.',
  },
  release: {
    trigger: 'Lose freigeben',
    title: 'Lose freigeben',
    intro:
      'Die offenen Lose, die noch nicht für die Fertigung freigegeben sind. Ein freigegebenes Los wird vor den wartenden eingeplant; mit „Zusage verlängern“ werden seine Aufträge im Zusagezeitraum zugesagt. Ein Los ist bereit, wenn sein Material im Haus ist oder bis zum Ende des Zusagezeitraums erwartet wird.',
    columns: {
      material: 'Material',
      forecastStart: 'Prognose Start',
      ready: 'Bereit',
    },
    material: {
      ready: 'Im Haus',
      dated: 'Erwartet',
      assumed: 'Ohne Termin',
    },
    ready: 'Bereit',
    notReady: 'Nicht bereit',
    notReadyWarning:
      '1 ausgewähltes Los ist nicht bereit; sein Material ist vielleicht nicht rechtzeitig da. | {count} ausgewählte Lose sind nicht bereit; ihr Material ist vielleicht nicht rechtzeitig da.',
    empty: 'Alle offenen Lose sind freigegeben.',
    submit: 'Auswahl freigeben',
    released: 'Freigegebene Lose: {released}.',
    loadFailed: 'Die freizugebenden Lose konnten nicht geladen werden.',
    releaseFailed: 'Die Lose konnten nicht freigegeben werden.',
    dropReleased: 'Los {lot} ist für die Fertigung freigegeben.',
    notReleasedTag: 'Nicht freigegeben',
    notReleasedTooltip:
      'Das Los ist noch nicht für die Fertigung freigegeben, deshalb wird dieser Auftrag hinter den freigegebenen eingeplant und nicht zugesagt.',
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
    machinesLevelHint:
      'Holt Pool-Aufträge auf einzelne Maschinen. Zugesagte Aufträge, die in ihrem Pool bleiben, warten dann dahinter. Plane deshalb nach Pools, wenn die Fertigung die Maschine wählt.',
    overwritePinned: 'Überschreiben von manuell geplanten Terminen erlauben',
    overwritePinnedHint:
      'Standardmäßig deaktiviert: ein manuell angehefteter Auftrag wird nicht verändert und dient als fester Ankerpunkt. Wenn aktiviert, wird er ebenfalls zum Kandidaten, und ein tatsächlich verschobener angehefteter Auftrag wird dabei gelöst und wieder zu einem normalen, automatisch verwalteten Auftrag.',
    replanCommitted: 'Auch den zugesagten Zeitraum neu planen',
    replanCommittedHint:
      'Standardmäßig deaktiviert: ein zugesagter Auftrag bleibt auf seiner Maschine, an seinem Platz und an seinem Tag, und neue Aufträge kommen dahinter. Wenn aktiviert, werden auch zugesagte Aufträge zu Kandidaten, und die Prüfung zeigt dir jede Zusage, die der Entwurf brechen würde. Dafür brauchst du die Planungsberechtigung.',
    excludeTodaysPlanned: 'Heute geplante Aufträge ausschließen',
    excludeTodaysPlannedHint:
      'Standardmäßig aktiviert: ein Auftrag, der bereits für heute geplant ist, bleibt unangetastet, auch wenn er noch nicht begonnen hat, so wird die Warteschlange der Werkstatt für heute nicht durcheinandergebracht. Deaktivieren, um auch die heutige Warteschlange neu zu planen.',
    responseTimeDays: 'Reaktionszeit für geplanten Start (Tage)',
    responseTimeDaysDefault: 'Firmenvorgabe',
    responseTimeDaysHint:
      'Puffer, der auf die Ankunft eines Fremdbearbeitungsschritts und von Rohmaterial aufgeschlagen wird, bevor eines davon den frühesten Start des nächsten Schritts einschränken kann. Leer gilt die Einstellung der Firma; ein Wert hier gilt nur für diesen Durchlauf.',
    run: 'Auto-Plan ausführen',
    before: 'Vorher',
    after: 'Nachher',
    noProposals: 'Keine Aufträge mussten neu geplant werden.',
    redated: {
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
        undated: 'Noch kein Termin',
        undatedDetail: 'Ein früherer Schritt oder das Rohmaterial hat noch keinen Termin.',
        walkedMeanwhile: 'Von einem zwischenzeitlichen Planerlauf datiert',
      },
    },
    placed: {
      filter: {
        all: 'Alle ({count})',
        later: 'Später ({count})',
        earlier: 'Früher ({count})',
        moved: 'Andere Maschine ({count})',
      },
      columns: {
        where: 'Wo',
        starts: 'Beginn',
        shift: 'Verschiebung',
      },
      sameDay: 'Gleicher Tag',
      window: 'Vorher: {before}. Nachher: {after}.',
      becomesLate: 'Wird verspätet',
      becomesLateTooltip: 'Dieser Auftrag endet nach dem Zieltermin seines Loses, und erst dieser Entwurf macht das Los verspätet.',
      lateBefore: 'Schon verspätet',
      lateBeforeTooltip: 'Das Los dieses Auftrags lag schon vor diesem Lauf nach seinem Zieltermin.',
    },
    skippedOrders: {
      title: 'Nicht eingeplant: 1 Auftrag | Nicht eingeplant: {count} Aufträge',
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
      placedTag: 'Eingeplant',
      feedEmpty: 'Noch kein Auftrag bearbeitet.',
      columns: {
        outcome: 'Ergebnis',
      },
      backgroundHint:
        'Du kannst den Dialog schließen: Der Lauf geht weiter, und sein Entwurf öffnet sich zur Prüfung, sobald er fertig ist.',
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
      commitments: {
        broken: 'Bricht 1 Zusage | Bricht {count} Zusagen',
        brokenHint:
          'Diese zugesagten Aufträge wechseln die Maschine oder verlassen den Tag, der der Fertigung zugesagt wurde. Wenn du bestätigst, wird ein Auftrag, den Auto-Plan neu plant, für seinen neuen Tag neu zugesagt, oder er wird vorläufig, wenn er jetzt nach dem Horizont beginnt. Jeder andere behält seinen zugesagten Tag, bis du ihn mit „Zusage verlängern“ neu datierst.',
        shifted: 'Verschiebt 1 zugesagten Auftrag | Verschiebt {count} zugesagte Aufträge',
        committedDay: 'Zugesagter Tag',
        moved: 'Andere Maschine',
      },
      discard: 'Entwurf verwerfen',
      ready: 'Dein Auto-Plan-Entwurf ist fertig. Öffne Auto-Plan, um ihn zu prüfen.',
      leftAlone:
        'Unberührt: {pinned} angeheftet oder laufend, {today} für heute geplant, {committed} zugesagt an ihrem Platz.',
      tabs: {
        attention: 'Zu prüfen',
        placed: 'Eingeplant',
        redated: 'Umdatiert',
        promises: 'Terminzusagen',
      },
      attention: {
        none: 'Nichts muss geprüft werden.',
        late: 'Wird verspätet: 1 Auftrag | Wird verspätet: {count} Aufträge',
        ends: 'Ende',
        reason: 'Grund',
      },
      summary: {
        keeping: 'Bestätigen schreibt {placements} und datiert {orders} um.',
        breaking: 'Bestätigen schreibt {placements}, datiert {orders} um und bricht {commitments}.',
        placements: 'keine Einplanung | 1 Einplanung | {count} Einplanungen',
        orders: 'keinen Auftrag | einen Auftrag | {count} Aufträge',
        commitments: 'keine Zusage | eine Zusage | {count} Zusagen',
      },
      promises: {
        project: 'Projekt',
        projectPromise: 'Terminzusage des Projekts',
        lot: 'Los',
        none: 'Der Entwurf ändert keine Terminzusage.',
        target: 'Zieltermin',
        before: 'Jetzt',
        after: 'Mit dem Entwurf',
        turns: 'Kippt',
      },
    },
  },
}
