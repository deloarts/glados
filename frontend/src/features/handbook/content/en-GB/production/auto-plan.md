---
title: How Auto-Plan works
summary: How to run Auto-Plan, how to review its draft, what the planning level changes and in which order it places orders.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/auto_plan.py
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/auto_plan_review.py
  - backend/src/modules/fulfillment/domain/services/scheduling/candidate_ordering.py
  - frontend/src/features/production/components/AutoPlanDialog.vue
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/_redated.py
lastVerified: 2026-12-15
---

Auto-Plan rebuilds the machine queues in one run. It takes the queued orders it may move in one fixed order and places each one on a machine or pool, around the orders it must leave alone. The rules it follows are on [How Auto-Plan places orders](/handbook/production/auto-plan-rules) and [When an order can start](/handbook/production/auto-plan-timing).

<Message severity="info" :closable="false">
Every run ends in a draft. Nothing changes until you review the draft and confirm it.
</Message>

## Running it {#run}

You open Auto-Plan with the **Auto-Plan** button on the Lots tab or the Capacity tab. The button needs **Write Production Orders** and shows disabled with a tooltip without it. In the dialog you pick the **Planning level**, and you untick any machine under **Machines to include** that the run should leave alone. **Allow assigning machines** is off by default, so an order only moves within the machine it already has. **Allow overwriting user-planned dates** is off by default, so pinned orders stay where they are. **Exclude today's planned items** is on by default, so today's queue on the shop floor is not reshuffled. **Response time for planned start (days)** is filled in from the admin setting, and a change here applies to this run only. It is added after a supplier's delivery and after the raw material arrives, not after a step done in house.

Only one run can be in progress at a time. While someone else's run is going, the dialog shows who started it and when, and **Run Auto-Plan** stays disabled until that run has finished. If you close the dialog during your own run, the run continues in the background, and the button shows a spinning icon until it ends.

## Reviewing the draft {#result}

When the run is done, the dialog shows its draft. Nothing is written yet, and the draft expires after one hour. Each person has one draft at a time. **Confirm Draft** writes the draft and plans all dates again, and it needs **Write Production Orders** and **Plan Production**. **Discard Draft** throws the draft away and changes nothing. When someone changed a queue in the meantime, confirming writes nothing, Auto-Plan plans again on the current queues, and the dialog shows the new draft to review.

The result table lists every order the draft moves, with its machine or pool and its window **Before** and **After**, and any conflict it now has. Below the table two counts name the orders left alone on purpose: pinned or running orders, and orders already planned for today.

Orders the run could not place are listed separately with a reason. **Waiting on material** means the raw material has neither arrived nor been ordered with a delivery date. **No eligible machine** and **No eligible pool** mean nothing in the run can do the work. **No pool member in scope** means a capable pool exists but none of its machines was ticked. **Machine down** means a capable machine exists but has an open downtime, so the run left it out. **Changed while planning** means someone changed that queue during the run, so run Auto-Plan again to place the order.

**Re-dated by This Draft** lists the orders the run did not place but whose day changes once the draft is written, such as a manual step that can start today or a step after a late delivery. Each row shows **Before** and **After**, the **Shift** in days and the **Reason** the date has now. **All**, **Earlier** and **Later** filter the list, a click on a row opens the order, and a line below counts the orders that keep their day.

**Promises** lists the lots and projects whose promise the draft changes, with the **Target date** and the promise **Now** and **With the draft**. A **Turns** tag marks a promise whose status changes.

## Planning level {#planning-level}

The planning level decides how far the run goes with an order that is not on a machine yet.

**Pools** is preselected. The run never picks a machine, and an order already on a machine stays where it is. The run may move a pool order to another capable pool and gives an order without a machine or pool a pool. The shop floor picks the machine later, when the order is started.

**Machines** treats an order already on a machine as **Allow assigning machines** says, and places a pool order on the member of its own pool that finishes it soonest, behind the work already queued there. An order with neither machine nor pool gets a machine only when **Allow assigning machines** is on.

## In which order {#ordering}

Auto-Plan considers the orders in one fixed order. More urgent orders come first. Among orders of the same urgency, the one whose step is due earlier comes first, where a step is due when the next step of its lot has to start, counted back from the lot's target date. Creation order breaks every remaining tie, and the steps of one lot always keep their order. Where the run may choose a machine, each order goes to the machine or pool member that finishes it first, behind everything placed before it. The same data with the same options always gives the same draft. The details are on [How Auto-Plan places orders](/handbook/production/auto-plan-rules).
