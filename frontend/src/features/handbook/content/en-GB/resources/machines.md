---
title: Production Machines
summary: How to set up a production machine, its working hours, calendar exceptions and downtimes, and how each of them affects planning.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/production_machine/create_machine.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/archive_machine.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/working_hours.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/calendar_exceptions.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/downtimes.py
  - backend/src/modules/fulfillment/application/use_cases/production_machine/move_machine.py
  - backend/src/modules/fulfillment/domain/services/production_machine_rules.py
  - backend/src/modules/fulfillment/domain/services/production_machine_status_rules.py
  - backend/src/modules/fulfillment/domain/services/machine_downtime_rules.py
  - backend/src/modules/fulfillment/application/use_cases/crew/machine_planning.py
  - backend/src/modules/fulfillment/domain/entities/machine_planning.py
  - frontend/src/features/production-machines/components/MachinePlanningDialog.vue
  - backend/src/modules/fulfillment/application/use_cases/cost_rate/cost_rates.py
  - backend/src/modules/fulfillment/application/use_cases/production_order_cost/sync_production_order_costs.py
  - frontend/src/features/production-machines/components/CostRatesDialog.vue
lastVerified: 2027-01-01
---

The **Production Machines** list holds every machine the schedule can plan work on. A machine says which fabrication methods it can do, when it works and when it is down, and the schedule only places an order on a machine that can do all of its steps and has working time.

## Setting up a machine

**Internal Name**, **Vendor** and **Model** are required. **Capabilities** lists the fabrication methods the machine can do. **Max Part Dimension** is optional free text, such as 3000 x 1500 mm, and **Note** takes anything else. Tick **QA / measuring machine** for a measuring machine: it takes inspection work only, never fabrication, so its capabilities are cleared and the field is locked.

## Status

The **Status** column is set by Glados. A machine is Down while a downtime is open. Otherwise it is Running when one of its orders is in progress, Paused when one is paused, and Idle when neither.

## Working hours and exceptions {#working-hours}

**Default Calendar** in the toolbar sets the weekly hours every machine uses unless it has its own, and manual work is planned on it too. Saving it needs the permission **Write Production Machines**.

**Manage Calendar** on a row opens the calendar of one machine. Under **Working Hours**, **Use Global Default** follows the default calendar, while **Custom Override** gives the machine its own weekly shifts. **Calendar Exceptions** change a single date, at most one per date: tick **Closed** for a day off, or set a **Start** and the available minutes, 0 to 1440, for a maintenance window or an extra shift. An exception also opens a machine on a holiday. A day an exception closes stays closed for work without operators too.

## Downtimes {#downtimes}

A downtime records that a machine cannot work. **Started At** is required, an empty **Ended At** means it is still ongoing, and **Reason** is one of Breakdown, Maintenance, Tooling Change, No Operator, No Material or Other, with an optional **Note**. A machine can have only one ongoing downtime, and finished downtimes of one machine may not overlap. The schedule leaves out the time a machine is down, and Auto-Plan skips it. **Downtimes** in the toolbar lists them for all machines.

## Planning with people {#planning}

**Manage Planning** is in the menu you open by right-clicking a machine's row. **Tending Load** says how much of a person the machine binds while it runs attended, 100 percent unless you change it, so an operator who tends two machines at once costs 50 percent on each. **Default Unattended Share** is the part of processing that runs without anybody, 0 percent unless you change it, for every lot step that does not set its own. The [Crew Load](/handbook/production/crew-load) reads these two today. **Plannable Share**, 90 percent unless you change it, and **Unattended Hours**, the times the machine may run with nobody present beyond its calendar, are read only by the new scheduler in its comparison runs, so they change no planned date yet. Every share runs from 0 to 100 percent, and the unattended hours start closed on every day. Saving needs **Write Production Machines**; without it the fields are locked and **Save** shows disabled with a tooltip.

## Hourly rates {#hourly-rates}

An hourly rate says what one hour costs, from the day in **Valid From** until the next rate starts. When costs change, add a new rate instead of changing the old one. A rate may start in the past. Only one rate can start on a day.

**Machine Hourly Rate** is in the menu you open by right-clicking a machine's row, and on the machine page. It holds the cost of the machine alone, such as depreciation, energy, space and maintenance, and is shown as **Without Staff**. **Labour Rates** in the toolbar holds what a person costs per hour, one rate for **Production** and one for **Engineering**. **With Staff** adds the production rate to the machine, in proportion to its **Tending Load**. A machine at 42.00 with a labour rate of 50.00 and a tending load of 50 percent costs 67.00 with staff.

A few minutes after a production order is completed, Glados computes its cost with the rates of that day and keeps it. A later rate does not change it. An order whose day has no rate yet gets its cost once you enter one that covers the day. From then on the amount and start of the rates used are fixed and you cannot delete them, only their note can change. So check a new rate before you save it, above all one that starts in the past.

You see the rates only with the permission **Read Costs**, and change them with **Write Costs**.

## Managing the list

You need the permission **Write Production Machines** to create and edit machines, their calendars and downtimes, to move them and to archive or restore one. Without it the buttons show disabled. A machine cannot be archived while it still has queued, in progress or paused production orders. Editing, archiving and restoring replan the schedule. **View Machine** opens the machine page.

The order of the list is also the order of the schedule board and of every machine list. If you may edit machines, the first column shows a grip in every row. Hold the grip and drag the row to its new place; a line shows where it will land. The grip shows only while no sort, search, filter or **Group by** is active, since those show the rows in another order. New machines go to the end.

## Examples

**A new laser.** Create the laser with its vendor and model and choose Laser cutting under **Capabilities**. It works the default hours, and Auto-Plan can now place laser steps on it.

**An extra Saturday.** Under **Calendar Exceptions** of the lathe, add next Saturday with **Start** 06:00 and 480 minutes. The lathe works from 06:00 to 14:00 that day, although its weekly hours leave Saturday free.

**A breakdown.** Add a downtime with **Reason** Breakdown and leave **Ended At** empty. The machine shows Down and Auto-Plan plans around it. When it runs again, end the downtime.
