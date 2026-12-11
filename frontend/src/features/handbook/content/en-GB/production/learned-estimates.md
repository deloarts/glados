---
title: Learned Estimates
summary: What the Learned value next to an estimate means, how to read its reason line, which orders it learns from and what the Expected Complexity of a lot position adds.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/estimate_learning.py
  - backend/src/modules/fulfillment/domain/services/learning_samples.py
  - backend/src/modules/fulfillment/application/use_cases/learning/sync_learned_estimate_samples.py
  - backend/src/modules/fulfillment/application/use_cases/learning/learned_estimates.py
  - backend/src/modules/fulfillment/application/use_cases/production_lot/position_complexity.py
  - frontend/src/features/production/learning/components/LearnedEstimateValue.vue
  - frontend/src/features/production/lots/components/lot-detail/LotPositionLearning.vue
lastVerified: 2026-12-11
---

Glados compares the actual time of every completed production order with its estimates and learns from the difference. The result shows as **Learned**: on the lot page under the steps of each in-house position, in the production order dialog under **Estimated**, and as **Learned Per Piece** in a made item's **Processes**. Nothing is planned with it, so the steps, Auto-Plan and the promise keep the estimate. To use a learned value, type it into the step.

## Reading the learned value {#reason}

After the value comes a reason line such as "PDM × 1.20 · 5 orders · same methods". The first part names the corrected estimate: **PDM**, **Glados estimate** where a planner changed the steps, **Budget share** from the project's time budget, **Planner duration** where someone typed the order's duration, or **Actual minutes** where there is no estimate. × 1.20 means the work took a fifth longer than that estimate. For **Actual minutes** it reads as minutes per piece. Then come the orders behind it. Of several estimates, Glados shows the steadiest.

## How far the learning reached {#levels}

The last part names the level, finest first. **this part** blends in earlier orders of the same part with the same steps. **same methods and complexity** takes orders with the same method sequence and **Expected Complexity**, **same methods** leaves out the complexity, **a shared method** takes every order sharing at least one method, and **whole shop** takes all orders. Inspection orders learn only from inspection orders.

A level counts once it has as many orders as **Minimum Samples**, three by default, and older orders gradually weigh less. When no level has enough, the line reads **Not enough samples yet** and the estimate stays as it is.

## Which orders count {#samples}

Every five minutes Glados picks up the completed production orders, older ones too. The actual time is the operator's assessment, or else the booked time within working hours. A reversed completion takes the order out again. Canceled orders never count, and an order cut short or without pieces or minutes is never learned from. Orders are recorded even while learning is off.

## Expected Complexity {#complexity}

**Expected Complexity** is optional and sits under the steps of an in-house position on the lot's **Execution** tab. Pick **Low**, **Normal** or **Very Complex** when a part is easier or harder than usual, and learning compares it with orders of the same complexity. [KPIs](/handbook/production/kpi#learned-estimates) shows how often your choice matched the operator's. It needs **Write Production Lots** and a lot that is neither completed nor canceled, otherwise the field shows disabled with a tooltip.

## Settings {#settings}

**Learned Estimates** under Settings, **Planning** switches between **Off** and **Show Only**, and four fields tune the weighting, see [Planning Settings](/handbook/production/planning-settings).

## Examples {#examples}

**A normal position.** A position of 25 pieces has 30 minutes setup and 4 minutes per piece from PDM, 2 h 10 min in total. Five similar orders took 20 percent longer. The position shows **Learned** 2 h 36 min with "PDM × 1.20 · 5 orders · same methods and complexity", while the steps keep 2 h 10 min.

**Too early to tell.** Only two inspection orders are completed, so an inspection position shows **Not enough samples yet** and keeps its estimate.

**A repeat part.** No level has enough orders yet. A part made a few days ago took 60 percent longer than its PDM estimate. Its new lot shows "PDM × 1.20 · 1 order · this part". With the default **Anchor Weight (orders)** of 2, the estimate counts like two orders, so the value moves a third of the way.
