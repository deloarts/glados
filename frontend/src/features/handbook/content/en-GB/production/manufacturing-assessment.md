---
title: Manufacturing Assessment
summary: When the Manufacturing Assessment asks how a finished production order really went, what you enter, where it shows afterwards and what happens after a reversal.
sourceRefs:
  - frontend/src/features/production/queue/components/ManufacturingAssessmentDialog.vue
  - frontend/src/features/production/lots/components/lot-detail/LotProductionOrderRecord.vue
  - frontend/src/features/production/lots/utils/timeComparison.ts
  - frontend/src/features/production/orders/views/ProductionOrderDetailView.vue
  - backend/src/modules/fulfillment/application/use_cases/production_order/record_manufacturing_assessment.py
  - backend/src/modules/fulfillment/domain/services/manufacturing_assessment_rules.py
lastVerified: 2026-12-11
---

The **Manufacturing Assessment** asks the person who finished a production order how long it really took. The estimates on a lot come from the drawing and the method, and the assessment records what the workshop actually needed, so later estimates can be compared with it and improved.

## When it is asked for {#when}

The dialog opens by itself when a completion finishes the order, so the order is **Completed**. That happens after **Complete** on the queue board or on a machine's page, and after **Record Result** on a QA task when the result covers the last pieces. A completion that leaves pieces open does not ask, and neither does a completion recorded from the lot page. Saving the assessment needs **Write Production Orders**, the same permission recording the completion needs, and a pinned order also needs **Manage Production Orders**. Buttons whose permission you lack show disabled with a tooltip.

## What you enter {#fields}

**Actual Minutes per Piece** is required and takes up to two decimals, so 3.25 means three minutes and fifteen seconds. **Actual Setup Minutes** is optional and takes whole minutes. **Ran Without People (%)** is optional too: it is the share of the processing that ran with nobody at the machine, as you saw it, from 0 to 100. **Complexity** starts at **Normal**, and you can pick **Low** or **Very Complex**, whose tooltips describe each level. **Note** takes anything worth knowing next time. **Save Assessment** becomes available as soon as the minutes per piece are filled in.

## Skipping {#skip}

**Skip** closes the dialog and records nothing. The dialog has no other way to close, and there is no later place to fill it in, so a skipped order stays without an assessment. It then appears as **No Assessment** in the **Booking Quality** panel of the [KPIs](/handbook/production/kpi#booking-quality) tab.

## Where it shows {#measured-actuals}

On the lot page, the record card of the order gets a **Measured Actuals** block. It compares **Estimated** and **Actual** for **Setup**, **Per piece** and **Total**, and **Diff** shows how far the actual time was above or below the estimate. The actual total is the setup plus the order's quantity times the minutes per piece. Below the table you see **Complexity**, **Assessed by** with the time and your **Note**. The order's own dialog shows the same values.

## After a reversal {#reversal}

An order keeps one assessment. When a completion of an assessed order is reversed, see [Correcting a completion](/handbook/production/production-order-lifecycle#reverse), the order runs again. The next completion that finishes it asks for the assessment again, and the new one replaces the earlier one. The earlier assessment stays on record, but the lot page shows only the new one. If you skip at that point, the earlier assessment keeps standing.

## Examples {#examples}

**A normal final completion.** An operator records the last pieces of an order of 20 on the queue board. The dialog opens, and she enters 3.25 minutes per piece and 15 setup minutes. **Measured Actuals** shows an actual total of 80 minutes.

**A correction after a reversal.** A planner reverses the last booking of 5 pieces on the same order because they were booked a day too early. The operator records the 5 pieces again the next day, the dialog opens again, and he enters 3.5 minutes per piece and 15 setup minutes. The lot page now shows the new values with an actual total of 85 minutes.

**Skipping.** An operator finishes an order at the end of the shift and presses **Skip**. The order shows under **No Assessment** in **Booking Quality** for that period.
