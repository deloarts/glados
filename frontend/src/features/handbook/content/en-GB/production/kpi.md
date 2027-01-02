---
title: KPIs
summary: Which production figures the KPIs tab shows, how the period and scope filters narrow them and how to read a tile, a chart and the late lots table.
sourceRefs:
  - frontend/src/features/production/kpi/views/ProductionKpiView.vue
  - frontend/src/features/production/kpi/components/KpiFiltersBar.vue
  - frontend/src/features/production/kpi/utils/periodPresets.ts
  - backend/src/modules/quality/application/use_cases/production_kpi/compute_production_kpis.py
  - backend/src/modules/quality/domain/services/kpi_rules.py
  - frontend/src/features/production/kpi/components/KpiBookingQualityPanel.vue
  - backend/src/modules/quality/domain/services/booking_quality.py
  - frontend/src/features/production/kpi/components/KpiLearnedEstimatesPanel.vue
  - frontend/src/features/production/kpi/components/KpiMachineCostsTable.vue
lastVerified: 2027-01-02
---

The **KPIs** tab under Production measures how well production kept its dates, used its machines and made good parts. Every figure is worked out from the orders, completions and deliveries already recorded, so nothing needs to be entered here, and the tiles follow the ISO 22400 definitions.

## Choosing the period and scope {#filters}

**Period** picks **This Week**, **Last Week**, **This Month**, **Last Month**, **Last 90 Days** or a **Custom Range**, and the tab opens on This Month. **Machine / Pool** narrows the figures to one machine or one pool, and **Project** and **Customer** narrow them to one project or customer. **Clear** goes back to This Month with no scope, and **Sync** loads the figures again. A custom range covers at most two years. When the page says the period is too long, choose a shorter one.

## Reading a tile {#tiles}

The tiles across the top are **Schedule Adherence**, **On-Time Delivery**, **Throughput Time**, **Utilization**, **First Pass Yield**, **Scrap Ratio** and **Rework Ratio**. **Availability** and **OEE** join them once there is enough data to compute them. Availability counts only the downtime inside the working time of the machine, so a machine that is down from Friday evening to Monday morning keeps 100%. The performance in OEE counts the work booked inside working time and leaves out orders without an estimate. Work booked entirely outside working time, such as an unplanned Saturday, counts in full. Hover the information icon on a tile for its exact definition. The small line under the value says how many orders, lots or pieces it is based on.

The change next to the value compares it to the previous period of the same length. It shows green when the figure got better and red when it got worse, so a rising scrap ratio is red. A tile that shows **n/a** has nothing to measure in the period, and the line under it says why.

## Charts and tables {#panels}

The weekly chart puts schedule adherence and on-time delivery side by side per calendar week, and the machine chart shows utilization and availability per machine. **Estimate Accuracy by Fabrication Method** compares the work booked inside working time with the estimate, where a ratio above 100% means the work took longer. **Waiting Time Between Steps** shows how long an order waits after the step before it is ready. **Quality by Item**, **Scrap by Reason** and **Rejected at Receipt by Supplier** show where parts were lost.

**Late & At-Risk Lots** lists the open lots whose planned end is past their target date, most days late first, with the **Driver** that holds them back. It ignores the period, because it shows the plan as it stands today.

## Booking quality {#booking-quality}

**Booking Quality** shows how far the bookings of the period can be trusted, with one row per finding and its **Order**, **Lot** and **Detail**. **Outside Working Time** means an order was booked as running for at least 30 minutes outside the working time of its machine, usually because nobody paused it at the end of a shift. **No Assessment** marks a final completion whose [Manufacturing Assessment](/handbook/production/manufacturing-assessment) was skipped. **Pause Without Cause** marks a manual pause without a **Cause**, counted from **Booking Quality Since** in the [Planning Settings](/handbook/production/planning-settings#booking-quality) on. A pause from a lot hold never counts. **Outside the Shift** marks at least 30 minutes an operator booked outside the shift they worked that day, which is their default shift or, on a day with a shift exception, the shift and extra minutes it names. **Booked While Absent** marks work on a day the operator is entered as absent for the whole day. Both people checks cover only crew members, and Outside the Shift only those with a default shift or a shift exception in the period. The panel follows the period and the scope filters.

## Learned estimates {#learned-estimates}

The **Learned Estimates** panel shows how far each kind of estimate has been off, over every completed order Glados has learned from. It ignores the period and the other filters, unlike **Estimate Accuracy by Fabrication Method**, and it is hidden while learning is **Off**. The table lists each **Estimate Source** of the fabrication orders with its **Orders**, its **Correction**, the **Median Ratio** and the **Spread**. A correction of × 1.20 means the actual minutes were a fifth above that estimate in total, and a high spread means the orders varied a lot. **Expected Against Assessed Complexity** says how often the **Expected Complexity** of the lot position matched the operator's assessment, with one line per pair. **Inspection Minutes** gives the median minutes per piece and the median setup of each inspection method, with the number of orders. [Learned Estimates](/handbook/production/learned-estimates) explains the sources.

## Costs per machine {#machine-costs}

**Costs per Machine and Month** shows what the orders completed in the period cost, one row per machine and one column per month. Below each sum stand the machine and the labour apart, and **Without a machine** collects manual work and inspection. The filters apply here too. An order counts in the month it was completed, and the line under the title says how many orders have no costs yet. You see the table only with **Read Costs**.

## Examples {#examples}

A planner opens the tab on the first working day of a month. This Month has little data yet, so they switch to **Last Month** to review the month that just ended.

Schedule Adherence shows 72% with a red arrow. Setting **Machine / Pool** to one machine at a time shows which machine finished its orders late.

A lot appears under Late & At-Risk Lots with the driver **Missing material**. The material has not arrived, and the lot will stay late until it does.
