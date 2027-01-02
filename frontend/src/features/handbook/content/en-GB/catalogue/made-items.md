---
title: Made Items
summary: What the made items catalogue holds, how revisions work, and which fields of an item come from PDM and which you edit on the web.
sourceRefs:
  - frontend/src/features/made-items/components/MadeItemsCatalogueControls.vue
  - frontend/src/features/made-items/composables/useMadeItemsCatalogueActions.ts
  - frontend/src/features/made-items/components/MadeItemDetailDialog.vue
  - frontend/src/features/catalogue/views/MadeItemDetailView.vue
  - backend/src/modules/catalogue/domain/policies/item_field_ownership.py
  - backend/src/modules/catalogue/domain/policies/pdm_ownership.py
  - frontend/src/features/production/learning/components/MadeItemLearnedEstimates.vue
  - frontend/src/features/catalogue/components/CatalogueItemCostsCard.vue
  - frontend/src/features/catalogue/components/EngineeringTimeDialog.vue
  - backend/src/modules/fulfillment/domain/services/made_item_cost_rules.py
lastVerified: 2027-01-02
---

The made items catalogue lists the parts your workshop makes itself. Every revision of a part is its own row, so a demand or a lot always names the exact revision it builds. The list is the **Made Items** tab of the catalogue and shows the newest revision of each part; **Show All Revisions** lists the older ones too. A click on a row opens the item's page, where a selector next to the part number switches between its revisions.

## Working in the list

**New** creates an item, unless your numbering settings leave made items to PDM. **Edit** switches the list into edit mode for changing several items at once. **Export** saves the filtered list as an Excel file, see [Exporting the Catalogue](/handbook/catalogue/catalogue-export). The row menu offers **Edit**, **Copy**, **New Revision**, **Merge**, **Archive** or **Restore**, **Add to Demand**, **Order / Processing History**, **Print Label** and **Show Changelog**. Editing, copying and new revisions need **Write Made Items**, merging and archiving need **Archive Made Items**.

## The item page

The page shows the item, its **Processes** with the routing, its **Material Source**, its **Demands**, **Orders** and **Lots**, its **Files**, where it is **Used in**, and its **Changelog**. From the top you can **Edit Item**, **Create Demand**, which needs **Write Demand Items**, and **Print** a label or a docket. **Add to order** stays disabled, because a made item is ordered from a lot's step list.

## Learned per piece {#learned-per-piece}

While learning is on, **Learned Per Piece** under **Processes** lists each process group with what one piece is likely to take, followed by the reason line explained in [Learned Estimates](/handbook/production/learned-estimates). The value includes the setup once. A group with 20 minutes setup and 3 minutes per piece is corrected from 23 minutes, not from 3, so read it as one piece made on its own. It learns from the item's PDM estimate and from earlier orders, never from a lot's expected complexity. A group without enough orders shows **Not enough samples yet**, and the estimate in PDM stays as it is.

## What a made item really cost {#real-cost}

**Costs** on the item page shows what this revision cost. **Cost per good piece** adds up its finished lots and divides by their good pieces, so scrap makes a piece dearer. Running lots are in the list but not counted yet. The sum has four parts. **Raw material** and **External work** come from the prices on your orders, with their share of shipping and other extra costs. **Machine** and **Labour** come from the booked time and the [hourly rates](/handbook/resources/machines#hourly-rates) of the day the work was completed, and a later rate does not change them.

Material taken from stock counts with the last price paid for it before, and the lot is marked as partly estimated. What has no price or rate is never counted as zero in silence: it shows a dash, and a yellow note says what is missing. An order that was worked entirely outside the working hours has no cost until somebody assesses its time. The costs are manufacturing costs without overheads.

**Engineering** is the time spent designing the item. It is spent once, so it stands apart from the cost per piece, and its share falls with every piece you make. **Engineering Time** at the top lists the entries and adds new ones, with the person, the day and the hours. The engineering rate of that day is kept with the entry. If there is none yet, the cost follows once you enter one.

### What it would cost today {#expected-cost}

**If made today** on the same card estimates one lot made today. Enter the number of pieces at **Pieces in the lot**, and the table follows: the setup counts once, so a larger lot makes each piece cheaper. Use it for a quote, or to compare an old part with today's rates.

The times come from the item's work plan, the rates are those of today, and raw material and external work count with the last price you paid. Each step counts on the machine or at the supplier that did it last. A step never made before goes to a supplier if its method is usually outsourced, and otherwise to the first machine in the list that can do it, so check **Done On**. What has no rate, no time or no price shows a dash, and a yellow note names it. Scrap, engineering and overheads are not included.

You see costs only with **Read Costs**. Entering engineering time needs **Write Made Items**.

## Fields from PDM and fields from the web

An item modelled in SolidWorks shows **PDM** as its **Data Source**. Its part number, revision, revision date and revision note come from PDM. Its article name, material, mass, base size, note, weblink, article groups, customer data, process routing and material source are written in the SolidWorks file and arrive with each released version. Its status follows the PDM workflow. While your administrator keeps PDM items read only, these fields show locked with "Managed by PDM", so you change them in the file. One exception is a source item as material source: you can change it on the web, and your choice stays until the engineer sets a different one in the file. The successor, the files and uploaded photos stay yours to edit.

An item created on the web shows **Web**, and you edit everything here. By default some fields, such as the material, are changed only by **New Revision**, which creates the next revision with your values and asks **What happens to the current revision?**: **Replaced**, **Inactive** or **Active**. Only the newest revision is edited; on an older one only the status can change. For an item from PDM, **New Revision** shows disabled, because its revisions come from PDM.

## Examples

**A web item gets a new material.** The material field is locked in the edit dialog. **New Revision** creates revision B with the new material, and revision A is set to **Replaced**.

**An item from PDM.** The article name is locked with "Managed by PDM". The engineer corrects it in the SolidWorks file, and the next release brings it in.

**Is a second lot cheaper?** The first lot of 4 pieces cost 200.00, so 50.00 each. The second lot of 16 pieces cost 400.00, so 25.00 each. **Cost per good piece** shows 30.00, which is 600.00 over 20 pieces.

**What do 50 pieces cost?** Setup takes 30 minutes and each piece 20 minutes, at 110.00 per hour for machine and labour together. A bar costs 23.00. For 10 pieces **If made today** shows 65.17 each, for 50 pieces 60.77, because the setup is spread over more of them.

**A different bar for a PDM item.** You pick another source item as its material source on the web. It stays until the engineer sets a different one in the file.
