---
title: Crew Load
summary: How the Crew Load table on the Capacity tab compares the people minutes the planned work needs with the minutes the crews' members have, per crew, shift and week.
sourceRefs:
  - backend/src/modules/fulfillment/domain/services/crew_capacity.py
  - backend/src/modules/fulfillment/application/services/crew_load_service.py
  - frontend/src/features/production/planning/components/CrewLoadTable.vue
  - frontend/src/features/production/utils/capacityUtilization.ts
lastVerified: 2026-12-11
---

The **Crew Load** table sits below the machine grids on the [Capacity](/handbook/production/capacity) tab. It shows whether the crews keep up with the work the schedule has planned. Each week cell shows the hours of people the work needs against the hours the members have. The table appears once at least one crew exists, and it never moves a planned date.

## A person's minutes {#minutes}

A person's minutes on a day are their shift's minutes that day times their **Plannable Share**, capped by their **Daily Maximum**, less a part-day absence. A full-day absence, a plant holiday or a day without a shift gives nothing. You set these figures under [People in Crews](/handbook/resources/crew-people#planning).

## What a step needs {#demand}

A step needs its setup in full. Its processing needs people only while it runs attended, and that part is multiplied by the machine's **Tending Load**. The unattended part, the step's **Unattended (%)** or else the machine's default, needs nobody. A step without a machine is attended throughout and binds a whole person. All of that is multiplied by the method's **People Required**. The minutes spread evenly over the time the schedule planned the order in, and only what lies ahead of now counts.

## Rows and columns {#rows}

Each crew gets one row per shift. A person counts in the row of the shift they work that day, which is their default shift or, on a day with a shift exception, the shift it names. Work that falls outside every shift goes into **Outside every shift**. A step counts in every crew that has its method, and a person in two crews counts in both, so a crew row is an upper bound. The **Whole Shop** row counts all work and all people once and is exact. **No Crew Qualified** appears when work has a method no crew covers.

The week columns follow the **Date range** and start today. **Next 4 Weeks** adds up the 28 days from today, whatever the range. A cell turns orange from 70 percent and red above 100 percent, and it is red whenever work meets no available hours.

## Why near weeks look overloaded {#not-levelled}

The current schedule plans manual work at its earliest start without a shared line, so the rows per shift are not levelled and near weeks can look overloaded. Judge a crew by **Next 4 Weeks** instead. People without a default shift are listed below the table, and they count only on days with a shift exception.

## Examples {#examples}

**A setup and a run.** A step has 60 minutes of setup and 100 pieces at 2 minutes each. It runs 50 percent unattended on a machine with 100 percent **Tending Load**, and its method needs 2 under **People Required**. The 200 minutes of processing leave 100 attended minutes, so the step needs 60 plus 100, times 2, which is 320 minutes or 5.3 hours.

**One person in two crews.** A welder is a member of Welding and of Assembly. The welder's hours count in both crew rows, and a step whose method both crews have counts in both rows too. The **Whole Shop** row counts the welder and the step once, so read it when crews overlap.
