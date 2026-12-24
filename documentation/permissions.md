# Permissions

| Resource | Anonymous | Guest or registered bearer |
|---|---|---|
| Static app, health | Read | Read |
| Account | Create, obtain test user, authenticate | Same; revoke current session |
| Workspace | Denied | Registered accounts can create or redeem a single-use invitation. Only the owner issues invites or removes members. |
| Workspace meals | Denied | Members may share dish IDs; each recipient's profile filters what they see and can order. |
| Catalogue and MCP | Denied | Search local menus and use tools under own profile |
| Preferences, cart, preview | Denied | Own account only |
| Order | Denied | Create with valid confirmation, read own, cancel own before dispatch |
| Group order draft | Denied | Registered personal accounts only. A link holder sees shared dishes and can replace or withdraw only their own contribution. The host alone can revoke the link or import the version they reviewed. No link grants checkout, history, address, email or access to anyone's private cart. |

`api.identity` resolves a database session and an optional X-Workspace header through `store.resolve`. The session user is the principal. Its membership selects a separate seat ID; without a header the principal's own seat applies. `store.account`, `commerce.lookup` and `commerce.history` enforce seat ownership in SQL. SQLite has no row-level security. Users cannot pass an owner ID to any tool. Missing and unauthorized workspaces both return 404. Removing a member disables that seat immediately; rejoining creates a fresh seat.
