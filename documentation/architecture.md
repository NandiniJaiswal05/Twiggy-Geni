# Twiggy Genie architecture

One Python process serves the UI, API and Streamable HTTP MCP endpoint. An external assistant and the web planner use the same eight registered operations. The app does not use external payment or delivery providers.

```mermaid
flowchart TD
  Web[Browser: static/app.js] -->|POST /api/chat| Auth[FastAPI bearer middleware]
  Client[MCP client] -->|/mcp| Auth
  Web -->|/api/tools and /api/state| Auth
  Auth -->|chat| Model[understanding.py: local MiniLM]
  Model --> Planner[planner.py: select and rank eligible dishes]
  Planner -->|call_tool| MCP[FastMCP registry]
  Auth -->|tools| MCP
  MCP --> Commerce[commerce.py: rules and transactions]
  Commerce --> Catalogue[JSON indexes in memory]
  Commerce --> DB[(SQLite transaction)]
  DB -->|Cloud Run only: atomic checkpoint| Cloud[(Firestore: twiggy-genie)]
  Auth -->|session lookup| DB
  DB --> Simulator[Clock-based order projection]
  Simulator -->|GET /api/events SSE| Web
```

## Code boundaries

`app.py` exposes `twiggy.api:app`. The `twiggy/` package owns the HTTP middleware, `mcp_server.py` registry, `chat.py` transaction and `store.py` SQLite access. `routes/` contains group and workspace endpoints. Under `agent/`, `understanding.py` and `parsing.py` identify intent and constraints, `planner.py` routes the message, `conversation.py` manages references, `recommendations.py` ranks alternatives and `ordering.py` prepares selections and reviews.

## Data model

| Record | Keys and contents | Lifetime |
|---|---|---|
| Restaurant → dishes | Original R/D IDs; restaurant ID joins menus. Descriptions discarded when loaded. | Process lifetime, rebuilt from JSON |
| users | Personal account or workspace seat; profile, cart, revision and pending preview. Registered accounts hold unique email, salt and scrypt result. | One active cart per seat |
| users.limits | Cart budget, excluded menu labels and optional diet restriction | Across requests and tabs until clear or checkout; an empty-cart fresh search can reset them |
| group_drafts, contributions | One link digest per personal host; one explicit item snapshot per contributor and group, versioned | One hour; import, closure or replacement removes the draft and its contributions |
| workspaces, memberships | Group owner and unique (group, account) → private seat | Removal disables the seat |
| invites, shared | Single-use invitation digest and group dish IDs | Codes expire after one hour |
| conversations, turns | Seat and session-bound conversation key; request nonce and cached reply | Keyed retries expire after 24 hours |
| sessions | Token digest → user ID, expiry | Seven days; logout revokes that token |
| orders | Random order ID, seat ID, creation time, kitchen snapshot, checkout ID, delivery profile, cancellation flag | Persistent; latest 50 plus recent deliveries shown |

## Request and consent boundaries

`safeguards.RequestGuard` bounds write bodies to 64 KiB before parsing, adds no-store to API and MCP replies and limits traffic by source. Once authenticated, requests also have per-account quotas. Sliding windows are bounded in process memory, so a restart resets them and multiple replicas would need a shared limiter. Forwarded addresses require trusted proxy configuration.

`api.identity` checks the bearer token against `store.identify`, resolves `X-Workspace` through the principal’s membership and binds the private seat to the request. Guests can use personal scope. `spaces.py` enforces owner-only invitations and removal. Only catalogue references are shared, and each recipient’s filters apply. The event stream rechecks session and membership. SQL scopes private records by seat ID.

`chat.run_turn` runs the planner and local MCP calls inside a worker transaction. Failed operations roll back to a savepoint. Separate browser conversations cannot answer each other's previews. A newer preview for the same cart supersedes an older one. Cart revisions prevent stale edits, and repeated chat requests with the same nonce and text return the prior result. The checkout writes one order snapshot for each restaurant in a single transaction. Siblings share a checkout ID but cancellation targets one order ID.

`commerce.build_cart` prices from the catalogue. It checks quantity, open flag, city, diet, allergens and the whole-cart spending limit. The final gate runs on edits, preview and placement. A failed swap rolls back. The price is the sum of line totals in integer rupees; there are no extra fees.

`preview_order` generates a 180-second random ID tied to the current user and snapshot. An edit or profile change invalidates it. `place_order` obtains a write lock, verifies the ID and expiry, rebuilds the cart and compares it with the snapshot. Above ₹2,000 the first call replaces the ID and returns `CONFIRM_AGAIN` without creating an order. The successful transaction inserts the snapshot and clears cart and preview. Concurrent retries cannot reuse the same ID. Genie checks for an explicit affirmative message. Remote hosts must present the preview and collect consent; a bearer token by itself cannot prove a human clicked yes.

## Simulation and trade-offs

- `commerce.current` calculates the strictest applicable cart limits and reports conflicts on existing lines. A new allergy invalidates the pending preview. Reads and removals remain possible; incompatible additions and previews are refused. The saved profile always wins over a looser per-order request. The browser shows the active limits for the current order.
- `groups.py`: authenticated personal accounts start a draft at `POST /api/groups/start`. The link fragment is removed on opening and its code is sent only in the authenticated `POST /api/groups` body. Members share or withdraw copies of their own items. The host refreshes and imports a specific version once. Import rechecks contributors, the host’s combined budget, city, menu and restrictions under the same SQLite write lock as cart mutation. The host still needs a fresh approval. Participants see shared quantities and prices, not each other’s profiles. Manual refresh avoids another permanent connection.

- The SSE handler receives tool starts from the worker over a per-request queue. A start does not imply a commit. Bills and final results are sent only after the transaction exits. Recovering a dropped reply reuses the turn ID and original revision; the server checks its replay log before processing a new edit.
- `Cart.deliveries` contains a subtotal and slowest ETA per kitchen. A second confirmation receives a fresh deadline. The UI countdown is advisory; the server clock is authoritative.

- ETA is dish prep plus great-circle distance at an assumed 25 km/h, rounded up to whole travel minutes. Coordinates default to a city centre. Address text is stored, not geocoded. Parallel multi-restaurant deliveries use the slowest ETA. The dataset's `is_open` is authoritative.
- The demo clock advances PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. A cancelled order stays cancelled. No cron, email, webhooks or external job queue. The SSE handler checks for changes every second. The accelerated simulator is independent of the displayed ETA.
- SQLite WAL allows readers during writes. A nested read on a second connection previously competed with checkout; account state and order history now share the same read snapshot. There is still one writer. For multiple replicas migrate to PostgreSQL and use per-cart row locks.
- `understanding.py` runs a quantized MiniLM encoder on CPU before opening the write transaction. Mean-pooled 384-dimensional embeddings rank examples of intent, food preferences and actual dish names. Similarity scores are not calibrated probabilities. `planner.py` combines these scores with catalogue matches and explicit instructions. `amounts.py` handles rupee ranges without asking a model to compute money. The encoder cannot authorize a purchase. Only saved profile settings persist across searches. Speech is browser-dependent.

## Recommendations and recovery

On a missing dish, Genie searches for a shared ingredient or cuisine through the same filtered tool. An alternative is an offer, never an automatic substitution. When a dessert search fails, it verifies compatible snacks before asking permission to change courses. If a chat stream drops before completion, the browser reuses the same nonce and original revision once automatically, then offers manual recovery. The server checks its replay log before evaluating the cart revision.

An explicit rain cue selects `meal_style="rainy"`. Its keys in `model/meal_styles.json` are real dish families and its values are short editorial descriptions. The tool filters open menus by profile and search constraints first. For general rainy-day ideas the planner prefers snacks, then balances rating and ETA. A specific dish, price sort or speed request takes precedence. There is no weather service or delivery temperature prediction.

For indirect requests, MiniLM compares the whole utterance and up to four clauses with mood examples. The gap between competing labels affects which clause wins. A separate comparison masks allergens and option references to distinguish a request for information from a restriction. The planner resolves references against the previous numbered results, applies exclusions through the shared search tool and ranks compatible alternatives by dish similarity. Model similarity never grants checkout permission.

## Related documents

[Setup](../README.md) · [Handbook](README.md) · [Flows](flows.md) · [Permissions](permissions.md) · [Environment](variables.md) · [Automation](automation.md) · [Test map](tests.md) · [Storage decision](decisions/001-storage.md)
