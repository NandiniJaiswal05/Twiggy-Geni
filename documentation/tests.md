# Verification map

## Existing checks

Cloud Run 4.5.0 passed HTTPS guest access, all eight MCP operations, checkout, SSE status, workspace isolation, shared baskets, split estimates, chat delivery cards, delivery details, the simulated map, the soundscape controls and the navigation drawer. See [the hosting record](operations/cloud-run.md) and [storage verification](decisions/001-storage.md).

The delivery browser check covers the navigation drawer at desktop and mobile widths, help content, live timeline, synthetic partner details, persisted instructions and in-app messages.

`python -m scripts.verify --full` uses a temporary server and database and restarts the server to check persisted sessions, orders, carts and spent approvals. The `release_cases.py` mixins run via `tests.integration.test_flows.Flows` to share one MCP server lifespan. `check_recovery.py` drops actual edit and approval responses and simulates denied speech permission.

Run from the root using the [development setup](../CONTRIBUTING.md). `tests/unit/` covers price parsing, configuration validation and redacted metrics. `tests/integration/` exercises SQLite and FastAPI. `tests/e2e/` contains the five standalone clients. Both independent HTTP evaluators live in `evaluations/`. See [results](../metrics/README.md).

| Rule | Expected result | Evidence |
|---|---|---|
| Permissions and checkout | Deny cross-user, invalid, expired or reused confirmations; require second approval above ₹2,000 | test_commerce.py |
| Simultaneous traffic | A reader permits another connection to commit | test_commerce.py |
| Remote tools | 401 without bearer; eight schemas and valid lifecycle; deny incompatible items | check_mcp.py |
| Web flow | Edit servings, swap, confirm and see ACCEPTED | check_ui.py |
| Rainy-day suggestions | Reproduce the Pune prompt, refine for two without peanuts, confirm a weather question interrupts approval and verify the filtered MCP search | release_cases.py via tests.integration.test_flows.Flows, check_ui.py, check_mcp.py |
| Conversation continuity | Browse Indian cuisines by city; keep price and allergy filters; ask about a numbered option; reject stale selections, interrupted approvals and ambiguous cancellations | test_flows.py, check_ui.py |
| Neural retrieval and budget | Correct a misspelling, keep preferences during price changes, recover from no match, separate ranges from quantities, retrieve meal ideas | test_amounts.py, test_flows.py, check_ui.py |
| Multi-order and access | Split bills, cancel one delivery, reorder, reject cross-workspace access, remove members | test_flows.py |
| Concurrency | Five parallel shoppers have distinct orders. Four concurrent confirmations produce one purchase. Tab approvals, stale edits and request replay are checked. | test_flows.py |
| Two-browser workflow | Create, invite, join, share a dish, keep orders private, split a batch and cancel one | check_workspaces.py |
| Scenarios | Compare first-turn outcomes to the supplied cases | samples.py; results and misses in README |
| Extended journeys | Check 105 multi-turn scenarios covering six cities, changing courses, allergy conflicts, budget, ambiguous choices, unavailable items, Hinglish and interrupted approvals | dialogues.py, loopback only |
| Cart and group safety | Reject stale group import, wrong role, incompatible contribution, revoked links and conflicting previews. Two accounts share and review a group basket | test_flows.py, check_workspaces.py, check_ui.py |

## Proposed checks

- Integration: recheck expiry and revoked memberships across long-lived SSE reconnections.
- Manual: real mobile microphone and a second physical device for group orders.

## Gaps

See [GitHub Actions](https://github.com/NandiniJaiswal05/Twiggy-Geni/actions/workflows/quality.yml) for the verification status of each push. Hidden grading cases, large-scale traffic and accuracy of real-world allergen labels are unverified.
