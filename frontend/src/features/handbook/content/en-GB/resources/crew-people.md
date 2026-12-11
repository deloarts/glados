---
title: People in Crews
summary: How a person's default shift, daily maximum, plannable share, absences and shift exceptions decide the minutes planning counts on them, and who may change each.
sourceRefs:
  - backend/src/modules/fulfillment/application/use_cases/crew/people.py
  - backend/src/modules/fulfillment/domain/services/crew_rules.py
  - backend/src/modules/fulfillment/domain/services/crew_capacity.py
  - backend/src/modules/fulfillment/domain/entities/person_planning.py
  - frontend/src/features/crews/components/PeopleTable.vue
  - frontend/src/features/crews/components/PersonShiftExceptionsDialog.vue
lastVerified: 2026-12-11
---

The **People** list on the Crews tab shows every member of a crew once, with their **Crews**, **Default Shift**, **Daily Maximum** and **Plannable Share**. Together they decide how many minutes a day the [Crew Load](/handbook/production/crew-load) counts on that person.

## Default shift, daily maximum and share {#planning}

**Edit Planning** opens three fields. **Default Shift** is the shift the person usually works. It is optional, but without it the person has no minutes to plan except on days with a shift exception. **Daily Maximum (minutes)** is optional too and caps every day at 1 to 1440 minutes. **Plannable Share (%)** is the part of the shift planning counts with, 70 percent unless you change it.

How these figures add up to a day's minutes is shown under [Crew Load](/handbook/production/crew-load#minutes).

## Absences {#absences}

**Absences** lists the days of the period you set with **From** and **To**. To add one, pick the **Day** and keep **Whole Day** ticked, or untick it and enter the **Minutes Absent**, 1 to 1440, and click **Add Absence**. A day holds one absence, so a second entry on the same day replaces the first.

## Shift exceptions {#shift-exceptions}

**Shift Exceptions** records days on which a person works differently. Under **One Day**, pick the **Day** and another shift, **Extra Minutes** at the end of the day's shift, or both, and click **Save Exception**.

A named shift needs hours on that weekday, because a day off is an absence. A named shift also works through a plant holiday for that person. Extra minutes on their own lengthen the default shift, so they are refused on a plant holiday and on a day the default shift has no hours. Extra minutes count like shift minutes, times the share and within the daily maximum. An archived shift cannot be named in a new exception, while an exception that already names it keeps it. A day holds one exception, and saving another replaces it.

Under **Whole Week**, pick **Any Day of the Week** and a **Shift for the Week**, then click **Set Week**. The shift goes onto every day of that week on which it has hours and the plant is open. Holidays and days without hours are skipped and stay as they were. Extra minutes already entered on the days it sets are kept.

## Who may change what {#permissions}

The default shift, absences and shift exceptions may be changed with **Write Crews and Shifts**, or by a lead of one of the person's crews who holds **Keep Own Crews Up to Date**. The daily maximum and the plannable share need **Write Crews and Shifts**. Everybody else can open the dialogs to read. A field or button you may not use shows disabled with a tooltip naming the missing permission.

## Examples {#examples}

**A capped day.** A person works a 7.5 hour shift, which is 450 minutes, at 90 percent **Plannable Share (%)**, which gives 405 minutes. A **Daily Maximum (minutes)** of 360, six hours, caps the day at 360 minutes.

**A half-day absence.** The same person is away for the morning. Untick **Whole Day**, enter 240 under **Minutes Absent** and click **Add Absence**. Planning counts 120 minutes that day.

**One week on the late shift.** A person on the early shift covers the late shift for a week whose Thursday is a holiday. Under **Whole Week**, pick any day of that week, choose the late shift and click **Set Week**. Monday, Tuesday, Wednesday and Friday get the late shift, Thursday stays closed, and the weekend stays free because the late shift has no hours there.
