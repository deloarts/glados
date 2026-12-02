// Messages for crews, shifts and people, merged into the de-AT locale.
export default {
  tabs: {
    crews: 'Teams',
    shifts: 'Schichten',
    people: 'Personen',
  },
  crews: {
    controls: {
      new: 'Neues Team',
      search: 'Teams suchen…',
    },
    columns: {
      actions: 'Aktionen',
      name: 'Name',
      members: 'Mitglieder',
      methods: 'Verfahren',
      note: 'Notiz',
    },
    table: {
      empty: 'Noch keine Teams.',
    },
    edit: 'Team bearbeiten',
    lead: 'Leitung',
    errors: {
      unknown: 'Etwas ist schiefgelaufen. Bitte versuch es noch einmal.',
    },
    form: {
      createTitle: 'Neues Team',
      editTitle: 'Team bearbeiten',
      fields: {
        name: 'Name',
        note: 'Notiz',
        members: 'Mitglieder',
        membersPlaceholder: 'Personen hinzufügen…',
        lead: 'Leitung',
        fabricationMethods: 'Fertigungsverfahren',
        inspectionMethods: 'Prüfverfahren',
        methodsPlaceholder: 'Verfahren auswählen…',
        addFrom: 'Mitglieder übernehmen aus',
        addFromPlaceholder: 'Benutzergruppe wählen…',
      },
      hints: {
        members: 'Die Mitglieder sind für die Verfahren des Teams qualifiziert.',
        leadOnly: 'Als Leitung änderst du die Mitglieder dieses Teams, die keine Leitung sind.',
        addFrom: 'Übernimmt die Personen der Gruppe einmal; spätere Änderungen der Gruppe werden nicht nachgezogen.',
      },
      removeMember: '{name} entfernen',
      errors: {
        required: 'Bitte füll alle Pflichtfelder aus.',
        unknown: 'Etwas ist schiefgelaufen. Bitte versuch es noch einmal.',
      },
    },
  },
  shifts: {
    controls: {
      new: 'Neue Schicht',
      search: 'Schichten suchen…',
    },
    columns: {
      actions: 'Aktionen',
      name: 'Name',
      hours: 'Stunden pro Woche',
      note: 'Notiz',
    },
    table: {
      empty: 'Noch keine Schichten.',
    },
    edit: 'Schicht bearbeiten',
    errors: {
      unknown: 'Etwas ist schiefgelaufen. Bitte versuch es noch einmal.',
    },
    form: {
      createTitle: 'Neue Schicht',
      editTitle: 'Schicht bearbeiten',
      fields: {
        name: 'Name',
        note: 'Notiz',
        hours: 'Arbeitszeiten',
      },
      errors: {
        required: 'Bitte füll alle Pflichtfelder aus.',
        unknown: 'Etwas ist schiefgelaufen. Bitte versuch es noch einmal.',
      },
    },
  },
  people: {
    columns: {
      actions: 'Aktionen',
      name: 'Name',
      crews: 'Teams',
      shift: 'Standardschicht',
      maxDaily: 'Tageshöchstmaß',
      share: 'Planbarer Anteil',
    },
    table: {
      empty: 'Noch niemand ist Mitglied eines Teams.',
    },
    noShift: 'Keine Schicht',
    noLimit: 'Keine Grenze',
    minutes: '{minutes} min',
    percent: '{value} %',
    editPlanning: 'Planung bearbeiten',
    absences: 'Abwesenheiten',
    errors: {
      unknown: 'Etwas ist schiefgelaufen. Bitte versuch es noch einmal.',
    },
    planning: {
      title: 'Planung von {name}',
      fields: {
        shift: 'Standardschicht',
        shiftPlaceholder: 'Keine Standardschicht',
        maxDaily: 'Tageshöchstmaß (Minuten)',
        maxDailyPlaceholder: 'Keine Grenze',
        share: 'Planbarer Anteil (%)',
      },
      hints: {
        shift: 'Ohne Standardschicht hat die Person keine Minuten zum Planen.',
        share: 'Der Teil der Schicht, mit dem die Planung rechnet; der Rest deckt, was niemand bucht.',
        presence: 'Die Standardschicht ändert eine Leitung eines Teams der Person oder wer Teams und Schichten schreiben darf.',
      },
    },
    absenceDialog: {
      title: 'Abwesenheiten von {name}',
      from: 'Von',
      to: 'Bis',
      day: 'Tag',
      wholeDay: 'Ganzer Tag',
      minutes: 'Minuten abwesend',
      add: 'Abwesenheit hinzufügen',
      empty: 'Keine Abwesenheiten in diesem Zeitraum.',
      deleteConfirm: 'Die Abwesenheit am {date} löschen?',
      extentWholeDay: 'Ganzer Tag',
      columns: {
        day: 'Tag',
        extent: 'Abwesend',
        enteredBy: 'Eingetragen von',
      },
    },
  },
}
