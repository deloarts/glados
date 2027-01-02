# first steps in the app

This guide takes a freshly installed Glados to its first finished part. [INSTALLATION.md](INSTALLATION.md) ends when the server runs; this page starts at the first sign-in and names what to set up and in which order. The order matters in three places: numbers are never reused, a machine without hours cannot be planned, and a shared account needs its people first.

- [first steps in the app](#first-steps-in-the-app)
  - [1 the first administrator](#1-the-first-administrator)
  - [2 basics that everything else uses](#2-basics-that-everything-else-uses)
  - [3 groups and people](#3-groups-and-people)
  - [4 methods, materials and business partners](#4-methods-materials-and-business-partners)
  - [5 machines, crews and hours](#5-machines-crews-and-hours)
  - [6 planning and printing](#6-planning-and-printing)
  - [7 connections](#7-connections)
  - [8 the shop floor](#8-the-shop-floor)
  - [9 the first part](#9-the-first-part)

## 1 the first administrator

1. Sign in as `system` with the password from the env file and set up its second factor. This account is the way back in when everything else fails, so keep its password and the authenticator somewhere safe and do not work with it.
2. Create your own account under **Settings → Users** with **Read Settings** and **Write Settings** ticked directly on the account, sign out and sign in as yourself. You are asked for a second factor again, because every account with **Write Settings** needs one. Holding both directly keeps you able to change people and groups whatever groups you join later.

## 2 basics that everything else uses

1. **Settings → General**: company name, time zone, language, date format and currency.
2. **Settings → Numbering**, before the first project, item or order exists. A number once given is never used again, so a format changed later leaves two kinds of numbers behind.
3. **Settings → Security**: minimum password length, idle time and lifetime of a session, and whether everyone needs a second factor. Read [first-steps.md section 2](reference/first-steps.md#2-the-shared-account-of-the-shop-floor) before you require it, because it affects the terminals.
4. **Settings → Features**: switch off the modules you do not use, so nobody looks for them.
5. **Settings → Storage and Backup**: switch **Enabled** on and press **Save**, because file storage is off in a new installation and drawings, logos and inspection reports cannot be uploaded without it. Then check that the first backup ran, then set up a second copy on another machine ([OPERATIONS.md section 3.4](OPERATIONS.md#34-copies-off-the-server)). Until then the page warns that a lost server takes its backups with it.

## 3 groups and people

Glados comes without groups. Create them under **Settings → Groups** from the table in [first-steps.md section 1](reference/first-steps.md#1-recommended-groups), then create the people under **Settings → Users** and put each into the groups of their work. A person may be in several groups and holds the permissions of all of them.

You cannot put yourself into a group. Sign in as `system` once more and add your own account to Administration, otherwise the next steps are refused.

While mail is off, new users get no welcome mail, so tell them their name and password yourself. When your company signs in through a directory, set it up first under **Settings → Authentication** and test the connection there.

## 4 methods, materials and business partners

1. **Resources → Fabrication Methods**: what your shop does, such as turning, milling and coating, and which of it always goes to a supplier. Then **Inspection Methods**.
2. **Resources → Source Item Types**, then the materials you cut from under **Catalogue**.
3. **Resources → Suppliers** and **Customers**. A supplier's lead time dates the work you send out.

## 5 machines, crews and hours

1. **Resources → Holidays**.
2. **Resources → Production Machines**: first the default working hours of the plant with **Default Calendar** above the list, then every machine with its methods and, where they differ, its own hours. Machines that can stand in for each other form a pool under **Machine Pools**.
3. **Resources**, tab **Crews**: the shifts first, then the crews with their members and methods. Do this for every machine that needs people, above all for one that runs around the clock: an order whose crew has nobody on shift gets no dates and says so.

## 6 planning and printing

1. **Settings → Planning** and **Settings → Production**: how far ahead orders are committed, whether material needs an approval, and the default inspection.
2. **Resources → Printers**: the label and document printers, each with a test print, and the templates they use.

## 7 connections

Set up only what you use. Each has a button that tests it.

- **Settings → Mail**, then a test mail to yourself. From here on new users get a welcome mail.
- **Settings → SolidWorks PDM**: [PDM_INTEGRATION.md](PDM_INTEGRATION.md). Each designer creates an access token for the add-in under **Account → Access Tokens**.
- **Settings → Data import**: the column names of your spreadsheets.
- **Settings → EPLAN Data Portal**, **Time Tracking** and **Stock Service**: [EPLAN_DATA_PORTAL_INTEGRATION.md](EPLAN_DATA_PORTAL_INTEGRATION.md), [TIME_TRACKING.md](TIME_TRACKING.md) and [STOCK_SERVICE.md](STOCK_SERVICE.md).

## 8 the shop floor

The people on the floor usually share one account that is signed in on every terminal, and name themselves when they start or finish work.

1. Create one account per person first. They never sign in with it; it is the name they pick.
2. Create the shared account, tick **Shared Account** and add these people as its members. [first-steps.md section 2](reference/first-steps.md#2-the-shared-account-of-the-shop-floor) has the details for a directory account, for inspections and for the day someone leaves.
3. Know what the account can read: everyone who is signed in sees everything except contacts, costs and settings, so an unlocked terminal also shows meeting cards marked as internal. Do not give this account `read:costs`, or the terminal shows prices, offers and hourly rates as well.
4. Sign in with it on each terminal. For screens that only show something, see [TERMINAL_INTEGRATION.md](TERMINAL_INTEGRATION.md).

## 9 the first part

Try one real part from end to end before the shop relies on Glados.

1. Create a project and a made item with its steps, for example turning and an inspection.
2. Create a lot for it, approve the source and order or book the material. Booking from stock is a statement: Glados keeps no stock level, so check the shelf first.
3. Open **Production → Lots → Manage Production**, choose the machine, click the steps and press **Assign**. The orders appear with dates. The inspection needs no machine: its order came with the lot.
4. On a terminal, start the order as the shared account, finish it and check the label.
5. Record the inspection with its report, and look at the lot: all its pieces are done.
