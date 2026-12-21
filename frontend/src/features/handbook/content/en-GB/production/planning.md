---
title: Planning
summary: How to read the planning board on the Planning tab, what committed and provisional mean, and how to extend the commitment or start Auto-Plan from it.
sourceRefs:
  - frontend/src/features/production/planning/views/ProductionPlanningView.vue
  - frontend/src/features/production/planning/utils/planningBoardLanes.ts
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/get_schedule_board.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_commitment_overview.py
lastVerified: 2026-12-21
---

The **Planning** tab under Production shows the working days of the next four weeks as a board, with one lane per machine and every queued, running and paused order as a block on the days it is planned. It answers what the floor has been told, what is still a forecast and where the shop is short of people. The board updates by itself when an order, a lot or a machine changes. You do not drag blocks here; the plan is changed on the [Queue Board](/handbook/production/queue), through Auto-Plan or by extending the commitment.

## Committed and provisional {#committed}

The bar above the days shows how far the plan is committed. The floor works from the committed days in a fixed sequence, so a committed block is solid. Later days are a forecast that moves with every change, so a provisional block is pale with a dashed border, and only each lot's promise is committed there. A line marks where the committed days end.

A block with a red outline is forecast past the day it was committed for. The floor still has the committed day, so check whether the order can catch up or whether its lot's promise is at risk.

A block with a red bar on its left is overdue: it should have ended before today and is still open. It sits on the first day of the board, and hovering it shows the day it should have ended.

The info bar shows **Committed through** with the date and the length of the horizon in working days, and when the last commit was made. A red tag counts the resources whose commitment is running out, and hovering it names them.

## Reading the lanes {#lanes}

Machines come first. A machine pool has a lane of its own for the orders that no machine has taken yet, and its member machines follow below it. A pool block names the machine it will likely run on, or says that any member can take it. **No Assignment** collects the manual work and the orders without a machine or pool. **Crews Over Their Hours** shows, per week, each crew that needs more hours of people than its members have, and **External Work** shows the supplier steps of open lots from the day they were ordered to the expected delivery.

Click a block to open its production order. Click the name of a machine, pool or **No Assignment** to see all its orders in a dialog.

Scroll sideways to see later days; the lane names and the days stay in place. In the views bar, **Date Range** shows other days, further ahead or back, and **Lanes** switches single lanes off and on. This browser remembers the lanes you switched off. **Clear** shows every lane and the next four weeks again.

## Extending the commitment {#extend}

**Extend Commitment** commits every open order that starts within the horizon for its forecast day, together with the promises of their lots. It needs **Plan Production**, and shows disabled with a tooltip when you lack it. **Auto-Plan** rearranges the queues as described on [Auto-Plan](/handbook/production/auto-plan) and needs **Write Production Orders**. Both buttons sit in the controls bar of this tab.

## Examples {#examples}

On Monday the info bar says committed through Friday. Extend Commitment adds next Monday's and Tuesday's orders, and their blocks turn solid.

A lathe's block has a red outline. The order before it ran long, so its forecast moved past the committed day. Moving it up the lathe's queue on the Queue Board can pull it back.

The crews lane shows the assembly crew over by six hours in the coming week. Shifting manual work to the following week, or adding a shift, removes the block.
