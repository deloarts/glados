---
title: Production Orders
summary: How the Production Orders tab lists every production order or lays them out on a board, and how you find, start, pause, split and merge them.
sourceRefs:
  - frontend/src/features/production/orders/views/ProductionOrdersView.vue
  - frontend/src/features/production/orders/components/ProductionOrdersTable.vue
  - frontend/src/features/production/orders/components/ProductionOrdersViewsBar.vue
  - frontend/src/features/production/orders/composables/useProductionOrderRowMenu.ts
  - frontend/src/features/production/orders/utils/productionOrderCellWarnings.ts
  - frontend/src/features/production/orders/views/ProductionOrderDetailView.vue
  - frontend/src/features/production/orders/components/detail/OrderDetailControls.vue
  - frontend/src/features/production/queue/components/ProductionQueueBoard.vue
  - frontend/src/features/production/queue/components/ProductionOrderCard.vue
  - frontend/src/features/production/queue/components/ProductionOrderPauseDialog.vue
  - backend/src/modules/fulfillment/adapters/outbound/persistence/repositories/production_order_repository.py
  - backend/src/modules/fulfillment/application/use_cases/production_order/split_production_order.py
  - backend/src/modules/fulfillment/application/use_cases/production_order/merge_production_orders.py
  - backend/src/modules/fulfillment/domain/value_objects/pause_cause.py
  - frontend/src/features/production/costs/components/OrderCostPanel.vue
lastVerified: 2027-01-02
---

The **Production Orders** tab under Production shows every production order, either as a list or as a board with one column per machine. The list is where the tab opens, **Board** switches to the board and **Back to List** returns, and this browser remembers the mode you picked last. Both update by themselves when someone changes an order.

## Reading the list {#list}

Each row is one order. **Order** shows the order number, a pin when the order is pinned, and below it the lot and the position. **State** says whether a queued order is **Ready** to start, and **Not Ready** lists the reasons when you point at it. An order being worked on shows **Running**, a paused one **Paused**. **Status** shows the order's status, and pointing at **Paused** tells you since when and why. **Delivery Late** means that the order's lot will miss its target date. Every open order of that lot carries it, also a first step that is itself on time, and pointing at it names the date and the days. The calendar mark beside **Planned Start** names the day the floor was told, and turns red when the order will not start on that day. **Pcs** counts the finished pieces against the quantity, with the lost pieces below: scrapped, in rework, or rejected while neither is decided.

A cell turns orange when something about it needs attention, for example **Estimated** when the time comes from the project budget, or **Planned End** when a running order is past it. **Planned End** also shows the date the lot is due. The last columns hold files: **Documents** the files of the item, and **Evidence** the files uploaded for the order, which only people with **Record QA Inspections** see. Click a row to open the order's page. The lot, the item and the source material open their own dialogs, and the project, the machine and the purchase order their pages.

## The order's page {#order}

The page shows everything about one order. The left side holds the part with its lot, project, quantity, due date and source material, then its 3D model and drawing when they are on file. The right side holds the work with its machine, planned and real times, steps and notes, followed by the results recorded so far, the pauses and the measured times. Warnings and the reason the order cannot start stand in **Work**.

The bar at the top carries the same actions as the board's card: **Start** or **Resume**, **Pause**, **Complete**, **Pin to Top**, **Print Label**, **Print Docket** and the rest under **More**. An inspection order offers **Record Result** in place of **Complete**, see [QA Inspections](/handbook/production/qa#task).

With **Read Costs** the page also shows **Costs**: the time, the machine and the labour for setup, attended and unattended work, and the hourly rates they were charged with. An open order shows **Expected Costs** instead, worked out from its planned time and the rates of today. When something is missing, such as an hourly rate, the panel says what. See [Hourly rates](/handbook/resources/machines#hourly-rates).

## Finding orders {#views}

The list starts with the open orders. Those with a late delivery come first, by target date, then those that miss their committed day. **Show Completed** and **Show Canceled** add the finished orders, **Delivery Late** and **Committed Day Late** each keep the orders late in that way, both together keep either, and **Hide Not Ready** hides the waiting orders that cannot start yet. **Inspections Only** keeps the inspection orders. **Group by** and **Sort by** in the views bar group and order the rows, for example by machine, project or week.

The search box in the views bar finds an order by its order number, its lot number, its project number, or the part number or name of its item.

Every column has a filter in the filter row. **Order**, **Project**, **Item** and **Source Material** search each of their lines separately, **Pcs** and **Estimated** take a minimum and a maximum, and the planned dates take a range.

## Actions on a row {#actions}

Right click a row for every action the board's card offers: open the order, the lot or the item, start, pause or complete it, pin it, print its label or docket, and the entries under **More actions**. An action the order cannot take right now shows disabled with the reason. **Show Actions** in the views bar adds a column with the same buttons.

## The board {#board}

The board lists the cards by machine. You need it to drag orders between machines and to pick orders to merge.

## Columns and days {#columns}

**Manual Work** holds steps that need no machine and **Inspection** the QA steps, followed by the pools and machines in alphabetical order. **In Process** lists the running orders, and the waiting ones follow by planned start day. The date range starts as today through Sunday and spans up to 31 days. Work planned before it sits under **Overdue**, which is another question than the two late marks, and work planned after it stays off the board. **Show Completed** adds the orders finished in the last seven days, **Hide Not-Ready** hides the waiting orders that cannot start, and **Horizontal** and **Vertical** set the layout. The late marks on the cards never change the order of work. Click a machine name to open its [machine page](/handbook/production/machines).

## Moving and pinning {#pin}

Drag a card by its handle to reorder the queue, or onto another column in the same day, as long as that machine or pool covers its fabrication methods. Dragging needs **Write Production Orders** and is not offered on a phone. **Pin to Top** fixes an order in place: its dates stay, and Auto-Plan leaves it alone unless **Allow overwriting user-planned dates** is on. Pinning needs **Manage Production Orders**, and so does moving, splitting or merging a pinned order. The floor starts, pauses and books a pinned order like any other.

## Starting and resuming {#start}

**Start** begins a queued order and **Resume** continues a paused one, normally at once. The **Start Production Order** dialog only opens when a shared shop-floor account has to pick the **Operator** or an order on a pool has to pick its **Machine**. When Start is disabled, its tooltip says why, for example that the lot is on hold.

## Pausing {#pause}

**Pause** interrupts a running order. **Cause** and **Reason** are both optional, and a shared account also picks the **Operator**. **Cause** offers **Waiting for Material**, **Waiting for Tool or Fixture**, **Waiting for Drawing or Program**, **Waiting for QA**, **Machine Fault**, **Pulled to Other Work** and **End of Shift**. An order that paused because its lot went on hold resumes with the lot. A pause without a cause counts in the **Booking Quality** panel of the [KPIs](/handbook/production/kpi#booking-quality) tab.

## Splitting {#split}

**Split**, under **More actions**, divides a queued order of more than one piece into two or more parts of whole pieces. **Save** waits until the parts add up to the order's quantity, and every part gets its own setup time and joins the end of the same queue.

## Merging {#merge}

**Merge** on the board joins queued orders of the same lot position on the same machine and pool. The order furthest ahead keeps the total, the others are canceled, and the duration counts one setup again. A merge cannot be undone. **Expected Setup**, under **More actions**, replaces the estimated setup of a queued order, see [Expected setup](/handbook/production/expected-setup).

## Completing and canceling {#assessment}

**Complete** opens the dialog from [Recording Completions](/handbook/production/completions), and a finished order then asks for the [Manufacturing Assessment](/handbook/production/manufacturing-assessment). **Cancel** asks you to confirm. You can cancel an order you created, and someone else's needs **Manage Production Orders**. An inspection step also needs **Record QA Inspections**. A button whose permission you lack shows disabled with a tooltip that names it.

## Examples {#examples}

A planner opens the list in the morning. The orders with a late delivery sit at the top, the most urgent target date first, and one shows **Not Ready** because its material has not arrived, so the planner moves on to the next.

An order of 40 pieces waits on a pool. The operator right clicks it, picks **Start**, chooses the free machine, and the order moves to that machine.

A planner splits an order of 25 pieces into 13 and 12 and drags the second part to another machine on the board.
