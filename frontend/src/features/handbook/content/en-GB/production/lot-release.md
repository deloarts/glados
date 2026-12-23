---
title: Releasing Lots
summary: What it means to release a lot to the floor, how the Lot Release setting decides who releases, and how to release lots on the planning board or on the lot page.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/lot_release.py
  - backend/src/modules/fulfillment/application/services/lot_release.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/release_lots.py
  - backend/src/modules/fulfillment/application/use_cases/production_commitment/get_release_candidates.py
  - frontend/src/features/production/planning/components/ReleaseLotsDialog.vue
lastVerified: 2026-12-23
---

Releasing a lot clears it for the floor. A released lot's orders are planned ahead of the lots still waiting, and only released lots are committed when you extend the commitment. An unreleased lot is still planned, behind the released work, so its forecast stays visible. Release never blocks work: an operator can start an order of an unreleased lot.

## Automatic, Manual or Off {#mode}

**Lot Release** on the Planning tab of the system settings decides who releases. **Automatic** is the default. It releases a lot once it is ready, which means its material is in the house or due by the end of the committed horizon. Glados checks this every time it plans again, so a lot is released soon after its material arrives or gets a date. **Manual** leaves every release to a planner. **Off** counts every lot as released, which is how the shop worked before release existed.

## Releasing lots on the board {#board}

**Release Lots** in the controls bar of the Planning tab lists the open lots that are not released yet. **Material** says whether the lot's material is **In the house**, **Due** with its date, or has **No date**. **Forecast Start** is when its first order is forecast to start, and **Ready** says whether the lot would be released automatically. Tick the lots and press **Release Selected**. A warning names the ticked lots that are not ready, because their material may not be there in time, but you can release them anyway.

A release only marks the lot. Its orders move ahead of the waiting lots at once, and **Extend Commitment** commits those inside the horizon.

## Releasing one lot {#lot}

An open lot that is not released shows **Release Lot** in the controls bar of its page. The record of the lot shows **Released** with the date, and says whether it happened automatically or names the person who released it.

## Spotting an unreleased lot {#marks}

An unreleased lot carries the tag **Not released** in its header, on its blocks on the planning board, on its queue cards, in a machine's dispatch list and on the infoscreen, where its orders are listed last. Dropping one of its orders on a day of the [planning board](/handbook/production/planning-moves) releases the lot as well.

## Permissions {#permissions}

Releasing needs **Plan Production**. Without it, **Release Lots** and **Release Lot** show disabled with a tooltip that names the permission.

## Examples {#examples}

The bar stock for a lot arrives on Tuesday and its delivery is booked. With **Automatic**, the next planning run releases the lot, and the next **Extend Commitment** commits its orders.

A customer pushes for an urgent part whose material has no date yet. The planner releases the lot in **Release Lots** despite the warning, so its orders move ahead of the waiting lots.

A shop that does not want release at all sets **Lot Release** to **Off**. Every lot counts as released, and planning works as before.
