# Genie controls

### Genie · personal food ordering

Guest and signed-in messages use a local neural sentence encoder for intent and retrieval. The model sees normalized customer text, catalogue labels and reference phrases; it has no access to tokens, email, permissions or addresses. The orchestrator reads only the caller's saved selection, cart and recent orders. This is a local inference runtime, with zero paid API calls. Exact rupee arithmetic, allergy exclusions and authorization stay in code.

| Tool | Scope and action |
|---|---|
| search_restaurants, get_menu, view_cart, track_order | Read compatible local options, own cart and own deliveries |
| add_to_cart | Reversible cart edits, including batch selections |
| preview_order | Propose the exact bill for 180 seconds; cart changes invalidate it |
| place_order | Only an explicit affirmative message or button for that user's preview; twice for totals above ₹2,000. Never infer consent from similarity. |
| cancel_order | Explicit cancellation of a specific owned order before dispatch |

Maximum 12 types in a chat batch. No model can set prices, approve checkout or change accounts. The web UI also edits quantities via the tools API.

The scoped conversation stores the active filters, numbered menu picks and any focused dish. A changed cart revision invalidates those references. An interruption can keep the search while dropping the pending approval key. Only an explicit affirmative immediately after a valid preview can trigger placement in chat. Asking about cancellation is read-only; a cancellation command must identify the order.

FastMCP validates schemas. Genie requires a separate affirmative message for placement. A cancellation without an ID displays choices. SSE sends tool names, arguments with placement IDs omitted, text and structured results. The server stores replies and traces for idempotent chat requests; it prunes entries older than 24 hours on the next keyed chat. If chat drops before the final event, the client retries once using the same message identifier and revision. Manual recovery uses that same identifier. HTTP 429 responses are never automatically retried. See `safeguards.py` for process-local quotas.
