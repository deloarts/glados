# first steps, rules

What the setup of a new installation has to get right: which permissions each kind of work needs, and how the shared account of a shop floor is built. [FIRST_STEPS.md](../FIRST_STEPS.md) walks through the setup in order.

- [first steps, rules](#first-steps-rules)
  - [1 recommended groups](#1-recommended-groups)
  - [2 the shared account of the shop floor](#2-the-shared-account-of-the-shop-floor)

## 1 recommended groups

The groups are a starting point, and none are created on their own. `tests/unit/test_first_steps_docs.py` checks that every permission named here exists.

| Group | Permissions |
| ----- | ----------- |
| Administration | `read:settings`, `write:settings`, `manage:api_keys`, `manage:terminals`, `write:infoscreens`, `write:printers`, `print:documents`, `write:machines`, `write:crews`, `write:fabrication_methods`, `write:inspection_methods`, `write:source_item_types`, `write:article_groups`, `write:suppliers`, `write:projects` |
| Planning | `write:lots`, `manage:lots`, `write:production_orders`, `manage:production_orders`, `write:production_plan`, `write:demand_items`, `write:allocations`, `write:machines`, `write:crews`, `print:documents` |
| Purchasing | `write:orders`, `manage:orders`, `write:demand_items`, `manage:demand_items`, `write:allocations`, `write:suppliers`, `read:contacts`, `write:contacts`, `send:mail`, `write:bought_items`, `use:data_portal`, `print:documents`, `read:costs`, `write:costs` |
| Goods in | `receive:deliveries`, `print:documents` |
| Shop floor | `write:production_orders`, `print:documents` |
| Inspection | `write:inspections` |
| Engineering | `write:made_items`, `write:bought_items`, `write:source_items`, `write:pat`, `use:pdm_addin`, `use:data_portal`, `write:calculations`, `release:calculations`, `write:checklists`, `write:sequences`, `release:sequences` |
| Quality lead | `write:inspection_methods`, `write:checklists`, `release:checklists`, `manage:checklists`, `write:inspections`, `write:production_orders` |
| Project office | `write:projects`, `write:meetings`, `read:contacts`, `read:costs` |

- Everyone who is signed in can read everything except contacts, costs and settings, so a group names only what its members change.
- Inspection is an addition to another group. It books nothing alone, because recording a result also needs `write:production_orders`.
- Scrapping at an inspection and reversing an inspection result need `write:inspections` too, so a planner who takes results back gets Inspection in addition to Planning.
- Customers are created with `write:projects` and holidays with `write:machines`, which is why Administration holds both.
- `write:production_orders` covers booking work and moving it, so the shop floor can also reorder, split, merge and reassign orders in the queue. No narrower permission exists.
- `read:costs` shows every price, offer, cost and hourly rate, and the documents that quote them, and `write:costs` changes them. The hourly labour rates, which say something about wages, come with them. Without both, a member of Purchasing orders without prices and can neither record offers nor award them.
- Give `manage:projects`, `manage:meetings`, the `delete:` permissions and `use:mcp` to single people instead of a group. `write:crew_capacity` lets the leader of a crew change its members without `write:crews`. Without `manage:projects` a project is edited by the person it is assigned to.
- Nobody can change their own groups, nor the permissions of a group they belong to. The first administrator therefore holds `read:settings` and `write:settings` directly, and `system` adds them to Administration.

## 2 the shared account of the shop floor

- The members exist first, because the dialog asks for at least one. Each needs an e-mail address of its own and gets a welcome mail once mail is on. Where the shop signs in through the directory, a member is best created with the authentication LDAP and no password, so nobody can sign in with it.
- The shared account itself signs in like any other. As a directory account its username is exactly the name in the directory, because Glados asks the directory with it. Only an administrator can change the username of a shared account.
- Give it the group Shop floor, and Inspection as well when the same people check parts.
- Every booking names the member who did the work. A shared account without members can sign in and book nothing.
- Requiring a second factor for everyone applies to this account too: each terminal asks for the code again when its trust runs out, and somebody has to hold the authenticator.
- One account follows changes live on five open pages per server process, which is at most 20 with the default `GUNICORN_WORKERS` of 4, and fewer in practice, because the pages are not spread evenly over the processes. Pages beyond that take turns and are up to 45 seconds behind, so give a second hall a shared account of its own.
- Several terminals share the attempts of one username. Keep *max login attempts* below the limit at which the directory locks the account, because Glados cannot undo a lock there.
- When someone leaves, follow [operations-recovery.md section 4.2](operations-recovery.md#42-when-someone-leaves-and-signs-in-through-the-directory).
