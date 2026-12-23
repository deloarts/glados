---
title: Moving Orders on the Board
summary: How to move a production order on the planning board by dragging it or with Move To, what a drop on a day or on a pool lane does, and how Undo works.
sourceRefs:
  - frontend/src/features/production/planning/composables/useBoardPlacement.ts
  - frontend/src/features/production/planning/components/MoveOrderDialog.vue
  - backend/src/modules/fulfillment/application/use_cases/production_order/place_production_order.py
lastVerified: 2026-12-23
---

On the [planning board](/handbook/production/planning) you can move a queued order to another day or another machine. A move is a decision you make because you know something Glados does not, such as a deadline a customer just called in, so it is binding: the order stays where you put it until you move it again.

## Dragging a block {#drag}

Drag a queued block onto another day or another machine. The days you can drop on show a dashed outline while you drag. A drop on a day pins the order there, so the scheduler never moves it, and commits it for that day, so the floor is told at once. The scheduler then plans the other orders of that machine around it.

Drop a block on a pool's own lane to give it back to the scheduler, which picks the machine and the day again. The order joins the end of the pool's queue. A committed order keeps its committed day then.

A drop on a day also releases the order's lot when it was not yet [released to the floor](/handbook/production/lot-release), and the message after the move says so.

## What is refused {#refused}

The block moves at once while Glados checks the move. A machine that cannot make the part, a day without working time left and machine work dropped on **No Assignment** are refused, and the block goes back with a message that says why. Only queued orders can be dragged. When someone else changed the order a moment before, the move is refused too and the board loads the current state.

## Undo {#undo}

The message after a move offers **Undo** for a few seconds. It puts the order back where it was, with its old place in the queue unless another order took that place meanwhile. Undo also brings back whether the order was pinned and committed before. A release the drop made stays, since a release is never taken back.

## Move To {#move-to}

Instead of dragging, click a lane's name, find the order in the dialog and pick **Move To**. Choose the **Lane** and, for a machine, the **Day**, then press **Move**. A pool shows as an option of its own and gives the order back to the scheduler, as a drop on the pool lane does.

## Permissions {#permissions}

Moving needs **Write Production Orders**, **Manage Production Orders** and **Plan Production**. Without them you cannot drag, and **Move To** shows disabled with a tooltip that names the missing permission.

## Examples {#examples}

A customer calls with a hard deadline for Thursday. Dragging the order onto Thursday on the mill pins and commits it there, and the mill's other orders are planned around it.

A planner drags an order onto a lathe that cannot turn the part's diameter. The block jumps back and the message names the reason.

An order sits on a mill that has a downtime next week. Dropping it on the pool lane gives it back to the scheduler, which picks the machine and the day again.

A planner drops an order on the wrong day and presses **Undo** in the message. The order returns to its old day and place in the queue.
