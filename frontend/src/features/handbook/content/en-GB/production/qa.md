---
title: QA Inspections
summary: How to find the inspections in the production orders, start one, attach evidence and record its result.
sourceRefs:
  - frontend/src/features/production/orders/views/ProductionOrderDetailView.vue
  - frontend/src/features/production/orders/components/detail/OrderDetailControls.vue
  - backend/src/modules/fulfillment/adapters/outbound/persistence/repositories/production_order_repository.py
lastVerified: 2026-12-30
---

An inspection is a position of a lot like any other, with a production order of its own. The order is queued as soon as the lot is created. With **Require QA Inspection** on under System Settings, Production, every new lot whose route does not end with an inspection gets one added.

## Finding inspections {#list}

**Inspections Only** in the views bar of the [Production Orders](/handbook/production/orders#views) list keeps the inspection orders. Add **Hide Not Ready** to see only those that can start now. The **Evidence** column shows the files uploaded for each order, and a click on one opens it. It needs **Record QA Inspections**.

## The inspection's page {#task}

An inspection order opens the [page every production order has](/handbook/production/orders#order), with a few things added. The right side starts with the inspection method, its instructions and whether it needs evidence, and the evidence files stand below the results. Only people with **Record QA Inspections** see the evidence.

**Start**, or **Resume** for a paused order, starts the inspection. It needs **Write Production Orders** and **Record QA Inspections**, and waits until the step before it has finished pieces. **Record Result** opens the completion dialog with **Accepted** and **Rejected**, explained in [Recording Completions](/handbook/production/completions#rejects). When the result covers the last pieces and completes the order, the [Manufacturing Assessment](/handbook/production/manufacturing-assessment) opens, as it does on the queue board. **Add Document** takes photos or files straight into the evidence, and **Inspection Report** prints the lot's report. Without the permissions these buttons show disabled, with a tooltip that names the permission they need.

## Evidence {#evidence}

When the inspection method requires evidence, the result can only be recorded after a measurement report is uploaded. The order's page shows this as a warning. Upload the report in the evidence panel, or photograph it with **Add Document** on a tablet or phone. Once a result is booked, the last report stays: upload the right one first, then delete the wrong one. The lot's history lists every report that was deleted.

## Examples

A lot of 12 shafts has finished turning. Its inspection order shows **Ready**. Open it, click **Start**, measure the shafts and record 12 **Accepted** with **Record Result**.

An inspection warns about missing evidence. Open it, upload the measurement report in the evidence panel, and **Record Result** can save the result.

You want to see last week's inspections. Turn on **Inspections Only** and **Show Completed**, and filter **Planned End** by the week.
