---
title: Projects
summary: How the project list and a project's page show its demands, orders, costs and documents, and who may create, edit and delete a project.
sourceRefs:
  - backend/src/modules/workspace/domain/services/project_rules.py
  - backend/src/modules/workspace/domain/policies/project_activity.py
  - backend/src/modules/workspace/application/use_cases/project/create_project.py
  - backend/src/modules/workspace/application/use_cases/project/update_project.py
  - backend/src/modules/workspace/application/use_cases/project/delete_project.py
  - frontend/src/features/projects/components/ProjectFormDialog.vue
  - frontend/src/features/workspace/views/ProjectDetailView.vue
  - frontend/src/features/workspace/components/ProjectOverviewTab.vue
lastVerified: 2027-01-02
---

Workspace, **Projects** lists every project: a customer order to build a machine or a part of one, which demands, lots, orders, calculations and checklists belong to. A project usually belongs to a [product](/handbook/workspace/products), the machine it builds, and several projects can share one product. On a phone, Workspace offers only the projects, and a project only its overview.

## The project list {#list}

The columns filter by status, number, product, customer, description, delivery dates, designated user and creation date, and the views bar sorts and groups by **Customer** or **Status**. A click on a row opens the project's page. A right click offers **Project Details**, **Edit Project**, **Show Items** and **Delete**. **Show Items** lists the bought items of the project with **Qty Demanded** and **Qty Fulfilled**.

## Creating and editing a project {#create}

**Create Project** needs **Write Projects**. The **Project Number** must match the **Project Number Pattern** under Settings, **Numbering**. A **Product** is required unless **Allow Projects Without a Product** is on under Settings, **General**. The **Designated User** is you, and only someone with **Manage Projects** can pick another person. **Production Time Budget** is optional and gives planning the manufacturing minutes sold for the project. **QA Time Budget** is optional as well and holds the inspection minutes sold for the project, which Glados only compares with the booked inspection time and never plans with. **Required Delivery Date (Made Items)** and **Required Delivery Date (Bought Items)** prefill new demands of the project. When you change one, Glados asks whether to **Apply to all** open demands or **Just this project**.

A project is edited by its designated user or by anyone with **Manage Projects**. For everyone else **Edit Project** shows disabled, and its tooltip says why. Changing the **Status** needs **Manage Projects**, and a status the project cannot move to shows greyed out with the reason underneath, as described on [Project Lifecycle](/handbook/workspace/project-lifecycle).

## The project page {#project-page}

The **Overview** shows the details, the procurement and production figures such as **Total ordered** and **Total delivered**, and links to the other tabs. **Bill of Material** lists the bought items, made items and source items with their demand status, one row per item and unit. **Orders** lists the supplier orders with the cost for the project, and **Costs** splits it by supplier. **Calculations** and **Checklists** appear while those features are switched on and hold the project's documents, with **New Calculation** and **New Checklist**; see [Revisions and Release](/handbook/workspace/document-revisions).

The **Costs** tab and every cost figure need the permission **Read Costs**.

## All Made Parts Ready {#promise}

While production planning is switched on, the **Overview** shows **All Made Parts Ready**, the promise of the whole project. It takes the latest forecast of the project's open lots, so the lot that finishes last decides, and **Set by lot** names it. That forecast is measured against the project's **Required Delivery Date (Made Items)**, not against the lots' own dates, with the same colours as a lot: **On Track**, **Tight**, **Late**, **Unknown** and **No Target**. A note such as **3 of 5 lots green** counts the open lots whose promise is on track. When one lot is **Unknown**, the project is too. A project without lots shows a dash, and once its last lot is completed it keeps its last promise. See [Promise](/handbook/production/promise#project).

## Time against what was sold {#time-against-sold}

The **Overview** shows **Production booked** and **QA booked**, the hours spent on the project's production orders. Each row is followed by the hours sold and a percentage that turns orange above 100 %, or by **No budget** when the project has none. Production is compared with **Production Time Budget** and QA with **QA Time Budget**, and an order counts as QA when every step of its position is an inspection. As the line **Counts completed orders only** says, an open order adds nothing yet. A completed order joins within about five minutes, a reversed completion takes it out again, and canceled orders never count. The time is the operator's assessment where there is one, otherwise the time booked within working hours. The rows show whether learned estimates are on or off, but only while production planning is switched on.

**In-house costs** below it shows what the same completed orders cost, machine and labour together and apart, at the rates of the days they were completed on. A yellow tag counts the orders without costs, so the real sum is higher. Material and external work are in the **Costs** tab. You see the row only with **Read Costs**.

## Deleting a project {#delete}

**Delete** needs **Manage Projects** and a project without open work: no open lots, production orders, order lines, demands or quote requests. Otherwise the button shows disabled, and its tooltip names what is missing or counts the open work.

## Examples {#examples}

**A new customer order.** You create project 24-118 for product M-2045, set the bought item date to 3 March and add the demands. Each new bought item demand starts with 3 March.

**A delivery date moves.** The customer pushes the machine back two weeks. You change **Required Delivery Date (Made Items)** and pick **Apply to all**, and every open made item demand of the project moves along.

**A project created by mistake.** It has no demands yet, so someone with **Manage Projects** deletes it from the list.
