---
title: Planning Settings
summary: What each field of the Planning tab under System Settings does, with its default and its limits, from the nightly baseline to the promise, learned estimates and the scheduler.
sourceRefs:
  - frontend/src/features/production/components/AdminSettingsTabPlanning.vue
  - backend/src/modules/fulfillment/domain/entities/admin_settings/planning.py
  - backend/src/modules/fulfillment/application/use_cases/admin_settings/update_planning_settings.py
  - backend/src/modules/fulfillment/application/use_cases/production_plan/record_plan_baseline.py
  - backend/src/modules/fulfillment/application/use_cases/production_plan/purge_expired_plans.py
lastVerified: 2026-12-15
---

The **Planning** tab under System Settings holds the settings of the planning features that work next to the scheduler: the nightly baseline, the booking quality view, the lot promise, learned estimates and the scheduler. Everyone who can open the settings can read the tab. Changing it needs **Write Settings**, and without it every field and **Save** show disabled with a tooltip. Every save is listed under **Audit Logs**.

## Baseline and retention {#baseline}

Every night the system records the dates the scheduler has planned for every open order that starts within the **Committed Horizon (working days)**, and when every open lot is planned to finish. This record is the baseline, so later days can be compared with the plan as the workshop saw it that morning. It changes no date, and no screen shows it yet. The horizon defaults to 5 and takes 1 to 20 working days. A working day is a day with working time in the default calendar of the production settings, holidays excluded, and today counts when it is one.

**Plan Retention (days)** sets how long recorded plans, the baseline among them, are kept. It defaults to 400 and takes 30 to 3650 days, and older plans are deleted in the same nightly run.

## Booking quality start {#booking-quality}

**Booking Quality Since** is read only. It shows the moment these settings were first created, and the **Booking Quality** panel of the [KPIs](/handbook/production/kpi#booking-quality) tab counts pauses without a cause only from then on, since no cause could be picked before. It cannot be changed, so the panel never hides or brings back what it once reported.

## Promise {#promise}

**Safety Margin (working days)** defaults to 2 and takes 0 to 20, **Hold Time of a Colour (minutes)** defaults to 120 and takes 0 to 1440, and **Assumed Material Lead Time (days)** defaults to 10 and takes 0 to 365. **Morning Digest Time** defaults to 06:00, and **Mail the Morning Digest** is off by default and only sends while mail is enabled. [Promise](/handbook/production/promise) explains what each of them changes.

## Learned estimates {#learning}

**Learned Estimates** is **Show Only** by default, which puts the learned value next to each estimate without planning with it, and **Off** hides it. Samples are recorded either way. **Anchor Weight (orders)** defaults to 2 and takes 0 to 50, **Half-Life of a Sample (days)** defaults to 182 and takes 7 to 3650, **Revision Threshold** defaults to 25 % and takes 0 to 100 %, and **Minimum Samples** defaults to 3 and takes 1 to 100. [Learned Estimates](/handbook/production/learned-estimates#settings) explains them.

## Scheduler {#scheduler}

**Engine Time Budget** limits one run of the scheduler to 10 seconds by default, between 1 and 120. A run that takes longer is recorded as failed, the planned dates of the last successful run stay, and the schedule shows as stale until the next run succeeds.

**Plan with People** is on by default. Switched on, the scheduler waits for crew members on shift with minutes left, and switched off it dates by the machines alone.

## Lot release {#release}

**Lot Release** decides who releases a lot to the floor. **Automatic**, the default, releases a lot once its material is in the house or due by the end of the committed horizon, **Manual** leaves it to a planner, and **Off** counts every lot as released. [Releasing lots](/handbook/production/lot-release) explains what a release changes.

## Examples {#examples}

**Reading the horizon.** The horizon is 5 working days and the default calendar works Monday to Friday. The baseline recorded on a Thursday covers the orders that start before the next Thursday.

**Shortening the plan retention.** An admin lowers **Plan Retention (days)** from 400 to 200 and clicks **Save**. In the next nightly run every recorded plan older than 200 days is deleted, and it cannot be brought back.

**Switching learning off.** The shop wants the lot pages without learned values for a while. An admin sets **Learned Estimates** to **Off** and saves. The learned values disappear, samples keep being recorded, and setting **Show Only** again brings the values back.
