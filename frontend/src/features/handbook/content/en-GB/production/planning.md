---
title: Planning
summary: How to read the planning board on the Planning tab, what committed and provisional mean, how to move an order by dragging it, and how to extend the commitment or start Auto-Plan from it.
sourceRefs:
  - frontend/src/features/production/planning/views/ProductionPlanningView.vue
  - frontend/src/features/production/planning/utils/planningBoardLanes.ts
  - frontend/src/features/production/planning/composables/useBoardPlacement.ts
  - backend/src/modules/fulfillment/application/use_cases/production_order/place_production_order.py
  - backend/src/modules/fulfillment/application/use_cases/production_schedule/get_schedule_board.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_commitment_overview.py
lastVerified: 2026-12-22
---

The **Planning** tab under Production shows the working days of the next four weeks as a board, with one lane per machine and every queued, running and paused order as a block on the days it is planned. It answers what the floor has been told, what is still a forecast and where the shop is short of people. The board updates by itself when an order, a lot or a machine changes. You change the plan here by dragging a block, through Auto-Plan or by extending the commitment.

## Committed and provisional {#committed}

The bar above the days shows how far the plan is committed and how long the horizon is. The floor works from the committed days in a fixed sequence, so a committed block is green. Later days are a forecast that moves with every change, so a provisional block is grey, and only each lot's promise is committed there. A line marks where the committed days end, and the legend below the board says when the last commit was made.

An orange block is forecast past the day it was committed for. The floor still has the committed day, so check whether the order can catch up or whether its lot's promise is at risk.

A block with a red bar on its left is overdue: it should have ended before today and is still open. It sits on the first day of the board, and hovering it shows the day it should have ended.

## Reading the lanes {#lanes}

Each block shows the project, the part and the total time of the order with the machine it will run on. A pin in its corner means a person fixed its day. Machines come first. A machine pool has a lane of its own for the orders that no machine has taken yet, and its member machines follow below it. A pool block names the machine it will likely run on, or says that any member can take it. **No Assignment** collects the manual work and the orders without a machine or pool. **Crews Over Their Hours** shows, per week, each crew that needs more hours of people than its members have, and **External Work** shows the supplier steps of open lots from the day they were ordered to the expected delivery.

Click a block to open its production order. Click the name of a machine, pool or **No Assignment** to see all its orders in a dialog.

Scroll sideways to see later days; the lane names and the days stay in place. In the views bar, **Date Range** shows other days, further ahead or back, and **Lanes** switches single lanes off and on. This browser remembers the lanes you switched off. **Show Stale** keeps only the machines, pools and manual work that need a new commitment, and its number counts them. **Highlight** marks the orders of a project, customer, lot, item, priority or conflict and fades the others; with several picks an order has to match all of them. **Clear** shows every lane, the next four weeks and no highlight again.

## Moving an order {#move}

Drag a queued block onto another day or another machine to move it there. The days you can drop on show a dashed outline while you drag. A drop is binding, because you may know a deadline Glados does not: the order is pinned on that day, so the scheduler never moves it, and it is committed for the day, so the floor is told at once. Drop a block on a pool's own lane to give it back to the scheduler, which picks the machine and the day again. A committed order keeps its committed day then.

The block moves at once while Glados checks the move. A machine that cannot make the part, a day without working time left and machine work on **No Assignment** are refused, and the block goes back. The message after a move offers **Undo** for a few seconds. It puts the order back where it was, with its old place in the queue unless another order took that place meanwhile.

You can also click a lane's name and pick **Move To** on a row. Moving needs **Write Production Orders**, **Manage Production Orders** and **Plan Production**. Without them you cannot drag, and **Move To** shows disabled with a tooltip.

## Extending the commitment {#extend}

**Extend Commitment** commits every open order that starts within the horizon for its forecast day, together with the promises of their lots. It needs **Plan Production**, and shows disabled with a tooltip when you lack it. **Auto-Plan** rearranges the queues as described on [Auto-Plan](/handbook/production/auto-plan) and needs **Write Production Orders**. Both buttons sit in the controls bar of this tab.

## Examples {#examples}

On Monday the bar above the days says committed through Friday. Extend Commitment adds next Monday's and Tuesday's orders, and their blocks turn green.

A lathe's block is orange. The order before it ran long, so its forecast moved past the committed day. Moving it up the lathe's queue on the Queue Board can pull it back.

A customer calls with a hard deadline for Thursday. Dragging the order onto Thursday on the mill pins and commits it there, and the scheduler plans the other orders of the mill around it.

The crews lane shows the assembly crew over by six hours in the coming week. Shifting manual work to the following week, or adding a shift, removes the block.
