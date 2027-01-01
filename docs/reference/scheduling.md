# scheduling

The exact behaviour of the scheduler and of Auto-Plan: how an order's window is placed, which windows are kept, when the walk runs, how Auto-Plan reads, places and writes, the tenant timezone, machine calendars, machine capability, the nightly baseline of the dates, the lot promise, the crew load, learned estimates, the constructive engine that dates the shop, the commitment the floor works from, the release of lots to the floor and the expected setup. The concept is in [CONTRIBUTING.md section 11](../CONTRIBUTING.md#11-scheduling-and-auto-plan).

- [1 placing an order](#1-placing-an-order)
  - [1.1 where an order starts](#11-where-an-order-starts)
  - [1.2 running orders and kept windows](#12-running-orders-and-kept-windows)
  - [1.3 machines without working time](#13-machines-without-working-time)
  - [1.4 external work](#14-external-work)
- [2 dependency order and chain cycles](#2-dependency-order-and-chain-cycles)
- [3 when the walk runs](#3-when-the-walk-runs)
- [4 Auto-Plan](#4-auto-plan)
  - [4.1 read, place and write](#41-read-place-and-write)
  - [4.2 candidates and anchors](#42-candidates-and-anchors)
  - [4.3 planning levels](#43-planning-levels)
- [5 the tenant timezone](#5-the-tenant-timezone)
- [6 machine calendars and downtime](#6-machine-calendars-and-downtime)
- [7 machine capability](#7-machine-capability)
- [8 the nightly baseline](#8-the-nightly-baseline)
- [9 the lot promise](#9-the-lot-promise)
  - [9.1 the forecast finish](#91-the-forecast-finish)
  - [9.2 the buffer status](#92-the-buffer-status)
  - [9.3 when it is computed](#93-when-it-is-computed)
  - [9.4 signals and the morning digest](#94-signals-and-the-morning-digest)
- [10 crews and the crew load](#10-crews-and-the-crew-load)
  - [10.1 crews, shifts and people](#101-crews-shifts-and-people)
  - [10.2 buckets and people minutes](#102-buckets-and-people-minutes)
  - [10.3 the crew load on the board](#103-the-crew-load-on-the-board)
  - [10.4 who may change what](#104-who-may-change-what)
- [11 learned estimates](#11-learned-estimates)
  - [11.1 samples](#111-samples)
  - [11.2 what is learned](#112-what-is-learned)
  - [11.3 where it shows](#113-where-it-shows)
  - [11.4 time against sold](#114-time-against-sold)
- [12 the constructive engine](#12-the-constructive-engine)
  - [12.1 the shared rules](#121-the-shared-rules)
  - [12.2 repair mode](#122-repair-mode)
  - [12.3 people in the engine](#123-people-in-the-engine)
  - [12.4 validator and score](#124-validator-and-score)
  - [12.5 dating the shop](#125-dating-the-shop)
  - [12.6 Auto-Plan's draft](#126-auto-plans-draft)
- [13 the commitment](#13-the-commitment)
  - [13.1 what is committed](#131-what-is-committed)
  - [13.2 extending and uncommitting](#132-extending-and-uncommitting)
  - [13.3 Auto-Plan and manual edits](#133-auto-plan-and-manual-edits)
  - [13.4 where it stands](#134-where-it-stands)
  - [13.5 where the floor sees it](#135-where-the-floor-sees-it)
  - [13.6 the planning board](#136-the-planning-board)
  - [13.7 late orders](#137-late-orders)
- [14 the release of lots](#14-the-release-of-lots)
  - [14.1 when a lot is released](#141-when-a-lot-is-released)
  - [14.2 what release changes](#142-what-release-changes)
  - [14.3 releasing by hand](#143-releasing-by-hand)
- [15 the expected setup](#15-the-expected-setup)

## 1 placing an order

The constructive engine (section 12) dates the schedule; one such dating run of the whole schedule is called a walk. The rules it places an order with live in `src/modules/fulfillment/domain/services/scheduling/`, and each machine's queue is placed in `queue_sequence` order. A manual or inspection order without a machine shares no queue: each one is placed on its own against the admin default calendar, so manual orders take no capacity from each other and their `queue_sequence` changes no date.

### 1.1 where an order starts

- An order on a machine or pool queue starts at the later of the previous order's planned end and its earliest start. A manual order without a machine starts at its earliest start.
- The earliest start is the latest of `not_before`, the readiness of every earlier open position of its lot, and, for sequence 1, the raw material's arrival. The readiness follows `buffered_ready_day`: an arrival, an external position's delivery or ready-for-pickup and the raw material, counts on its day plus `response_time_days`, and an in-house share counts on the day its pieces are ready, with no day added.
- An expected arrival day that has passed without the delivery or a ready-for-pickup event counts as today, the day of the walk's own `now`, so a late supplier or late material pushes the steps after it on every walk. An actual delivery or pickup event always wins.
- A queued order also never starts before the pieces of its earlier positions' internal work are ready, taken as a moment (`predecessor_ready_moment`): their latest planned end plus the position's wait after it, plus the production setting `internal_handoff_minutes` (default 0). A successor in house therefore starts right after its predecessor ends, the same day, unless a wait or a handoff holds it.
- A position waits after it as long as its last step's method says (`wait_after_minutes` on fabrication and inspection methods), an `UNASSIGNED` one that no supplier usually does too, since it will be done in house, the internal share of a `MIXED` position as long as its last in-house step, and an `EXTERNAL` or outsourced `UNASSIGNED` position not at all. The rule is `domain/policies/wait_after.py`, public so the quality KPIs use it too. The wait runs on clock time, overnight and over weekends.
- A completed position still holds its successor while its wait runs: the latest actual end of its completed orders plus the wait, while that day is today or later. A position still running takes the later of that and its own end, so a split position keeps the wait of its completed order. Such a position never makes the chain unknown, gets no forecast, so the dates it stores stay as they are, and once its wait is over it holds nothing back.
- An order is flagged `past_target_date` when its pieces are ready after the lot's target date: its planned end plus the wait after its position, on the tenant day. The planning exceptions and the late-lot KPI compare the same end plus wait, and the planning exceptions count a completed order of a lot that is not terminal while its wait runs, so a lot stays late until its last wait is over.
- An order stays undated when an earlier open position has no date at all, or when its raw material has neither arrived nor a forecast, unless parts are already waiting at its step.
- A queued order never starts before now, so a readiness date in the past does not plan it in the past.
- The walk writes no window onto an order that was completed or canceled, re-pinned or moved to another queue place after the walk read it.

### 1.2 running orders and kept windows

- Running orders come first on their machine, wherever they sit in the queue, since the machine is busy with them now.
- A running order anchors at its latest start or resume, which may lie in the past: the end of its latest closed interruption, or else `actual_start`, because `actual_start` keeps the first start for the net work time.
- A running order ends at the later of its original end and what its progress forecasts (`running_window` in `walk_rules.py`). The original end is the start plus the estimate, or after a resume with pieces processed by then (the completions recorded before the resume), the resume plus the pieces left at the resume. With pieces processed (accepted and rejected, a reversal netted out) the forecast is now plus the pieces left at the minutes per piece of `resolve_effective_per_piece_minutes`, without setup; without any, or without minutes per piece, it is now. Both are placed on the machine calendar, so an overrun outside working time ends when work resumes, and the orders after it follow the stretched end.
- Pinned orders keep their window, and pinning is the only manual lock on a window.
- A pin locks the plan, not the work. Moving, splitting or merging a pinned order needs `manage:production_orders` (`assert_can_update`), while starting, pausing, booking, scrapping and assessing it needs only `write:production_orders` (`assert_can_write`), because a drop on the planning board pins the order the floor is then told to do.
- A running or pinned order's window is an obstacle on its machine, not a step of its cursor (`KeptWindow` in `walk_rules.py`). The other orders keep their sequence: each starts at the cursor when it fits whole before the next kept window, and after that window otherwise, never split around it. A pin far ahead so leaves the time before it usable. An order moved behind a kept window names that order as the one it follows.
- A committed order keeps its machine, its place and its day, not its window: its times follow the forecast like any queued order's (section 13).
- A placement, a reassign or a reorder drops the moved order's window, so the order shows no stale dates until the walk places it again.
- A running anchor never moves the next order's start back.
- A running anchor that begins before the previous order on its queue ends, a second running order on one machine included, is flagged `window_overlap`, and so is a pinned window that overlaps another kept window on its machine.
- A kept window that begins before the previous step of its lot is ready (the same moment a queued order would wait for) is flagged `window_before_predecessor` and kept too.

### 1.3 machines without working time

- A machine whose calendar holds no working time, such as a week of zero hours or a downtime that never ends, leaves only its own queue undated, flagged `no_working_time`.
- A pool places its orders on a member that works.
- An archived machine stays a member of its pool, so that restoring it brings it back, and does nothing there: the walk, Auto-Plan, the board, the capability check and the lots filter read `MachinePool.active_machine_ids` and `active_machines`. A pool whose members are all archived behaves as an empty one.
- An archived pool takes no new order (`assert_pool_takes_work`) and keeps the ones it has.
- Every walk, Auto-Plan's included, cuts open and upcoming downtimes out of the machine calendars.
- An open downtime blocks the rest of the local day from its start, so one reported ahead blocks its own day and marks the machine down only once it begins.

### 1.4 external work

The rules live in `domain/services/scheduling/external_work.py`, and the production lot repository mirrors in SQL which positions count as external work.

- External work is an open position that is `EXTERNAL` or `MIXED`, or `UNASSIGNED` with a fabrication step whose method is usually outsourced (`required_external`).
- Every walk forecasts each position of external work of a lot that is not terminal, also when no production order exists at all, by walking the lot's whole chain of open positions as an order's predecessors are walked. A position no later order reads, such as the last one of a lot, gets its forecast that way.
- The forecast pickup (`planned_pickup_date`) is the ready date of the chain before the position, its in-house shares with their wait after them, or the raw material's for the first position, plus `response_time_days`. The chain includes a completed position whose wait still runs. The forecast delivery (`planned_delivery_date`) is pickup plus the position's lead days, the supplier's when it has a line, else the sum of its methods' lead times with `default_external_lead_days` for a method without one.
- A forecast never counts from a day before today (`PredecessorPosition.forecast_floor`), because nobody can send pieces off in the past. So a step nobody has ordered yet moves on by a day each day until it is ordered, and so does a step that was picked up without a supplier date, since no pickup day is stored.
- A position with nothing open before it, because its earlier steps are done its lot has no raw material demand or the raw material came from stock, has its pieces ready today. It has no forecast only while an earlier open position, or its raw material, has no date. Canceled positions are not in the chain, so a step after a canceled first one counts from today even while the raw material is still on its way.
- An outsourced `UNASSIGNED` position is forecast for display only. It contributes nothing to the chain, so the orders after it stay undated as before.
- The latest pickup (`latest_pickup_date`) counts back from the lot's target date less `external_safety_margin_days`, the way Auto-Plan dates its positions: a position done in house takes its remaining minutes in days of 480 minutes, at least one, and an external one its lead days, all in calendar days and without waiting at the machines. A position's wait after it counts in whole calendar days, rounded up, and a completed position whose wait still runs counts nothing. An external position must be back when the position after it has to start and leaves its lead days before that.
- A position's remaining minutes are its active orders' estimates, or without any its steps' setup plus their minutes per piece for the pieces not done yet.
- A lot without a target date gives its external work no latest pickup.

## 2 dependency order and chain cycles

- The engine places the orders in dependency order (section 12.2), so an order is placed only once every earlier position of its lot is placed and reads their final readiness. One run settles every lot chain.
- Before placing, the engine looks for wait cycles (`chain_cycles.py`), such as a step queued ahead of its own predecessor on one machine, and leaves the orders on one undated, flagged `chain_cycle`, so they take no capacity and no date runs away. Manual orders without a machine share no queue, so only the waits on their lot's earlier positions count for them.
- The later steps of their lots wait for the cycle's orders as for any undated predecessor.
- Where an order waits, through its chain, on a pool order, the pool order is placed first, so a pool causes no cycle.
- Auto-Plan keeps the orders of one lot in position order, so it never creates such a cycle itself.

## 3 when the walk runs

- A write that can move a planned date requests a walk of the whole schedule after its commit (`recompute_schedule_after_commit`).
- Besides the order, lot and line writers, these writes are the machine calendars, working hours, exceptions and downtimes, tenant holidays, the production and general settings, machine pools, a machine's update, archive and restore, a lot step's delete and reorder, a position regroup, a supplier or fabrication method change (their lead times date external steps), an inspection method change (its wait dates the steps after its checks), a line or a whole order moved to another supplier, a lot's priority and delivery date, an added or appended step, every saved change of a lot's structure, a step's method, estimates or unattended share, the delivery date of a project's made work and a changed desired date of a made item demand (it is the target date of the lots allocated to it that have none).
- The writes of what only the engine reads request a walk too: a person's deactivation and reactivation, crews, shifts, a person's planning, absences and shift exceptions, a machine's planning, and every change of the planning settings.
- In the app the request only draws a coalescing generation and stages a `ScheduleRecomputeRequested` event (`RecomputeMachineSchedule` built with `defer`).
- The `schedule` event worker walks on a fresh session, skipping a walk that a concurrent one already covered.
- A tick in every worker walks every 15 minutes and right after tenant midnight too (`schedule_tick.py`).
- Every walk holds the `SCHEDULE_RECOMPUTE` advisory lock, also while Redis, which only coalesces, is down.
- The board's "schedule stale since" mark is set before a request draws its generation, so the walk that covers it clears it, and a walk that fails puts it back.
- A worker that skips a covered generation clears the mark too when no newer generation is drawn, since a mark set while the covering walk ran is otherwise left for the next tick.
- A confirmed Auto-Plan draft walks in the request once it is written (section 12.6). A walk that fails there is logged and rolled back, the draft stays written and the stale mark makes the next walk date it.
- A walk the engine cannot finish raises `EngineDatingFailedError` (section 12.5); the event worker and the tick then send the ops alert mail.
- Auto-Plan does not walk before placing. Late arrivals already count as today when it builds its contexts, and it places its running anchors with the current time, so an overrun stretches them there; only an in-house predecessor on another machine whose stretched end is not saved yet stays stale, until the next walk.
- The tests walk in the request too (`SCHEDULING__RECOMPUTE_IN_BACKGROUND`).

## 4 Auto-Plan

Auto-Plan lives in `src/modules/fulfillment/application/use_cases/production_schedule/auto_plan.py`.

### 4.1 read, place and write

- Auto-Plan runs in three parts.
- It reads its machines, the queues and the scheduling data in a transaction that commits before the placement.
- The placement runs on copies of the orders without any lock held.
- The write locks every queue it may write, the unassigned one included, and the queued orders in them, and reads the queues again.
- A queue that no longer holds the orders it held at the read keeps its state, because an order in it was started, pinned, moved, added, canceled or completed meanwhile. A placement out of it or into it is not written and is reported as skipped with the reason `changed_while_planning`, and a run on the current queues places it again.
- A machine archived meanwhile stops the run with 409 `ConcurrentModificationError`.
- A write that lost a race (a deadlock, a serialization failure or a lock wait that hit `lock_timeout`) is rolled back and written once more against the queues as they are then. The read committed, so `LostRaceRetryMiddleware` cannot repeat the request itself.
- A start takes its machine's queue lock before its row locks, like every queue writer, so it waits only for Auto-Plan's short write.
- The write, its locks, the check of each queue and the retry live in `QueuePlanWriter` (`application/services/queue_plan_writer.py`). It takes a `QueuePlan`, the queues the run read and the placements it made, and writes it all or nothing: when any queue changed, nothing is written. `settle` matches a plan against queues without writing, which a draft uses to drop the placements a changed queue would refuse.
- Its draft reads every open order's window before and after the engine dated it, and answers with the orders the engine moved to another tenant day without the run placing them (`_redated.py`), and with how many kept their day. A move within the same day is only counted.
- Each re-dated order carries the reason its placement got (`placement_reason.py`): the order ahead on its queue, an in-house predecessor and its wait, an order line and whether it is late, the raw material, `not_before` or nothing beyond now, and for a running, pinned or undated order a reason of its own. The reason names the floor `place_on_queue` took, so it always agrees with the dates.

### 4.2 candidates and anchors

- Auto-Plan only moves `QUEUED` orders.
- Pinned, running, paused and out-of-scope orders, and by default orders planned for today, are anchors that candidates are placed around. A candidate fills the time before a pinned or running anchor's window where it fits whole (`machine_kept_windows`), as the walk places it.
- A run on some machines leaves an order without a machine alone when only machines outside the run could take it, such as another team's work. At the `pools` level that is when none of its eligible pools has a member in the run, and at the `machines` level when no machine in the run is eligible.
- An order nothing at all could take stays a candidate, so its skip is reported.
- A candidate's due date counts back from its lot's target date (`compute_position_due_dates`): a position is due when its successor has to start, less the days its pieces wait after it, and the position before it is due before that less its lead days.
- A manual or unassigned inspection step without a machine is no candidate either, since the engine dates it, unless it waits on material.
- The live progress stream reports exactly the candidates the result reports, and every skip carries its reason.
- A candidate Auto-Plan cannot place keeps its queue place unless a placement of the run went into that queue, so a run that places nothing, or a candidate of an archived pool, changes no queue.
- Machines that are down right now are never trial-placed, and Auto-Plan excludes them from its run.
- `overwrite_pinned` makes pinned orders movable and clears the pin of any order it moves.
- Committed orders are anchors too, so new orders go behind them, and the result counts them as `skipped_committed`. `replan_committed` makes them candidates; it needs `write:production_plan` when the run starts, since it may break the floor's week (section 13.3).

### 4.3 planning levels

- Without `assign_machines` a candidate is only re-sequenced on the machine it already has.
- Pool-assigned orders are always resolved to a capable pool member at the `machines` planning level. A committed order that stays in its pool is then dated behind those members' queues, since the engine draws a pool order only when no dedicated order is ready (section 12.2), so a shop whose floor picks the machine plans at the `pools` level, which the dialog defaults to.
- At the `pools` level Auto-Plan never writes `machine_id` and treats machine-resolved orders as anchors.
- Manual and inspection positions are never pool-assigned, and Auto-Plan never invents a machine for an inspection step.

## 5 the tenant timezone

- Today is the current date in the tenant's default timezone, the general admin setting `default_timezone`.
- An order counts as planned for today when its planned window, converted from the stored UTC to that timezone, touches that date, so an order planned from 23:30 to 00:30 local time belongs to both local days.
- A machine calendar's hours are local to that timezone. Each day holds intervals of a local start time and a length of at most 1440 minutes.
- An interval belongs to the day it starts on also when it runs past midnight, and it is converted to UTC with its own day's offset, so the hours keep their local time across a daylight saving change.
- Touching windows of consecutive days merge, and a downtime is cut out of the windows where it falls.
- Every other day in the scheduling package is a day of that timezone too, while stored instants stay UTC.
- An instant counts on the local day it falls on. This covers a planned end against the lot's target date (an order ending at 23:30 UTC on its target date is late in Vienna, where it is already the next day), an actual delivery, a ready-for-pickup event or a planned end as a readiness date, and a running order's start in the earliest-start explanation.
- A day used as a floor, such as `not_before` or a readiness date, starts at local midnight with that day's own offset, also on a daylight saving switch.
- The waiting flag, the planning exceptions' late check and the late arrival rule compare with the local today. The walk and Auto-Plan each read the clock once per run and hand that day to every context they build (`SchedulingPrefetch.today`), and read paths take `today_in(zone)`.
- The zone is passed explicitly. Each `OrderSchedulingContext` carries it as `zone`, the readiness resolvers take it as a parameter, the walk callers pass it to `build_contexts`, and the read paths resolve it from `SchedulingRepos.settings`.

## 6 machine calendars and downtime

- A machine's working time per weekday comes from its own `MachineWorkingHours.weekly_hours` or, without one, from `AdminProductionSettings.default_weekly_hours`.
- Per weekday that is a list of intervals, each a local start time and a length in minutes (`value_objects/work_interval.py`).
- A `MachineCalendarException` replaces one date on top of either with one interval from its `start_minute`, such as a maintenance window, an extra shift or a machine open on a holiday.
- A `TenantHoliday` (Resources, Holidays) closes every machine from its start to its end date, under the machine's exceptions.
- A `MachineDowntime` is a window in which the machine is down, open until it comes back up. The walk cuts downtimes out of the calendar's working windows (section 1.3).

## 7 machine capability

- Machine capability lives in `production_order_rules.py` and is mirrored by the frontend's `useMachineCapability`.
- A machine covers a position when its fabrication methods include every method of the position's steps that requires a machine.
- A position whose steps are all manual is queued without a machine or pool, and the walk places each of its orders on its own (section 1).
- An inspection step always forms a position of its own, goes only to a QA machine (`is_qa_machine`) and never to a pool.
- A QA machine never takes fabrication work.
- A pool covers the intersection of the methods of its members that are not archived.

## 8 the nightly baseline

- Once per tenant day the baseline records the dates the scheduler persisted, so the dates of later days can be compared with the plan as the floor saw it that morning (`record_plan_baseline.py`). It never dates anything itself.
- It is recorded from 00:30 tenant time, which leaves the walk after midnight time to date the new day. A job in every worker checks every 15 minutes whether the day still needs its baseline (`PLAN_BASELINE_TICK_SECONDS` in `main.py`).
- The job holds the `PLAN_BASELINE` advisory lock as a try-lock, so one worker records and the others skip. A partial unique index allows one baseline per plan day (`uq_production_plan_baseline_day`), should two ever race.
- A plan is one row of `production_plan_table` with its kind (`baseline`, or `committed` and `amendment` for the commitment of section 13), the engine and its version, the plan day and its status. A baseline is stamped with the constructive engine and `CONSTRUCTIVE_ENGINE_VERSION`. The table's `scheduler_mode` column, the `shadow` plan kind and the shadow columns hold the history of a scheduler comparison that no longer runs; old rows still read, and new rows store the engine's mode.
- Its entries are the open orders whose planned start lies before the end of the committed horizon: the start of the local day after the `commit_horizon_working_days`-th working day from today, today included when it is one. A working day is a day the admin default calendar gives working time, holidays excluded (`plan_baseline.py`). An undated order has no entry.
- Each entry copies the order's number, lot, position sequence, machine, pool, queue sequence, window and duration, so it still reads after the order is deleted, when its references turn empty.
- Every lot with an open order gets one lot row with its target date and its planned finish: the latest planned end of its open orders plus the wait after their position, and a completed order's actual end plus that wait while the wait still runs, as the late checks compute it. The row also copies the lot promise's forecast finish (section 9), which covers the positions the scheduler left undated too.
- The pool member a pool's queue would land on is never persisted, so a baseline records only the order's machine and pool.
- The same job then purges every plan whose plan day lies more than `plan_retention_days` before today, with its rows (`purge_expired_plans.py`). A plan an open order is still committed to stays, and a lot promise committed by a purged plan loses only the reference.
- Both settings live in `admin_planning_settings`, the Planning tab of the admin settings: the committed horizon of 1 to 20 working days (default 5) and the retention of 30 to 3650 days (default 400).

## 9 the lot promise

Every lot that is neither a draft nor terminal carries a promise: a forecast finish over all its positions, measured against its target date as a buffer status (`domain/services/promise.py`). It reads the scheduler's dates and never changes them, so the walk, Auto-Plan and the late checks behave as before. LATE on the exceptions tab still reads only the scheduler's dates.

### 9.1 the forecast finish

- One forward pass per lot in position order. A position ends at the latest of the actual ends of its completed orders and the ends of its open orders, plus the wait after it, and never before the pieces of the position before it are ready. The reason of the later one is kept, and so is the position it came from.
- An open order ends where the scheduler dated it, with the scheduler's placement reason. Where the scheduler left it undated, the pass estimates the end from the order's minutes on its machine's calendar, or on the admin default calendar for a step without a machine and for a machine calendar without working time. The estimate starts at the latest of the predecessor's ready moment, the raw material for a first step, and now.
- A paused order with booked pieces has the pieces left times its minutes per piece, without setup. Without booked pieces it has its estimate less the working minutes of its closed work spans, at least 0, so the forecast does not jump at a pause.
- A position without an order, and the quantity no order covers, is estimated from its steps' setup and minutes per piece.
- An external step is ready on the day of its supplier date, actual delivery or pickup first, or after its lead days from the day the step before it ends, plus the response time.
- The raw material of a first step counts as ready for a rework lot, for a lot whose first step is under way, and when the lot's material that arrived or came from stock covers the step ([domain-rules.md section 6](domain-rules.md#6-source-approval)). Ordered lines that all carry a date count from the latest of them, a passed one as today. Anything else, material not ordered, a line without a date, an unresolvable demand and a lot without a demand, is assumed to arrive after `default_material_lead_days`, and the promise then carries the reason `material_date_assumed` (`promise_material.py`).
- A lot on hold carries the reason `on_hold` whatever its dates, since the walk does not know about holds.
- The estimate ignores machine queues and is therefore optimistic. It grows no scheduling rules of its own; it only fills the gaps the scheduler leaves.
- The forecast is unknown, with no finish, when orders of the lot wait on each other in a cycle (`chain_cycle`), an in-house step has no time estimate at all (`no_time_estimate`), or no calendar has working time for an order (`no_working_time`).

### 9.2 the buffer status

- The target date is the lot's own date, else the earliest date of its demands, else its project's `required_delivery_date_made`.
- `green` finishes at least `buffer_margin_working_days` working days of the admin default calendar before the target date, `yellow` finishes inside that margin and `red` after the target date. An unknown forecast is `unknown` even without a target date, and a known one without a target date is `no_target`.
- A project's promise, "all made parts ready", is the latest forecast finish over its open lots against `required_delivery_date_made`, with the same colours, the deciding lot and how many lots are green. It is unknown when any of its lots is.
- A new colour counts only after it has been computed for `promise_hysteresis_minutes`. The row keeps the colour, since when it holds, and the pending colour. A first status counts at once.
- A completed lot keeps its row, frozen at its last state, so the promise can later be compared with what happened. A lot that is a draft again, canceled, scrapped or deleted loses its row. A project's row is frozen while it has no open lot.

### 9.3 when it is computed

- `RecomputeMachineSchedule` hands its result to the promise service at each exit of a walk that ran: the early one without orders or external work, the one with only external work, and the full walk. It runs inside the `SCHEDULE_RECOMPUTE` lock, after the walk's final commit, in a transaction of its own on the walk's session, so walks and promises stay in one serial order.
- A coalesced or deferred request ran no walk and skips it, since an empty result would wipe every promise.
- It reads the lots again through the scheduler's own chain description and takes from the walk's in-memory result what is not persisted: each order's placement reason and the orders caught in a cycle.
- It has 30 seconds (`PROMISE_TIME_BUDGET_SECONDS`). A failure or an overrun is logged and rolled back and never fails the walk.
- Rows are stamped with the walk's time, and a result older than a stored row is dropped. Only rows whose status, reason, dates or hysteresis state changed are written, so a walk that moves nothing writes nothing and the live lots list is not refreshed for nothing.

### 9.4 signals and the morning digest

- A colour change that held and goes between green, yellow and red stages `LotPromiseChanged` or `ProjectPromiseChanged` through the outbox. A change into or out of `unknown` or `no_target` raises none.
- The notification rule tells every active holder of `write:production_plan` in the app, linked to the project (`production_promise/notifications.py`). Floor staff hold `manage:production_orders`, which does not include it.
- Red lots stand on the exceptions tab next to LATE as `promise_red`, and on the to-do page as a task for the planners whatever their due date.
- The morning digest goes out once a day from `digest_time` tenant time (`send_promise_digest.py`). A job in every worker checks every 5 minutes (`PROMISE_DIGEST_TICK_SECONDS` in `main.py`) under the `PROMISE_DIGEST` advisory lock as a try-lock. The marker that it ran is each recipient's notification row, whose source event id carries the day, so a retry or a second worker adds nothing. The digest is built once a day: a later check finds the row and reads no lot, and a planner added after it went out gets the next one. Planners can delete that row, so the day is also claimed in Redis for 36 hours, and clearing the notifications does not bring the digest back.
- The digest is mailed with the `promise_digest` template only while `digest_mail_enabled` is on and mail is enabled globally, and only to recipients whose notification was new that day.
- The settings live in `admin_planning_settings`, the Planning tab: the safety margin of 0 to 20 working days (default 2), the hold time of 0 to 1440 minutes (default 120), the assumed material lead time of 0 to 365 days (default 10), the digest time (default 06:00) and the digest mail switch (default off).
- The lot reads carry each lot's promise, and `GET /production-promises/projects/{project_id}` gives a project's. Both are web only; the `pat` API carries neither.

## 10 crews and the crew load

People are recorded so the crew load can show whether the crews keep up with the work the walk dated. Nothing here changes the walk, Auto-Plan or the promise.

### 10.1 crews, shifts and people

- A crew (`crew_table`) has members, some of them leads (`crew_member_table`), and the fabrication and inspection methods its members are qualified for (`crew_fabrication_method_table`, `crew_inspection_method_table`). Crews link to methods only, never to machines: a step draws on the crews of its method whether it runs on a machine or not.
- A new member is an active personal account: not the system user, not a service account and not a shared account (`CrewRules.assert_valid_member`). Members the crew already has are not judged again.
- A person who is deactivated later stays a member without any minutes, so reactivating them restores the capacity. The crew stays the one its methods need, so work only they could do waits for people (`no_crew_hours`) instead of running without any.
- A shift (`shift_table`) has working hours per weekday in the shape of a machine calendar (`_calendar_hours.py`, validated by `validate_weekly_hours`). Plant holidays close every shift, unless a person's shift exception opens the day for that person. Shifts are archived, never deleted, and the database refuses to delete a shift a shift exception names.
- A person's planning row (`person_planning_table`, created on the first edit) holds the default shift, an optional daily maximum in minutes and the plannable share, default 70 percent. A person without a row reads as no default shift, no daily maximum and the default share. There is no history of the default shift.
- An absence (`person_absence_table`) is one row per person and day: the whole day, or some minutes of it. Entering a second one on the same day changes the first.
- A shift exception (`person_shift_exception_table`) is one row per person and day: a named shift worked that day instead of the default shift, extra minutes on top of the day's shift, or both. Extra minutes lengthen the interval of the day that ends last. A named shift must have hours on that weekday, since a day off is an absence, and it opens a plant holiday for the person, as a machine's calendar exception opens it for the machine. Extra minutes alone need the default shift to have hours that day and are refused on a plant holiday (`ShiftExceptionWithoutShiftError` for each). An archived shift is not named in a new exception, while an exception that already names it keeps it (`ShiftArchivedError`). Entering a second exception on the same day changes the first. The week action sets one shift on every day of an ISO week on which that shift has hours and the plant is open, and keeps the extra minutes already stored on those days; the other days of the week stay as they are. The rules are checked when an exception is saved, so a later change to a shift's hours or the default shift can leave extra minutes on a day without hours, and they then add nothing.
- A machine's planning row (`machine_planning_table`, read as the defaults until set) holds the tending load (default 100 percent), the default unattended share (default 0), the plannable share (default 90 percent) and the unattended weekly hours. The crew load reads the first two; the plannable share and the unattended hours are read only by the engine's run with people (section 12.3). Unattended hours also run on a weekday without working hours, such as a weekend, but never on a day a calendar exception closes.
- `persons_required` on the fabrication and inspection methods (default 1) is the number of people a step needs at once. It is on the web responses only, not in the `pat` snapshot.
- A lot step's `unattended_share` is the part of its processing that runs without people; empty takes the machine's default. It is web data only and never copied from the made item's process, whose timings belong to the add-in. It changes people's minutes, never the duration.

### 10.2 buckets and people minutes

- A person's bucket on a day is their shift's minutes that day times the plannable share, capped by the daily maximum, less a part-day absence (`domain/services/crew_capacity.py`). A full-day absence, a holiday or no shift that day leaves nothing.
- A person's shift calendar is the default shift's calendar with their shift exceptions as per-date exceptions (`person_shift_calendars` in `crew_load_service.py`), so the bucket and the shift windows the engine draws in read an exception first. A named shift gives its hours on that weekday, also on a plant holiday, and extra minutes lengthen the interval that ends last. Extra minutes count like the shift's own minutes, times the plannable share and within the daily maximum, so a person whose maximum is their usual day gains nothing from them. A person without a default shift works only the days of their exceptions.
- The crew load counts a person's minutes in the row of the shift they work that day: the default shift, or on an exception day the shift it names. It splits the demand by the shifts worked that day, every default shift and the shifts the day's exceptions name; a named shift's windows ignore a plant holiday it opens. A person without a default shift counts in the rows only on their exception days, and stays listed among the people without a default shift.
- A step needs its setup in full, its attended processing (processing minutes times one less the unattended share) times the machine's tending load, and nothing for unattended processing, all of it times `persons_required`. A step without a machine is attended throughout and binds a whole person.
- Processing minutes are the order's quantity times the step's minutes per piece, or its time budget per piece while it has none (`resolve_effective_per_piece_minutes`).

### 10.3 the crew load on the board

- The schedule board (`GET /production-schedule/`) carries `crew_load`, empty while no crew exists (`crew_load_service.py`). It reads the dates of the board's own walk, so it agrees with the machine rows.
- An order's people minutes spread evenly over the working time the walk dated it in, cut to what lies ahead of now. Each piece of that time belongs to the shifts it falls into, shared evenly where shifts overlap, or to no shift at all.
- Each crew gets a row per shift and ISO week of the board's range from today on, with the demand against its members' buckets on that shift, and a total over four weeks from today whatever the range. Demand counts in every crew qualified for its method, and a person in two crews counts in both, so a crew row is an upper bound on both sides. The shop row, all demand against all people once, is exact.
- Demand of a method no crew is qualified for is shown as uncovered, and the people without a default shift are listed.
- While `plan_with_people` is off the per-shift rows are not levelled: without people the engine dates manual work at its earliest start without a shared line, so a near-term overload per shift shows by construction. The four-week totals are what judges whether a crew keeps up.

### 10.4 who may change what

- Reading crews, shifts, people, absences, shift exceptions and the crew load needs a signed-in user only.
- `write:crews` changes everything: crews, their leads and methods, shifts, and every person's default shift, daily maximum, plannable share, absences and shift exceptions.
- `write:crew_capacity` lets a lead of a crew add and remove members who are not leads, and set the default shift, the absences and the shift exceptions of the members of the crews they lead. Naming leads, the methods, the daily maximum and the plannable share stay with `write:crews` (`crew_rules.py`).
- A machine's planning row needs `write:machines`, like the rest of the machine.

## 11 learned estimates

Learning shows how far the estimates are off and what a step is likely to take. It only shows: no learned value feeds the walk, Auto-Plan, the promise or the crew load, and `estimated_duration_minutes` keeps its writers. Planners who trust a learned value type it into the step themselves. The Planning settings switch it between off and show only (`learning_mode`, default show only); samples are recorded in both modes.

### 11.1 samples

- A sample (`learned_estimate_sample_table`) is one completed production order: its key, how long it actually took and every estimate it had. An order covers all steps of its lot position, so the key is the ordered tuple of the position's methods (`f<id>` for a fabrication method, `i<id>` for an inspection method) with the position's expected complexity, the made item and its part number and revision.
- The job `learning-samples` (`SyncLearnedEstimateSamples`, every five minutes under `AdvisoryLockKey.LEARNING_SAMPLES`) samples the completed orders that have no active sample, including those completed before learning existed. It is idempotent: a reversal that sends an order back to work supersedes its sample, and an assessment recorded after the sample supersedes it too, so the next pass samples the order again. Superseded rows are kept, and at most one row per order is active.
- The actual time comes from the operator's assessment when the order has one: the assessed setup, the minutes per piece times the pieces processed, split into attended and unattended by the assessed unattended share. Without one it is the booked work time (`booked_work.py`), clipped to the machine's working and unattended hours, or for manual work to the operator's default shift and to the default calendar without one, and for manual work shared evenly with the operator's other manual orders running at the same moment. Booked time gives a total only, so setup is learned from assessments alone.
- The estimates are snapshotted because a lot step stays editable until its lot ends: the PDM estimate of the made item's processes, the Glados estimate where the lot steps differ from PDM, the budget share where every step has one, and the planner's duration where the order's duration differs from what its steps compute. An inspection step without any estimate is left out, as the estimate source of an order leaves it out.
- An order cut back to the pieces it had processed, one without pieces and one without minutes keep their sample with an exclusion and are never learned from. Deleting the order only empties its reference; the order number stays.

### 11.2 what is learned

- Learned values are computed from the samples on each read (`estimate_learning.py`); nothing is cached.
- For each estimate source the correction is the ratio of the summed actual minutes to the summed estimate. The source "none" counts pieces, so its factor is plain minutes per piece. Each sample loses half its weight per half-life (`learning_half_life_days`, default 182).
- The factor comes from the finest level with at least `learning_min_samples` samples (default 3): the method tuple with the expected complexity, the tuple alone, any of its methods, the whole shop. Inspection orders learn only from inspection orders. Below that on every level nothing is learned and the estimate stays as it is.
- A repeat item, one whose part number has samples of its own with the same method tuple and of the same kind (inspection or fabrication), fades from the calibrated factor to its own history: with n weighted samples of its own and the anchor weight k (`learning_anchor_weight`, default 2) its factor is (n times its own plus k times the calibrated one) over (n plus k). Where no level is calibrated, the estimate itself stands in with the factor 1, so one order of its own moves the estimate only part of the way. The source without an estimate has nothing to stand in and uses its own history alone, once that reaches `learning_min_samples`. A sample of another revision whose PDM estimate moved by more than `learning_revision_threshold` percent (default 25) counts a quarter.
- The learned values are rounded on the server, minutes to two decimals and ratios to four, so the float noise of the weighted sums never tips a displayed value the wrong way.
- An order is predicted for every source it has, and the one with the smallest relative spread wins, ties going to PDM, Glados, planner, budget, none in that order. The prediction names the source, the level, the factor and the samples behind it.

### 11.3 where it shows

- `GET /learned-estimates/lots/{lot_id}`, `/orders/{order_id}` and `/made-items/{made_item_id}` give the learned value next to the estimate on the lot's positions, the order and the made item's process groups; a made item's group is predicted for one piece. While learning is off they return the mode alone.
- `GET /learned-estimates/report` feeds the KPI tab: the accuracy of each source over the fabrication samples, how often the planner's expected complexity matched the operator's, and the inspection minutes per inspection method. The existing estimate accuracy panel stays unchanged.
- The expected complexity is set per lot position (`PUT /production-lots/{lot_id}/positions/{position_id}/expected-complexity`) under the lot's structure rule, `write:lots` at a status that allows a structure edit. Reading any of it needs a signed-in user.

### 11.4 time against sold

- `GET /learned-estimates/projects/{project_id}` sets the actual minutes of the project's sampled orders against what was sold: fabrication against `production_time_budget`, inspection against `qa_time_budget`. It counts completed orders only and does not depend on the learning mode.
- `qa_time_budget` is entered by hand on the project and is only compared. It is never apportioned to steps, so the walk and Auto-Plan keep dating an inspection step without an estimate at 0 minutes. It is on the web response only; the project response in the `pat` snapshot is unchanged.

## 12 the constructive engine

The constructive engine (`domain/services/scheduling/engine/`) dates the schedule: the recompute, the board and Auto-Plan's draft.

### 12.1 the shared rules

- The rules one order is placed with live in `walk_rules.py`: `place_on_queue` with the running window, the kept window and the earliest start, and the conflict helpers. `schedule_result.py` holds the result of a dating run (`ScheduleWalkResult`), the conflict flags of an order (`compute_order_conflicts`), the earliest-start explanation and `advance_machine_queue`, which Auto-Plan's trial placement uses.
- The engine places every order through these rules, so an order is dated alike from the same readiness wherever it is placed.

### 12.2 repair mode

- The engine's input is an `EngineSnapshot`: the queues, calendars, pool members and orders without a machine (`ScheduleWalkInputs`), the moment the run treats as now, and the engine's own planning inputs (`EnginePlanning`, `engine/planning.py`).
- The planning inputs hold per order its lot's priority and its steps' setup and processing minutes, the machines' planning rows (tending load, default unattended share, plannable share, unattended hours), and the crews, people, shifts and absences as the crew load reads them (`engine_planning.py`, `people_capacities` and `crew_definition` in `crew_load_service.py`). A step's minutes are whole minutes scaled by the largest remainder so the order's steps add up to its stored `estimated_duration_minutes`. The crews, people and absences stay empty while no crew exists. `CONSTRUCTIVE_ENGINE_VERSION`, stamped on every baseline as `engine_version`, is `"4"` since kept windows are obstacles that other orders fill around.
- `repair_schedule` keeps every machine's sequence and dates the snapshot in one pass in dependency order, through one ready queue across every machine and the manual work: an order waits for the order before it on its machine and, unless it is paused, running or keeps its window, for every order of its lot's earlier open positions. With those placed, `refresh_predecessor_readiness` gives it the final readiness of its predecessors.
- A paused, running or kept order has the same dates whatever its machine's cursor, so its position settles from those dates before anything is placed; it gets its flags from the final readiness at the end. The windows these orders keep, a pool order's on the member it goes to, are the obstacles every other order on the machine is placed around.
- Wait cycles are found with `chain_cycles.py` first and their orders come back undated and flagged `chain_cycle` (section 2).
- The ready queue holds each machine's next order and every manual order whose waits are placed, and hands out kept windows first, then committed orders, then the rest, each by the earliest start, then the lot's priority (critical, high, normal, low), the target date and the order id. Without people its order changes no date, since each machine keeps its own sequence and cursor; with people it is the order in which people's minutes are drawn (section 12.3).
- Pool orders are placed only while the ready queue is empty, so a member's dedicated orders go first wherever they are ready, and the pools merge by earliest finish. A pool hands over its first ready order in its sequence rather than strictly its head. No wait can then block the run: where an order waits, through its chain, on a pool order, the engine places the pool order first against the members' current cursors and the waiting order follows. `EngineDeadlockError` remains only as the guard of a broken invariant.
- A run stops with `EngineTimeBudgetError` once it takes longer than `engine_time_budget_seconds` (Planning settings, default 10). A failed run never dates anything: the last persisted dates stay (section 12.5).

### 12.3 people in the engine

- `repair_schedule_with_people` dates the snapshot as `repair_schedule` does, with the same ready queue and its same key, but places every queued order with steps in the planning inputs by its phases (`engine/people.py`, `engine/people_run.py`) and returns the result together with a `PeopleRecord` of every order's phases and draws. `repair_schedule` is the run without people.
- An order's steps become phases in step order: the setup, the attended processing (processing times one less the unattended share, the step's own or else the machine's default) and the unattended processing. Each phase takes its minutes divided by the machine's plannable share, so a machine at 90 percent stretches its orders by a ninth. Work without a machine has no unattended part, no margin and binds whole people.
- A phase that needs people runs only in its machine's working time, or the plant calendar for manual work, while enough qualified people are on shift with minutes left in their bucket of that day (section 10.2, `bucket_minutes`, rounded down to whole minutes). The setup draws its minutes in full from each of its `persons_required` people, the attended processing draws them times the machine's tending load, and unattended processing draws nothing and runs in the machine's working time together with its unattended hours. People are drawn in a fixed order: the qualified person in the fewest crews first, ties by user id. A step that needs two people draws from two distinct people at every moment. When a person's bucket runs out the next qualified person on shift takes over.
- A bucket is minutes per day, not a place at a machine: a person may draw for two phases at the same moment as long as their day holds the minutes.
- Where too few people have minutes, the phase waits for the next time they do, and its machine waits with it, since the repair mode keeps every sequence; the order is marked as having waited. A wait that stretches the order into a kept window starts it again after that window. A phase that finds no minutes of its people over 60 of its machine's working days in a row leaves its order undated with the flag `no_crew_hours`. A window longer than a day, up to that of a machine that never pauses, counts day by day; a shift over midnight is one day. A step whose method no crew is qualified for draws nothing and runs as it would without people, and so does an order without steps.
- A kept window (running or pinned) is not placed but accounted before anything else draws: its phases are laid over its working time in step order, scaled to fill it, a running order's without its setup, and for the part from now on the people on shift give what their buckets hold. What they lack is the window's overload and flags it `crew_overload`; no bucket goes below zero. Both flags are values of `ScheduleConflictReason` and reach the board's conflicts.

### 12.4 validator and score

- `validate_schedule` checks any result against the hard rules: every order once on its own queue, whole windows, no window for a paused order, no overlap on a machine without the overlap flag, and for an order the scheduler moves no start in the past, before its not-before day or its predecessors' readiness, and a window that is exactly the working time its duration takes from its start.
- Given the record of a run with people, an order placed by its phases is checked phase by phase instead (`engine/people_rules.py`): its phases fill its window in step order without overlap, an unattended phase or one that draws nobody is the working time its minutes take on its calendar, and a phase that draws people lies inside its machine's working time and the shift of everyone working it, adds up to its minutes, and is worked by enough distinct qualified people. Across all orders, kept windows included, nobody draws more on a day than their bucket.
- `score_schedule` counts the orders past their target date, the days by which lots finish late, the undated orders and the overlapping windows; lower is better. The terms are fixed until planners pick presets. Once a crew exists, `score_people` adds the people terms from a run's record: the minutes beyond what the people on shift have, the orders that need them, the orders that waited for people and the orders left undated with `no_crew_hours`. `compare_schedules` lines two results up by order: how many orders moved, how far their starts shifted and how many lots finish earlier or later. The validator and the score observe the engine in tests and are the base for choosing between plans later; nothing in the app calls them before persisting.

### 12.5 dating the shop

- The engine dates the recompute (`RecomputeMachineSchedule`), and through it the event worker, the tick and a confirmed Auto-Plan draft, and the board, and with it the capacity tab and the MCP `schedule` tool. The shared code is `engine_dating.py`: the snapshot of the inputs, the run within a time budget enforced through `should_stop` in the worker thread, and the engine's typed errors turned into an `EngineFailure`.
- The engine dates with people (`repair_schedule_with_people`) while the planning setting `plan_with_people` is on (default) and a crew exists, and without people (`repair_schedule`) otherwise.
- The recompute reads the engine's planning inputs on every run, under its lock and inside its read transaction. Its two early exits, no open orders and only external work, stay as they are.
- When the engine fails or runs out of its time budget in the recompute, nothing is written: the last dates, forecasts and promises stay. The recompute puts back the stale mark it took, does not record the generation as processed, so a coalesced request cannot clear the mark, logs a warning with the failure's kind and orders, and raises `EngineDatingFailedError`. The event worker and the tick catch it, since a retry would fail the same way while holding the lock, and send the ops alert mail (`NotifyScheduleError`, at most once per six hours). A write's `recompute_schedule_after_commit` logs it. A deadlock or a broken invariant fails every later run alike until the data or the code changes.
- The board dates with the engine on every read, within a budget of its own, the planning setting's but at most 3 seconds (`BOARD_ENGINE_BUDGET_SECONDS`). When the engine fails there, the board shows the dates the last successful recompute stored, with the conflicts their stored state shows (`stored_dates`), and the response says so (`engine_failed`). The capacity view shows a message beside the stale message. On the stored dates a pool order has no trial member and no order has a start reason.
- Known gaps while Auto-Plan's trial placement still follows the queue rules: its trial placements ignore people and only the dating of its draft uses the engine (section 12.6), so its re-dated and kept-day lists compare the trial's expectations with the engine's dates. The start explanation and the promise read a start that people held back as the queue, the crew load counts the dated steps rather than the engine's draws, and the capacity grid counts unattended hours outside the working windows as not booked.

### 12.6 Auto-Plan's draft

- Every Auto-Plan run ends in a draft, written only once a planner confirms it.
- The run places its candidates by priority, then the position due dates, then their creation, keeping the orders of one lot in position order (`sort_candidates`). A candidate goes to the machine or pool where it finishes earliest (`resolve_best_machine`, `resolve_best_pool`).
- The plan is matched against the queues as they are after the placement (`settle`), and the engine dates the result without writing anything (`RecomputeMachineSchedule.date_scenario`). The draft answers the placements with the engine's dates and conflicts, the orders the engine moved to another day, and the lot and project promises that would change (`RefreshPromises.preview`). A promise's before is its stored status, which the hysteresis holds, and its after the status computed from the draft's dates. A promise is listed when its status or the tenant day of its forecast finish changes, not a finish that moves by minutes.
- When the engine cannot date the draft, no draft is kept and the run fails with 409 `AutoPlanDraftUndatedError`.
- The draft lives in Redis under `glados:autoplan:draft:{user_id}` for 60 minutes (`DRAFT_TTL_SECONDS`), one per user, so a new run replaces the last one. It holds the `QueuePlan` and the response time it was dated with, as JSON (`AutoPlanDraftRecord`). Closing the dialog keeps it until it expires.
- `POST /production-schedule/auto-plan/drafts/{draft_id}/confirm` writes it with `QueuePlanWriter`. When any queue of the draft changed since the run read it, nothing is written, the draft is dropped and the answer is 409 `AutoPlanDraftStaleError`; the dialog then starts a new run with the same options and shows its draft. Otherwise the closing recompute dates the schedule (section 3) and the answer says how many placements were written. The confirm needs `write:production_plan` besides `write:production_orders`.
- The draft also lists the committed orders it touches: `broken_commitments` when it moves one to another machine or pool, or to another day than its committed one where it was not on that day already, and `shifted_commitments` for one it brings back to its committed day. Only the day is committed, so a move within the same day on the same resource is listed in neither. A confirmed draft commits its placements as section 13.3 says.
- A draft stored before a change of its shape reads as gone, so its confirm answers as for an expired draft and its discard simply drops it.
- `DELETE /production-schedule/auto-plan/drafts/{draft_id}` drops the draft. A draft that expired, was replaced or belongs to someone else answers 404 `AutoPlanDraftNotFoundError` on confirm and nothing on discard.
- Auto-Plan runs only as the streamed run (`POST /production-schedule/auto-plan/stream`); no MCP tool runs it.

## 13 the commitment

A planner commits the floor's next working days, so the floor works from a fixed sequence while the forecast keeps moving. The rules are in `domain/services/commitment_rules.py`, the writes in `application/services/commitments.py`.

### 13.1 what is committed

- An order is committed while `committed_plan_id` is set. It names the plan of kind `committed` or `amendment` that recorded the order's machine or pool, its queue sequence and the forecast it had, and `committed_day` is the tenant day the floor was told.
- A pool order commits to its pool, since the floor picks the machine when it starts. An order without either commits to the manual work.
- The order's times are not committed: they follow the forecast, so a committed order shows when it will really run and the plan entry shows what was told.
- A lot promise is committed by copying its forecast finish into `committed_finish` with the committing plan; `first_committed_finish` keeps the first one.
- A completed or canceled order loses its commitment with the status (`stored.py`).
- The committed horizon is `commit_horizon_working_days` working days of the default calendar, holidays excluded, as the nightly baseline counts it (section 8).
- Only the orders of released lots are committed (section 14): `to_commit` and Auto-Plan's confirm skip the rest.
- The engine draws people's minutes for committed orders before provisional ones (section 12.2), and the planned window stays the only manual lock.

### 13.2 extending and uncommitting

- `POST /production-schedule/commitments/extend` commits every open, provisional, dated order whose forecast start lies before the horizon ends, for its forecast day, and records every committed order again under the same new plan, so the plan holds the whole committed week. A committed order keeps its day unless `redate` is set, which gives every committed order its forecast day without moving anything.
- It commits the promise of every open lot that has none yet, reads the dates the last recompute stored and requests a recompute after its commit.
- `DELETE /production-orders/{id}/commitment` makes one order provisional again; its plan keeps the record.
- Both need `write:production_plan`.

### 13.3 Auto-Plan and manual edits

- Auto-Plan leaves committed orders where they are unless `replan_committed` is set (section 4.2).
- A confirmed draft whose recompute succeeded commits every written placement that starts inside the horizon for its new day, uncommits a re-planned committed order that moved beyond it, and commits the promises of their lots anew.
- Manual edits amend only committed orders, under a plan of kind `amendment`: a reorder amends the orders that changed place and a reassign the moved order, both keeping the committed day, and a window a planner sets commits the order for the window's day. A provisional order stays provisional. A drop on the planning board on a day commits the order for that day, provisional or not (section 13.6).
- Each queue entry of a draft carries the order's commitment, so a commit or uncommit by another planner makes the draft stale.

### 13.4 where it stands

- `GET /production-schedule/commitments` answers per machine, pool and the manual work with open orders: the latest committed day of its open orders, the day of its newest commit (an extension or a confirmed Auto-Plan draft; an amendment rolls nothing forward and does not count), whether it is stale, and how many orders an extension would commit. It also lists the committed orders whose forecast day is not their committed day, the ones "re-date" would change.
- A resource with orders to commit is stale while it has no commit yet or once its newest commit is `commit_stale_working_days` working days old (Planning settings, default 2); one with nothing to commit is not stale for its age. A resource is stale too when every committed day of its open orders lies before today.
- `dispatch_tolerance` (Planning settings, default 3) is how many of a machine's first dispatch list entries the floor may start in sequence. The overview carries it, and `commit_stale_working_days` as `stale_after_working_days`, since the floor and the planning board cannot read the admin settings.

### 13.5 where the floor sees it

- The machine page's dispatch list shows every queued order of the machine numbered in the order the floor works it: the orders of released lots first, then by planned start, then queue sequence, the undated orders last. Around a pinned window, where other orders fill the time before it, the two orders differ; without pins they agree. The queue board lists every column the same way (`compareByPlannedStart`). An order past the first `dispatch_tolerance` entries offers Start Out Of Sequence, which asks for a confirmation and then starts as usual; starting is never blocked. The pool backlog below keeps the overdue and today rule.
- A committed order shows its committed day on the queue card, the production orders list, the order's page and the infoscreen order cards (`committed_day` on the order and on the feed's order and QA rows). The infoscreen cards name the day as text and never mark it late. Everywhere else the mark follows the order's `committed_day_late` (section 13.7).

### 13.6 the planning board

- The planning board on the Planning tab reads the schedule board and the overview: one lane per machine, each pool with its floating orders above its members, the manual work, crew over-hours per week and the open external steps.
- A block shows the order's project, its part and its total time (`estimated_duration_minutes`, setup included) with its machine, for a floating order the member it likely runs on. Committed blocks are green and provisional ones grey, a queued block that misses its committed day is orange, a block whose delivery is late carries a clock mark, an overdue one carries a red bar and a crew over its hours is purple. The committed band names the last committed day and the horizon, a line marks the end of the horizon, and the legend names the newest commit.
- A planner drags a queued block onto a day of a machine or the manual lane, or onto a pool's lane, or picks the target in Move To. `PUT /production-orders/{id}/placement` saves it (`place_production_order.py`) and needs `write:production_orders`, `manage:production_orders` and `write:production_plan`.
- A drop is binding, since the planner may know a deadline Glados does not. On a machine or the manual lane the order moves there, its window starts on the day's first working moment, or now for today, it is pinned and it is committed for that day as an amendment. A drop on a day releases the order's lot if it was not released yet (section 14.3), and the toast says so; Undo keeps the release. On a pool's lane it is unpinned, its machine and window are cleared and a committed order keeps its committed day, so the walk picks the member and the day again.
- A day that has passed or has no working time left, a machine without the capability and machine work on the manual lane are refused, and only a queued order moves.
- An order joining another queue goes to its end, unless the request names a `queue_sequence` no live order of that queue holds (`next_queue_sequence` with `preferred`).
- The board shows a move at once and reads itself again once the server answers; a refusal puts the block back. The toast's Undo puts the order back on its lane and back to its day, pin and commitment, and asks for its old `queue_sequence`, so it gets its place back unless another order took it meanwhile. A drop on a pool's lane takes no place along, because it hands the order back to the scheduler.
- Show Stale keeps only the lanes of the stale resources (section 13.4). Highlight marks the orders that match every picked project, customer, lot, item, priority and conflict and fades the others; the customer matches by the name the lot's project carries.

### 13.7 late orders

An order can be late in two ways. The server decides both, and every view reads the fields of the order (`delivery_late`, `committed_day_late`, `delivery_target_date`, `delivery_days_late`) instead of comparing dates itself.

- **Delivery late** (`is_delivery_late` in `domain/services/order_lateness.py`): the order is queued, running or paused, its lot has a target date, and the lot's promise is red or that date is before the local today. It marks every open order of the lot, also a first step that is itself on time. A lot without a promise row is not late until the next walk gives it one.
- A date that has passed marks the orders at once. Before that the mark follows the promise's status, so it appears and clears only after the hold time and the walk that follows it (section 9.2). `delivery_days_late` counts from the later of today and the forecast, and is empty while a held red has a forecast back in time.
- **Committed day late** (`is_committed_day_late` in `domain/services/commitment_rules.py`): the order is committed and still queued, and its day has passed or its forecast start falls on a later local day. Starting the order, or committing it again, clears it.
- `production_order_repository.py` filters (`late_kinds`) and sorts (`order_by=late`) by the same rules in SQL. A planned start is compared with the first instant after each committed day, one pair per day in use, because the database does not know the tenant's days. `test_late_filters_agree_with_the_marks_row_by_row` keeps the SQL and the functions equal, so change both together.
- The late sort puts delivery late orders first, by target date, then the committed day late ones, then the rest by planned start.
- The planning board dates its orders itself, so it judges the committed day by its own start and not by the stored one.
- Three other marks answer other questions: the conflict `past_target_date` (this order's own pieces against the lot's date, section 1.1), **Overdue** on the queue board and the dashboard (work planned before today) and the red bar on the planning board (work that should have ended before today).

## 14 the release of lots

A lot is released to the floor once everything it needs is in place. Release decides which lots the engine plans first and which orders are committed; it never blocks a start, which the material gate of the START intent already guards. The rules are in `domain/services/lot_release.py`, the writes in `application/services/lot_release.py`.

### 14.1 when a lot is released

- A lot is released while `released_at` is set; `released_by_id` names the planner, and is empty for a release the schedule made. A release is never taken back, also not by uncommitting.
- A lot is ready for release (`ready_for_release`) when the material of its first step is in the house, or dated on or before the last day of the committed horizon (`resolve_material_readiness`, section 9.1, and `CommitHorizon.last_day`). The horizon and not the lot's forecast start is the yardstick, since the engine never starts a first step before its material day, so every dated lot would pass against its own forecast. An assumed date is no date, so a lot without a linked demand or without a delivery date on its order lines is not ready, while a rework lot is. A ready lot holds its place in the queue for at most one horizon, since its material arrives inside it.
- `release_mode` (Planning settings, default `automatic`) decides what releases a lot by itself. Each schedule recompute stamps the open lots it releases before it builds the walk inputs (`release_due_lots`): with `off` every open lot, with `automatic` every ready lot, and in every mode a lot whose work has started. With `manual` only a planner releases, and the release dialog shows the same readiness.
- The migration that added release stamped every lot that was open then, so an upgrade keeps every order in its place and every committed order on a released lot. Release applies to the lots created afterwards.
- An automatic release writes no lot event and no changelog entry.

### 14.2 what release changes

- The engine plans the orders of unreleased lots behind the released ones in every machine and pool queue, a running order first and `queue_sequence` still deciding inside each part (`engine/repair.py`, `chain_cycles.py`). So an order waiting for dated material no longer holds the orders behind it.
- Committing skips unreleased lots' orders: the extension, Auto-Plan's confirm and its re-plan (section 13).
- The board, the queue card, the dispatch list and the infoscreen mark the orders of unreleased lots as not released and list them behind the rest (`lot_released` on the order and the board order, `released` on the infoscreen cards). The lot page shows the lot as not released and, once it is, when and by whom.

### 14.3 releasing by hand

- `GET /production-schedule/releases` lists the open unreleased lots that have open orders, with the material state and day, the forecast start and whether the lot is ready (section 14.1). There is no crew or machine load check, since with people planning an overload already shows as a later forecast.
- `POST /production-schedule/releases` with `lot_ids` releases them and answers how many lots it released. A lot that is not ready is released all the same, and the dialog warns about it. It needs `write:production_plan`.
- A release by hand stamps the lot and records a `lot_released` event; it commits nothing. The recompute after it plans the lot's orders in their place, and the next extension commits those inside the horizon at that forecast, as for a lot the release mode released. The recompute runs in the background by default, so the release cannot wait for the forecast it would commit. The commitment overview counts the released lot's orders inside the horizon among the orders an extension would commit (section 13).
- The lot page's Release Lot and the board's Release Lots dialog use it; a drop on a day of the planning board releases the order's lot too (section 13.6).

## 15 the expected setup

- A planner or the floor enters the setup they expect for a queued order's run with `PUT /production-orders/{id}/expected-setup` (`set_expected_setup.py`): `expected_setup_minutes` from 0 to 1440, or null to clear it. It needs `write:production_orders`, on a pinned order `manage:production_orders`, and only a queued order takes it.
- It records `expected_setup_predecessor_order_id`, the order before it on its machine by queue place at that moment.
- The planning duration is the order's estimated duration with its steps' setup replaced by the expected setup, and never less than it (`planning_duration_minutes`). The engine puts the expected setup on the order's first step and none on the others.
- Once another order stands before it, the order is flagged `setup_assessed_for_other_predecessor`, a soft conflict: the expected setup still counts, and the flag asks to check it again.
- The queue card's menu, which the dispatch list shares, and the order dialog open it.

