// Messages for productionSchedule, merged into the en-GB locale.
export default {
  tabLabel: 'Capacity',
  dateRange: 'Date range',
  weekPrefix: 'W',
  empty: 'No machines to show for this range.',
  machinesSectionTitle: 'Machines',
  staleSince:
    'Changes since {time} are still being worked into the stored planned dates. This board is already up to date.',
  engineFallback:
    'The scheduler could not date this board, so it shows the planned dates stored by the last successful run.',
  poolsSectionTitle: 'Machine Pools',
  poolsEmpty: 'No machine pools to show for this range.',
  machineOrdersEmpty: 'No orders in this range.',
  overbookedTooltip: '+{hours} overbooked',
  floatingTag: 'Unresolved',
  floatingTooltip:
    'This order is placed in the pool but not yet assigned to a specific machine; its dates are a forecast and may still shift.',
  floatingTooltipReserved: 'Reserved on {machine}.',
  crewLoad: {
    title: 'Crew Load',
    hint: 'People\'s minutes the dated work needs against the minutes the crews\' members are planned for, per week.',
    columns: {
      crew: 'Crew',
      shift: 'Shift',
      fourWeeks: 'Next 4 Weeks',
    },
    outsideShifts: 'Outside every shift',
    allShifts: 'All people once',
    shop: 'Whole Shop',
    uncovered: 'No Crew Qualified',
    notLevelled:
      'The rows per shift are not levelled: unless the scheduler plans with people, it dates manual work at its earliest start without a shared line, so near weeks can look overloaded. The four weeks ahead judge whether a crew keeps up. A person in two crews counts in both, so a crew row is an upper bound; the whole shop row counts everybody once.',
    peopleWithoutShift: 'Without a default shift, so counted only on days with a shift exception: {names}',
  },
  columns: {
    machine: 'Machine',
    orders: 'Orders',
    order: 'Order',
    lot: 'Lot',
    project: 'Project',
    item: 'Item',
    step: 'Step',
    window: 'Window',
    conflicts: 'Conflicts',
    committed: 'Committed',
  },
  commitment: {
    trigger: 'Extend Commitment',
    title: 'Extend Commitment',
    intro:
      'Commits the machine, the place in the queue and the day of every open order that starts up to {date}, {days} working days from today. The shop floor then works from that.',
    columns: {
      resource: 'Resource',
      committedThrough: 'Last Committed Day',
      lastCommit: 'Last Commit',
      status: 'Status',
      newOrders: 'New Orders',
      forecastDay: 'Forecast Day',
    },
    manualWork: 'Manual work',
    current: 'Current',
    stale: 'Stale',
    empty: 'No open orders to commit.',
    summary:
      'No order to commit yet. | 1 order to commit on {resources} resources. | {count} orders to commit on {resources} resources.',
    shifted:
      '1 committed order is forecast on another day than the one committed. | {count} committed orders are forecast on another day than the one committed.',
    redate: 'Re-date, keep the sequence',
    redateHint:
      'Commits these orders for their forecast day. Nothing moves; without it they keep the day the floor was told.',
    extend: 'Extend Commitment',
    extended: 'Committed through {date}. New orders: {committed}, re-dated: {redated}.',
    loadFailed: 'The commitment could not be loaded.',
    extendFailed: 'The commitment could not be extended.',
  },
  release: {
    trigger: 'Release Lots',
    title: 'Release Lots',
    intro:
      'The open lots not yet released to the floor. Releasing a lot plans its orders ahead of the lots still waiting; Extend Commitment then commits those inside the horizon. A lot is ready when its material is in the house or due by the end of the committed horizon.',
    columns: {
      material: 'Material',
      forecastStart: 'Forecast Start',
      ready: 'Ready',
    },
    material: {
      ready: 'In the house',
      dated: 'Due',
      assumed: 'No date',
    },
    ready: 'Ready',
    notReady: 'Not ready',
    notReadyWarning:
      '1 selected lot is not ready; its material may not be there in time. | {count} selected lots are not ready; their material may not be there in time.',
    empty: 'Every open lot is released.',
    submit: 'Release Selected',
    released: 'Released lots: {released}.',
    loadFailed: 'The lots to release could not be loaded.',
    releaseFailed: 'The lots could not be released.',
    dropReleased: 'Lot {lot} is released to the floor.',
    notReleasedTag: 'Not released',
    notReleasedTooltip:
      'The lot is not released to the floor yet, so this order is planned behind the released ones and is not committed.',
  },
  autoPlan: {
    trigger: 'Auto-Plan',
    title: 'Auto-Plan Schedule',
    description:
      'Proposes a priority and due-date-driven re-sequencing for every eligible queued order as a draft you review and confirm. In-progress orders are never touched; pinned orders are left alone unless you allow overwriting them below.',
    explain: {
      trigger: 'Explain',
      tooltip: 'Show how Auto-Plan works',
    },
    machines: 'Machines to include',
    assignMachines: 'Allow assigning machines',
    assignMachinesHint:
      'Off by default: only reorders orders within the machine they already have. When enabled, it may also assign a machine to an unassigned order, or move an order to a different one, whichever finishes it soonest among capable machines.',
    planningLevel: 'Planning level',
    planningLevelOptions: {
      machines: 'Machines',
      pools: 'Pools',
    },
    machinesLevelHint:
      'Pulls pool orders onto single machines. Committed orders that stay in their pool then wait behind them, so plan by pools when the floor picks the machine.',
    overwritePinned: 'Allow overwriting user-planned dates',
    overwritePinnedHint:
      'Off by default: a manually pinned order is left untouched, acting as a fixed anchor. When enabled, it becomes a candidate too, and any pinned order actually moved is unpinned, which turns it back into a normal auto-managed order.',
    replanCommitted: 'Also re-plan the committed horizon',
    replanCommittedHint:
      'Off by default: a committed order stays on its machine, at its place and on its day, and new orders go behind it. When enabled, committed orders become candidates too, and the review lists every commitment the draft would break. Needs the planning permission.',
    excludeTodaysPlanned: "Exclude today's planned items",
    excludeTodaysPlannedHint:
      "On by default: an order already planned to run today is left untouched, even if it hasn't started yet, so the shop floor's queue for today doesn't get reshuffled. Turn off to let Auto-Plan reconsider today's queue too.",
    responseTimeDays: 'Response time for planned start (days)',
    responseTimeDaysDefault: 'Company default',
    responseTimeDaysHint:
      "Buffer added to an external step's arrival and a raw material's arrival before either can gate the next step's earliest start. Left empty, the company's setting applies; a value here applies to this run only.",
    run: 'Run Auto-Plan',
    before: 'Before',
    after: 'After',
    noProposals: 'No orders needed re-planning.',
    redated: {
      hint: "Orders this run didn't place, but whose day changes once the draft is written.",
      kept: 'Every other open order kept its day. | 1 other open order kept its day. | {count} other open orders kept their day.',
      none: 'No other order moves to another day.',
      filter: {
        all: 'All',
        earlier: 'Earlier',
        later: 'Later',
      },
      columns: {
        column: 'Column',
        before: 'Before',
        after: 'After',
        shift: 'Shift',
        reason: 'Reason',
      },
      shift: {
        earlier: '1 day earlier | {count} days earlier',
        later: '1 day later | {count} days later',
        dated: 'Now dated',
        undated: 'No date',
      },
      reason: {
        readyNow: 'Ready now',
        readyNowDetail: 'Nothing holds it back.',
        queue: 'After {order}',
        queueRunning: 'Behind running {order}',
        queueDetail: 'Which ends {moment}.',
        queueOverrunDetail: 'Overrunning: {processed} of {quantity} reported, {left} left, ends about {moment}.',
        predecessor: 'After position {sequence}',
        predecessorDetail: '{order} ends {moment}.',
        predecessorReadyDetail: 'Position {sequence} is ready {moment}.',
        waitAfter: 'Wait after the step, {duration}',
        waitAfterDetail: 'Position {sequence} is ready {moment}.',
        orderLine: 'Waits for order line #{line}',
        orderLineDetail: 'Expected {date}, plus {days} response day. | Expected {date}, plus {days} response days.',
        orderLineArrivedDetail: 'Arrived {date}, plus {days} response day. | Arrived {date}, plus {days} response days.',
        orderLineForecast: 'Waits for the step at a supplier',
        orderLineForecastDetail:
          'No supplier date yet: forecast back {date}, plus {days} response day. | No supplier date yet: forecast back {date}, plus {days} response days.',
        orderLineLate: 'Order line #{line} is late',
        orderLineLateDetail:
          'Expected {date}, not delivered: counts as today, plus {days} response day. | Expected {date}, not delivered: counts as today, plus {days} response days.',
        rawMaterial: 'Waits for raw material',
        rawMaterialDetail: 'Ready {date}, response time included.',
        notBefore: 'Not before {date}',
        running: 'Running',
        runningDetail: '{processed} of {quantity} reported.',
        runningOverrunDetail: 'Overrunning: {processed} of {quantity} reported, {left} left.',
        pinned: 'Pinned',
        undated: 'No date yet',
        undatedDetail: "An earlier step or the raw material has no date yet.",
        walkedMeanwhile: 'Dated by a scheduler run in the meantime',
      },
    },
    placed: {
      filter: {
        all: 'All ({count})',
        later: 'Later ({count})',
        earlier: 'Earlier ({count})',
        moved: 'Other Machine ({count})',
      },
      columns: {
        where: 'Where',
        starts: 'Starts',
        shift: 'Shift',
      },
      sameDay: 'Same day',
      window: 'Before: {before}. After: {after}.',
      becomesLate: 'Becomes late',
      becomesLateTooltip: "This order ends after its lot's target date, and only this draft makes the lot late.",
      lateBefore: 'Late before',
      lateBeforeTooltip: "This order's lot was past its target date before this run already.",
    },
    skippedOrders: {
      title: 'Could Not Be Placed: 1 Order | Could Not Be Placed: {count} Orders',
      reasons: {
        waiting_on_material: 'Waiting on material',
        waiting_on_materialTooltip:
          "This order's raw material has neither arrived nor been ordered with a delivery date, so it's left unplanned until the demand is allocated or ordered.",
        no_eligible_machine: 'No eligible machine',
        no_eligible_machineTooltip:
          'No machine within the selected scope is capable of this order.',
        no_eligible_pool: 'No eligible pool',
        no_eligible_poolTooltip:
          'No machine pool is capable of this order at the Pools planning level.',
        no_eligible_pool_member: 'No pool member in scope',
        no_eligible_pool_memberTooltip:
          'A capable pool exists, but none of its member machines is within the selected scope of this run.',
        machine_down: 'Machine down',
        machine_downTooltip:
          'An eligible machine (or pool member) exists, but it currently has an open downtime, so it was excluded from this run.',
        changed_while_planning: 'Changed while planning',
        changed_while_planningTooltip:
          'An order in the queue this order came from or would go to changed while the run was planning, so the queue was left as it is. Run Auto-Plan again to place it.',
        unknown: 'Not placed',
        unknownTooltip: 'The planner could not place this order.',
      },
    },
    progress: {
      preparing: 'Preparing…',
      loading_orders: 'Loading production orders…',
      scoring: 'Prioritising orders…',
      placing: 'Placing orders…',
      recomputing: 'Recalculating machine schedules…',
      finalizing: 'Preparing results…',
      counter: '{current} / {total}',
      skippedTag: 'skipped',
      placedTag: 'Placed',
      feedEmpty: 'No order handled yet.',
      columns: {
        outcome: 'Outcome',
      },
      backgroundHint:
        'You can close this dialog: the run continues, and its draft opens for review once it is ready.',
    },
    errors: {
      unknown: 'Something went wrong. Please try again.',
      connectionLost:
        'Connection lost, the run continues on the server. Check the schedule board in a moment.',
    },
    observer: {
      title: 'Auto-plan is running',
      startedBy: 'Started by {user}',
      startedAt: 'at {time}',
      blocked: 'A new run can only be started once this one has finished.',
      finished: 'The run started by {user} has finished.',
    },
    review: {
      intro: 'Review the draft. Nothing is written yet.',
      expires: 'The draft expires at {time}.',
      changed:
        'A queue changed in the meantime, so nothing was written and Auto-Plan planned again. Review the new draft.',
      confirmed: 'Draft written. | Draft written: 1 placement. | Draft written: {count} placements.',
      confirm: 'Confirm Draft',
      discard: 'Discard Draft',
      ready: 'Your Auto-Plan draft is ready. Open Auto-Plan to review it.',
      leftAlone:
        'Left alone: {pinned} pinned or running, {today} planned for today, {committed} committed in place.',
      tabs: {
        attention: 'Needs Attention',
        placed: 'Placed',
        redated: 'Re-dated',
        promises: 'Promises',
      },
      attention: {
        none: 'Nothing needs your attention.',
        late: 'Becomes Late: 1 Order | Becomes Late: {count} Orders',
        ends: 'Ends',
        reason: 'Reason',
      },
      summary: {
        keeping: 'Confirm writes {placements} and re-dates {orders}.',
        breaking: 'Confirm writes {placements}, re-dates {orders} and breaks {commitments}.',
        placements: 'no placement | 1 placement | {count} placements',
        orders: 'no order | 1 order | {count} orders',
        commitments: 'no commitment | 1 commitment | {count} commitments',
      },
      commitments: {
        broken: 'Breaks 1 Commitment | Breaks {count} Commitments',
        brokenHint:
          'These committed orders move to another machine or off the day the floor was told. When you confirm, an order Auto-Plan re-plans is committed anew for its new day, or turns provisional if it now starts beyond the horizon. Every other one keeps its committed day until you re-date it with Extend Commitment.',
        shifted: 'Shifts 1 Committed Order | Shifts {count} Committed Orders',
        committedDay: 'Committed Day',
        moved: 'Other machine',
      },
      promises: {
        project: 'Project',
        projectPromise: 'Project Promise',
        lot: 'Lot',
        none: 'The draft changes no promise.',
        target: 'Target date',
        before: 'Now',
        after: 'With the draft',
        turns: 'Turns',
      },
    },
  },
}
