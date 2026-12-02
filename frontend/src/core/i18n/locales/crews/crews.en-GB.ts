// Messages for crews, shifts and people, merged into the en-GB locale.
export default {
  tabs: {
    crews: 'Crews',
    shifts: 'Shifts',
    people: 'People',
  },
  crews: {
    controls: {
      new: 'New Crew',
      search: 'Search crews…',
    },
    columns: {
      actions: 'Actions',
      name: 'Name',
      members: 'Members',
      methods: 'Methods',
      note: 'Note',
    },
    table: {
      empty: 'No crews yet.',
    },
    edit: 'Edit Crew',
    lead: 'Lead',
    errors: {
      unknown: 'Something went wrong. Please try again.',
    },
    form: {
      createTitle: 'New Crew',
      editTitle: 'Edit Crew',
      fields: {
        name: 'Name',
        note: 'Note',
        members: 'Members',
        membersPlaceholder: 'Add people…',
        lead: 'Lead',
        fabricationMethods: 'Fabrication Methods',
        inspectionMethods: 'Inspection Methods',
        methodsPlaceholder: 'Select methods…',
        addFrom: 'Add Members From',
        addFromPlaceholder: 'Pick a user group…',
      },
      hints: {
        members: 'The members are qualified for the crew\'s methods.',
        leadOnly: 'As its lead you change the members of this crew who are not leads.',
        addFrom: 'Copies the group\'s people once; later changes of the group are not followed.',
      },
      removeMember: 'Remove {name}',
      errors: {
        required: 'Please fill in all required fields.',
        unknown: 'Something went wrong. Please try again.',
      },
    },
  },
  shifts: {
    controls: {
      new: 'New Shift',
      search: 'Search shifts…',
    },
    columns: {
      actions: 'Actions',
      name: 'Name',
      hours: 'Hours per Week',
      note: 'Note',
    },
    table: {
      empty: 'No shifts yet.',
    },
    edit: 'Edit Shift',
    errors: {
      unknown: 'Something went wrong. Please try again.',
    },
    form: {
      createTitle: 'New Shift',
      editTitle: 'Edit Shift',
      fields: {
        name: 'Name',
        note: 'Note',
        hours: 'Working Hours',
      },
      errors: {
        required: 'Please fill in all required fields.',
        unknown: 'Something went wrong. Please try again.',
      },
    },
  },
  people: {
    columns: {
      actions: 'Actions',
      name: 'Name',
      crews: 'Crews',
      shift: 'Default Shift',
      maxDaily: 'Daily Maximum',
      share: 'Plannable Share',
    },
    table: {
      empty: 'Nobody is a member of a crew yet.',
    },
    noShift: 'No shift',
    noLimit: 'No limit',
    minutes: '{minutes} min',
    percent: '{value} %',
    editPlanning: 'Edit Planning',
    absences: 'Absences',
    errors: {
      unknown: 'Something went wrong. Please try again.',
    },
    planning: {
      title: 'Planning of {name}',
      fields: {
        shift: 'Default Shift',
        shiftPlaceholder: 'No default shift',
        maxDaily: 'Daily Maximum (minutes)',
        maxDailyPlaceholder: 'No limit',
        share: 'Plannable Share (%)',
      },
      hints: {
        shift: 'Without a default shift the person has no minutes to plan.',
        share: 'The part of the shift planning counts with; the rest covers what nobody books.',
        presence: 'The default shift is changed by a lead of one of the person\'s crews or with Write Crews and Shifts.',
      },
    },
    absenceDialog: {
      title: 'Absences of {name}',
      from: 'From',
      to: 'To',
      day: 'Day',
      wholeDay: 'Whole Day',
      minutes: 'Minutes Absent',
      add: 'Add Absence',
      empty: 'No absences in this period.',
      deleteConfirm: 'Delete the absence on {date}?',
      extentWholeDay: 'Whole day',
      columns: {
        day: 'Day',
        extent: 'Absent',
        enteredBy: 'Entered By',
      },
    },
  },
}
