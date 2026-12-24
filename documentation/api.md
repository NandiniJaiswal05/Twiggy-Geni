# HTTP and MCP reference

## Connect an MCP client

Get a fresh guest session (PowerShell). Use the same base URL for all calls in a session. To run locally instead, set `$base` to `http://127.0.0.1:8090`.

```powershell
$base = 'https://twiggy-genie-694372807258.asia-south1.run.app'
$profile = '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType 'application/json' -Body $profile
$auth = @{Authorization = "Bearer $($session.token)"}
Invoke-RestMethod -Uri "$base/api/state" -Headers $auth
```

`POST /api/eval/token` returns `{"token":"..."}`. Diet: `veg`, `jain`, `eggetarian` or `nonveg`. Allergen labels: `peanut`, `tree_nut`, `shellfish`, `dairy`, `egg`, `gluten`, `soy`. Use `POST /api/login` with `{email,password}` to share a registered web account's cart with a client. Never publish the token.

In MCP Inspector choose **Streamable HTTP**, URL `https://twiggy-genie-694372807258.asia-south1.run.app/mcp`, authentication header `Authorization: Bearer <token>` and connect. Use the guest bearer from `$session.token` privately. Run `tools/list` for the full input/output schemas. `tests/e2e/check_mcp.py` is an executable client using the official Python SDK.

| Tool | Example arguments / behavior |
|---|---|
| `search_restaurants` | `{"query":"dosa","min_rating":4,"max_price":400,"max_eta":45,"veg":true}`; also cuisine, diet, spice bounds, exclude_allergens, price/eta/rating sorting |
| `get_menu` | `{"restaurant_id":"R001"}` returns compatible dishes |
| `add_to_cart` | `{"dish_id":"D0001","quantity":1}` or `{"items":[{"dish_id":"D0001","quantity":1},{"dish_id":"D0005","quantity":2}]}` with a sufficient budget. `set` with zero removes, `swap` takes `replace_id`, `clear` empties. `expected_revision` guards edits. |
| `view_cart` | `{}` returns items, total, ETA, budget |
| `preview_order` | `{}` returns the cart and an expiring `confirmation_id`. Show the entire preview to the user |
| `place_order` | `{"confirmation_id":"..."}` only after yes. If `CONFIRM_AGAIN`, ask again before sending the replacement ID |
| `track_order` / `cancel_order` | `{"order_id":"..."}` for an order owned by this user |

HTTP clients can also POST the same arguments to `/api/tools/{tool}` with the same bearer token. `GET /api/state` reads account state, `PUT /api/profile` replaces preferences, `POST /api/chat` takes `{"text":"..."}` and streams SSE, and `GET /api/events` streams cart and order changes.

For group scope, pass the `X-Workspace` header with an ID from `GET /api/state` → `workspaces`. Omit it for personal scope. Chat clients can send `X-Conversation` per tab and a fresh `request_id` (8–80 characters) in the JSON body. Reuse that ID only to retry the same turn. Checkout returns `order_ids` for all kitchens; `order_id` identifies the first delivery.
