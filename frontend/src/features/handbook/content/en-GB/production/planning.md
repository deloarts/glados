---
title: Planning
summary: How to read the planning board on the Planning tab, what committed and provisional mean, which date counts for whom, and how to extend the commitment or start Auto-Plan from it.
sourceRefs:
  - frontend/src/features/production/planning/views/ProductionPlanningView.vue
  - frontend/src/features/production/planning/utils/planningBoardLanes.ts
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/get_schedule_board.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_commitment_overview.py
lastVerified: 2026-12-23
---

The **Planning** tab under Production shows the working days of the next four weeks as a board, with one lane per machine and every queued, running and paused order as a block on the days it is planned. You change the plan here by [moving a block](/handbook/production/planning-moves), through Auto-Plan or by extending the commitment.

## Committed and provisional {#committed}

The band above the days reads **Committed through** with the last committed day. The floor works from the committed days in a fixed sequence, so a committed block is green. Later days are a forecast that moves with every change, so a provisional block is grey with a dashed edge, and only the lot promises are committed there. The legend below the board says when the last commit was made.

An orange block has not started and will miss the day it was committed for. The floor still has the committed day, so check whether the order can catch up or whether its lot's promise is at risk. A clock on a block says that its lot will miss the target date, and pointing at the block names the date. A block with a red bar on its left is overdue: it should have ended before today, sits on the first day of the board, and its tooltip names that day.

## Reading the lanes {#lanes}

Each block shows the project, the part and the total time of the order. A pin in its corner means a person fixed its day, and **Not released** means its lot is not yet [released to the floor](/handbook/production/lot-release), so it is planned behind the released work. A machine pool has a lane for the orders no machine has taken yet, with its member machines below it. **No Assignment** collects the manual work and the orders without a machine or pool. **Crews Over Their Hours** shows each crew that needs more hours in a week than its people have, and **External Work** shows the supplier steps of open lots.

Click a block to open its production order, or the name of a lane to see all its orders in a dialog. In the views bar, **Date Range** shows other days and **Lanes** switches lanes off and on, which this browser remembers. **Show Stale** keeps only the lanes that need a new commitment. **Highlight** marks the orders of a project, customer, lot, item, priority or conflict and fades the others. **Clear** undoes all of it.

## Extending the commitment {#extend}

**Extend Commitment** commits every open order that starts within the horizon for its forecast day, together with the promises of their lots. It needs **Plan Production**, and shows disabled with a tooltip when you lack it. **Auto-Plan** rearranges the queues as described on [Auto-Plan](/handbook/production/auto-plan) and needs **Write Production Orders**.

## Which date counts {#dates}

Each date of an order has its reader. The planned window is the scheduler's forecast, which planners read and which moves with every change. The committed day is what the floor was told, and it stays until the next commit. The promise says whether a lot is ready by its target date, which is what the office tells the customer, see [Promise](/handbook/production/promise). The baseline is the plan as it stood each morning, kept for later comparison, see [Planning settings](/handbook/production/planning-settings#baseline).

## Examples {#examples}

On Monday the band above the days says committed through Friday. Extend Commitment adds next Monday's and Tuesday's orders, and their blocks turn green.

A lathe's block is orange. The order before it ran long, so its forecast moved past the committed day. Moving it up the queue can pull it back.

The crews lane shows the assembly crew over by six hours in the coming week. Shifting manual work to the following week, or adding a shift, removes the block.
