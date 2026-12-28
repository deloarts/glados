---
title: Expected Setup
summary: How to enter the setup you expect for one production order, what it replaces in the plan, and what to do when the order ahead of it changes.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_order/set_expected_setup.py
  - backend/src/modules/fulfillment/domain/services/expected_setup.py
  - frontend/src/features/production/components/ExpectedSetupDialog.vue
lastVerified: 2026-12-23
---

The setup time of a production order comes from the steps of its lot, estimated once for the part. On the floor the real setup often depends on what ran before: a mill that just made the same family of parts needs a few minutes, one that ran something else needs an hour. **Expected Setup** lets you enter the setup you expect for this one run, and the plan counts it instead of the estimate.

## Where to set it {#where}

Open **More actions** on the order's row or card under [Production Orders](/handbook/production/orders) and pick **Expected Setup**, or press **Expected Setup** in the production order dialog. Enter the minutes under **Setup**, between 0 and 1440, and save. The order dialog then shows the value under **Expected Setup**.

Only a queued order takes an expected setup, because a running order has already been set up. It needs **Write Production Orders**, and **Manage Production Orders** when the order is pinned. A menu entry or button whose permission you lack shows disabled and names the permission.

## What it changes {#effect}

The order's planned duration becomes its estimated time with your setup in place of the estimated one, and it is never shorter than your setup. The scheduler plans with that duration from the next run on, so the orders behind it on the machine move earlier or later. The estimate on the lot's steps stays as it was, and other orders of the same part keep using it.

**Clear** in the dialog removes your value, and the estimated setup counts again.

## When the order ahead changes {#predecessor}

Glados remembers which order stood ahead of this one on the machine when you entered the value, because the setup depends on it. When a reorder, a move or a split puts another order ahead, the card shows **Setup assessed after another order**. Your value still counts. Check whether it still fits the new order ahead, and enter a new value or clear it.

## Examples {#examples}

Two lots of the same bracket follow each other on the mill. The estimate says 45 minutes of setup, but the fixture stays clamped. The planner enters 10 minutes for the second order, and the orders behind it move up.

A planner clears the expected setup of an order that is now planned on another machine, so the estimated 45 minutes count again.

The order ahead of one with an expected setup is moved to another day. The card shows **Setup assessed after another order**, and the planner checks the value against the order that now runs first.
