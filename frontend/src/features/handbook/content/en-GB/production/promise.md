---
title: Promise
summary: What the promise of a lot and a project tells you, where it shows, when a colour counts and who hears about a change.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/promise.py
  - backend/src/modules/fulfillment/application/services/promise_service.py
  - backend/src/modules/fulfillment/application/services/promise_material.py
  - backend/src/modules/fulfillment/application/use_cases/production_promise/notifications.py
  - backend/src/modules/fulfillment/application/use_cases/production_promise/send_promise_digest.py
  - frontend/src/shared/promise/PromiseStatusTag.vue
  - frontend/src/features/workspace/components/ProjectOverviewTab.vue
lastVerified: 2026-12-30
---

Every open lot carries a promise: a forecast of when the pieces of its last step are ready, measured against its target date. It builds on the scheduler's dates, estimates what they leave open and follows every change to the plan. It only reads the plan and never moves an order.

## What the colours mean {#statuses}

The target date is the lot's own date under **Required Delivery**, else the earliest date of its demands, else its project's **Required Delivery Date (Made Items)**. **Safe** finishes at least the safety margin of working days before the target date, **Tight** finishes inside that margin, and **At Risk** finishes after the target date. **Unknown** means a step has no basis for a forecast. A supplier step nobody has ordered yet counts from today at the earliest, so once its turn has come, its date moves on by a day each day until it is ordered. **No Target** means no target date exists.

## Where you see it {#where}

The tag sits under the date in the **Required Delivery** column of the lots list, beside the status on the lot page and in the lot dialog's header. The state tags next to it, such as **On track** or **Late**, read only the planned dates and can differ from the promise. The promise tag's tooltip says what set the date and may add **The forecast rests on estimates.** or **The forecast rests on an assumed material date.**

A completed lot keeps its promise as it stood, and the tooltip says **Kept as it stood when the lot completed.**

## When a colour counts {#hold-time}

A new colour counts only after it has held for the hold time, two hours by default. Until then the tag keeps the old colour and the tooltip says, for example, **Turns At Risk once that holds.** A forecast that swings back in time changes nothing. The open orders of a lot **At Risk** show **Delivery Late**, which appears and clears with the colour, so after the same wait.

## All Made Parts Ready {#project}

The project's **Overview** shows **All Made Parts Ready**. The latest forecast of its open lots decides, **Set by lot** names that lot, and a note such as **3 of 5 lots green** counts the lots on track. It is measured against the project's **Required Delivery Date (Made Items)**.

## Promise red and Late {#late}

The **Exceptions** tab lists a lot whose promise is late as **Promise red**, next to **Late**. **Late** reads only the scheduler's dates and the lot's own or demand date. The promise also estimates undated work and raw material and falls back to the project date. **Promise red** waits for the hold time, and **Since** says when the lot turned red.

## Who hears about it {#signals}

Everyone with **Plan Production** gets a notification in the app, never by mail, when a promise changes between **Safe**, **Tight** and **At Risk**. It says so when the forecast rests on estimates or an assumed material date. The **Todo** page lists every lot whose promise is late as a blocker. A morning digest lists the late, tight and unknown lots.

The margin, the hold time, the assumed material lead time and the morning digest are set under Settings, **Planning**, see [Planning Settings](/handbook/production/planning-settings).

## Examples {#examples}

**Inside the margin.** The margin is 3 working days and the target is Friday 22 January. The forecast ends on Wednesday 20 January, two working days early, so the promise is **Tight**.

**An assumed material date.** A lot's raw material is not ordered yet. The promise assumes it arrives after the default lead time of 10 days and says **The forecast rests on an assumed material date.**

**Promise red but not Late.** A lot's second step has no production order yet. The scheduler's dates end in time, so there is no **Late**, but the estimate for that step ends after the target.
