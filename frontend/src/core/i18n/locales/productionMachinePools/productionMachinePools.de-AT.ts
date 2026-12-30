// Messages for productionMachinePools, merged into the de-AT locale.
export default {
  controls: {
    new: 'Neuer Pool',
    search: 'Pools suchen…',
  },
  views: {
    sortByItems: {
      nameAsc: 'Name (A → Z)',
      nameDesc: 'Name (Z → A)',
      createdDesc: 'Erstellt (neueste zuerst)',
      createdAsc: 'Erstellt (älteste zuerst)',
    },
  },
  columns: {
    name: 'Name',
    machines: 'Maschinen',
    note: 'Notiz',
    created: 'Erstellt',
    actions: 'Aktionen',
  },
  table: {
    empty: 'Noch keine Maschinenpools vorhanden.',
  },
  filters: {
    filterBy: 'Filtern',
    any: 'Beliebig',
  },
  editPool: 'Pool bearbeiten',
  errors: {
    unknown: 'Etwas ist schiefgelaufen. Bitte versuche es erneut.',
  },
  create: {
    createTitle: 'Neuer Maschinenpool',
    editTitle: 'Maschinenpool bearbeiten',
    archivedMembers:
      '{count} archivierte Maschine zählt für diesen Pool nicht. | {count} archivierte Maschinen zählen für diesen Pool nicht.',
    archivedMachine: 'Archiviert. Stelle die Maschine zuerst wieder her, um sie aufzunehmen.',
    fields: {
      name: 'Name',
      machines: 'Maschinen',
      machinesPlaceholder: 'Maschinen auswählen…',
      note: 'Notiz',
    },
    errors: {
      required: 'Bitte alle Pflichtfelder ausfüllen.',
      unknown: 'Etwas ist schiefgelaufen. Bitte versuche es erneut.',
    },
  },
}
