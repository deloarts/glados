---
title: Lots
summary: How to create, find and edit production lots on the Lots tab, and what the lot page shows and lets you do.
sourceRefs:
  - frontend/src/features/production/lots/views/ProductionLotsListView.vue
  - frontend/src/features/production/lots/components/LotsControls.vue
  - frontend/src/features/production/lots/components/LotsViewsBar.vue
  - frontend/src/features/production/lots/views/LotDetailView.vue
  - frontend/src/features/production/lots/components/lot-detail/LotDetailRecordGrid.vue
  - backend/src/modules/fulfillment/application/use_cases/production_lot/create_lot.py
  - frontend/src/shared/promise/PromiseStatusTag.vue
  - frontend/src/features/production/lots/components/LotStepList.vue
  - frontend/src/features/production/lots/components/lot-detail/LotPositionLearning.vue
  - frontend/src/features/production/lots/components/lot-detail/LotRecordCosts.vue
lastVerified: 2027-01-02
---

A lot makes one made item in a set quantity for one project, along a route of positions. The **Lots** tab under Production lists every lot. A click opens a lot in a dialog, and **Open Lot** in its header opens the lot's own page.

## Creating and editing lots {#create}

**New Lot** asks for the **Made Item**, the **Project** and the **Quantity**. **Priority**, **Note** and **Required Delivery Date** are optional, and a date set here wins over the one taken from a demand. The lot copies the item's route and material source. Without a material source the lot is still created, but its first in-house step waits for one, see [Material Source](/handbook/production/material-source).

**Edit** opens a panel for the lots you select. It sets **Priority** and **Required Delivery** for all of them, or moves one step: pick the **Step to reschedule** and give a **Planned Start**. Lots without that step are skipped. Both buttons need **Write Production Lots** and show disabled with a tooltip without it.

The four Manage buttons open a panel beside the table, explained in [Manage Orders](/handbook/production/manage-orders), [Manage Quotes](/handbook/production/manage-quotes), [Manage Production](/handbook/production/manage-production) and [Material Source](/handbook/production/material-source). A Manage button shows disabled with a tooltip naming the permission you lack.

## Finding lots {#views}

**Timeline** shows the lots as bars over time. **Column Mode**, the default, gives each step of a lot its own row, **Simple Mode** puts all steps into one cell, and **Widescreen Mode** gives each step its own columns. Grouping by status, priority or project switches to Widescreen Mode. **Hide Completed**, **Hide Canceled**, **Needs Assignment** and **Needs Approval** narrow the list. **In Work** keeps the lots that are planned at least in part and not yet finished, the lots whose pieces are on the shop floor right now. **Smart Filter** is on by default and, while a Manage panel is open, shows only lots with something left to do there. On a narrow screen the modes and these filters fold into two buttons, and **Filters** counts the ones that are on.

In the filter row, the item and source columns search their two lines separately, and quantity, setup and per piece take a minimum and a maximum.

## The lot page {#lot}

The top bar shows the lot number, its status and tags such as **Waiting on raw material**, **Awaiting QA** or **Late**. The tabs on the right are **Execution** with positions, production orders and completions, **Source & Demand** with the raw material, its demand and receipts, **Piece Balance** with where every piece went, **Project** and **Audit Trail**.

The buttons above print the docket, the label, the scrap tag or the inspection report, and offer **Manage**, **Put on Hold**, **Resume**, **Scrap Pieces**, **Complete Lot** and **Cancel Lot**, explained in [Lot Lifecycle](/handbook/production/lot-lifecycle). **Manage** needs **Write Production Lots** and opens the material source, the steps, the position grouping and the position panels. Ending a lot also needs **Manage Production Lots**, and **Scrap Pieces** needs **Write Production Orders**. A button shows disabled with a tooltip naming the permission you lack.

With **Read Costs** there is also a **Costs** tab. **So Far** sums up the raw material, the external work, the machines and the labour, and **Still Expected** is what the open production orders will cost at the rates of today. The two are never added up. The list below names each purchase and where its price comes from. A dash stands for a cost nobody knows yet, and a yellow note says what is missing. What the finished lots of an item cost together is on [the item's page](/handbook/catalogue/made-items#real-cost).

## The promise {#promise}

The promise is a coloured tag that says whether a lot will be ready by its target date. It sits under the date in the **Required Delivery** column of the list, beside the status on the lot page and in the header of the lot dialog, and reads **Safe**, **Tight**, **At Risk**, **Unknown** or **No Target**. Its tooltip says what set the date and whether the forecast rests on estimates or on an assumed material date. Keep it apart from the lot's state tags such as **On track** or **Late**, which read only the planned dates. The promise also estimates work that has no planned date yet, so the two can disagree. The phone list leaves the promise out. See [Promise](/handbook/production/promise) for what each colour means.

## Unattended share of a step {#unattended}

**Unattended (%)** in the step list says which part of a step's processing runs without people, from 0 to 100. It is optional: an empty cell shows **Machine default** and takes the machine's **Default Unattended Share**, and a step without a machine counts as attended throughout. You edit it right in the row, in the steps under **Manage** on the lot page in **Edit Steps** from the lots list's right-click menu or while assigning in [Manage Production](/handbook/production/manage-production#times), which needs **Write Production Lots**. It is never copied from the made item's process, so each lot sets its own. It changes only the people minutes in the [Crew Load](/handbook/production/crew-load) and leaves the step's duration and dates as they are. On the **Execution** tab the value shows read only under **Unattended**.

## Expected complexity and the learned value {#learning}

On the **Execution** tab each in-house position shows **Expected Complexity** under its steps, and while learning is on also **Learned** with what similar orders actually took. The production order dialog shows **Learned** under **Estimated** as well. **Expected Complexity** is optional, needs **Write Production Lots** and stays editable until the lot is completed or canceled. Without the permission the field shows disabled with a tooltip. Nothing is planned with the learned value, so the steps keep their estimate. [Learned Estimates](/handbook/production/learned-estimates) explains the reason line and its levels.

## On a phone {#phone}

A phone lists each lot with its item, status and required delivery. A tapped lot opens its page, where the actions sit in one **Actions** menu. The Manage panels are left out.

## Examples

A customer needs 40 brackets. Click **New Lot**, pick the made item and the project, enter 40 and save. The lot appears in the list, and its positions wait to be assigned.

Purchasing asks which lots wait for a material decision. Turn on **Needs Approval** and approve or reject each source.

Three lots need their second step a week later. Select them, click **Edit**, choose step 2 as **Step to reschedule** and enter the new **Planned Start**.
