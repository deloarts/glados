---
title: Crews and Shifts
summary: How to set up crews with their members, leads and methods, how shifts and their weekly hours work, and who may change what on the Crews tab.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/crew/crews.py
  - backend/src/modules/fulfillment/application/use_cases/crew/shifts.py
  - backend/src/modules/fulfillment/domain/services/crew_rules.py
  - frontend/src/features/crews/views/CrewsView.vue
  - frontend/src/features/crews/components/CrewFormDialog.vue
  - frontend/src/features/crews/components/ShiftFormDialog.vue
lastVerified: 2026-12-30
---

The **Crews** tab under Resources records who works in the shop, which work they are qualified for and when they work. Planning reads it for the [Crew Load](/handbook/production/crew-load) on the Capacity tab. The left column lists the **Crews** and the **Shifts**, and the right column lists the **People** of the crews, explained in [People in Crews](/handbook/resources/crew-people). Everybody who is signed in can see the tab.

## Setting up a crew {#crew}

**New Crew** opens the crew dialog. **Name** is required and **Note** is optional. Under **Members** you add people one by one with **Add people…**. Only active personal accounts appear, never shared or service accounts. Tick **Lead** for the people who lead the crew. A member whose account is deactivated stays in the crew with the tag **Deactivated** and does not count towards its capacity until the account is active again.

**Add Members From** is optional and appears once user groups exist. Pick a user group, and its people are copied into the member list once. Nothing stays linked, so a later change of the group does not reach the crew.

## A crew's methods {#methods}

**Fabrication Methods** and **Inspection Methods** say which work the members are qualified for. A step draws on every crew that has its method, whether it runs on a machine or is manual work. Crews are never linked to machines. Work whose method no crew has shows up as **No Crew Qualified** in the crew load.

## Shifts and their hours {#shifts}

**New Shift** asks for a **Name**, the **Working Hours** and an optional **Note**. The hours grid has one row per weekday with a **Start** time and a **Duration** in minutes, up to 1440, or **Closed**. A new shift starts as Monday to Friday from 08:00 for 480 minutes. Times are local plant time, and a shift past midnight belongs to the day it starts.

Plant holidays from Resources, **Holidays**, close every shift. Only a shift exception of one person opens a holiday, and only for that person.

A machine that runs around the clock needs people in its crew who have shifts. An order on it that finds nobody on shift for 60 working days shows **No crew hours** and gets no dates.

## Archiving and restoring {#archive}

Crews and shifts are archived, never deleted. **Show Archived** lists them again, and **Restore** brings one back. An archived crew drops out of the people list and the crew load, and its leads no longer lead it. An archived shift stays the default shift of whoever has it until someone picks another, but nobody else can get it and no new shift exception can name it.

## Who may change what {#permissions}

**Write Crews and Shifts** changes everything here: crews with their names, notes, leads and methods, their members, and the shifts. A lead who holds **Keep Own Crews Up to Date** may open the crews they lead and add or remove members who are not leads. The name, the note, the methods and the leads stay locked for them, so a lead can neither name nor remove a lead. A button or field you may not use shows disabled with a tooltip naming the missing permission.

## Examples {#examples}

**A milling crew from a user group.** Click **New Crew**, name it Milling, pick the user group of the milling shop under **Add Members From**, tick **Lead** for the foreman and choose Milling under **Fabrication Methods**. Every milling step now counts against this crew.

**A lead adds a new colleague.** The foreman leads Milling and holds **Keep Own Crews Up to Date**. The foreman opens the crew with **Edit Crew**, picks the new colleague under **Members** and saves.

**Archiving the late shift.** The late shift is dropped, so you archive it in the **Shifts** list. People who still have it as their default shift keep it until someone picks another one for them under [People in Crews](/handbook/resources/crew-people#planning).
