// Messages for productionMachinePools, merged into the en-GB locale.
export default {
  controls: {
    new: 'New Pool',
    search: 'Search pools…',
  },
  views: {
    sortByItems: {
      nameAsc: 'Name (A → Z)',
      nameDesc: 'Name (Z → A)',
      createdDesc: 'Created (newest first)',
      createdAsc: 'Created (oldest first)',
    },
  },
  columns: {
    name: 'Name',
    machines: 'Machines',
    note: 'Note',
    created: 'Created',
    actions: 'Actions',
  },
  table: {
    empty: 'No machine pools yet.',
  },
  filters: {
    filterBy: 'Filter',
    any: 'Any',
  },
  editPool: 'Edit Pool',
  errors: {
    unknown: 'Something went wrong. Please try again.',
  },
  create: {
    createTitle: 'New Machine Pool',
    editTitle: 'Edit Machine Pool',
    archivedMembers:
      '{count} archived machine does not count for this pool. | {count} archived machines do not count for this pool.',
    archivedMachine: 'Archived. Restore the machine first to add it.',
    fields: {
      name: 'Name',
      machines: 'Machines',
      machinesPlaceholder: 'Select machines…',
      note: 'Note',
    },
    errors: {
      required: 'Please fill in all required fields.',
      unknown: 'Something went wrong. Please try again.',
    },
  },
}
