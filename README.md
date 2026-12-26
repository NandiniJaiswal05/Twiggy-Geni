# Twiggy Genie

**[Try the live app](https://twiggy-genie-694372807258.asia-south1.run.app)** · [MCP guide](documentation/api.md) · [Architecture](documentation/architecture.md) · [Evaluation results](metrics/README.md) · [Health](https://twiggy-genie-694372807258.asia-south1.run.app/health)

**India AI Open · Round 2 · AI Engineer (Build) · v4.5.0**

Twiggy Genie turns a craving into a meal you can review before you order. Ask in English or Hinglish, compare dishes, change the budget, or collect a group basket. The web chat and remote Model Context Protocol (MCP) server share eight tools and the same checkout rules.

The original AccioJob catalogue covers **3,000 dishes at 120 restaurants** in Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune. All orders and deliveries are simulated. No payment is collected.

![Twiggy Genie home page showing a search box, quick picks and an empty cart](documentation/images/home.png)

## Try a complete order

Open the [demo](https://twiggy-genie-694372807258.asia-south1.run.app) in a private window. A guest session starts automatically. Select **Pune**, **Vegetarian** and a **₹500** budget under **Preferences**.

| Send this message | What to check |
|---|---|
| `It's rainy, what should I order?` | Genie explains a pick from open kitchens. The cart stays empty. |
| `No peanuts` | The list excludes dishes whose menu labels include peanuts. |
| `Anything cheaper?` | The sort changes while the exclusion stays in effect. |
| `First` | The selected dish appears in a bill with its price, kitchen and ETA. |
| `Yes` | The simulator places the order. Follow it in **My orders**. |

**Try an interruption:** ask a question instead of saying yes. The old approval is no longer active in chat. Choose **Review cart** to get a new preview.

<details>
<summary>See rainy-day suggestions and a two-kitchen checkout</summary>

![Pune suggestions showing prices, wait times and allergens for Pav Bhaji, Vada Pav and Medu Vada](documentation/images/pune-rain.png)

In Bengaluru, try `One dosa and a gulab jamun under ₹500`. The example below shows two kitchens on one bill. Each delivery gets its own tracking ID and can be cancelled separately before dispatch.

![Mobile preview for two kitchens, ₹272 plus ₹100, total ₹372](documentation/images/split-review.png)

</details>

**Group orders:** create a registered account with a fictional email and a disposable password. Share a one-hour group link with another signed-in user. Each person chooses what to contribute. Only the host can import the reviewed basket and approve checkout. Workspaces keep each member's profile, cart and order history private. [More examples](documentation/product/guide.md)

**After checkout:** open **Live tracking** from the navigation drawer or **My orders → Track**. The simulated timeline advances from placed to delivered. The delivery card shows a synthetic partner name, masked phone, vehicle and rating. You can save a delivery instruction and send an in-app message; these stay with your order and are visible only to your account.

You can also type **track** directly in the chat. Genie responds with the order number in bold, a simulated route map, status and a dummy delivery partner card with actions to open the full map or message the partner.

**Sound & mood:** open the navigation drawer and choose an original **Calm**, **Energetic** or **Focus** loop. Playback is off until you press **Play**. It plays only on this device, and your sound preference is saved in this browser.

**Order together:** in a workspace, use **Order together & split bill** after members share dishes. Everyone keeps a private cart, the workspace shows the shared basket and each member’s contribution, and the owner can import one combined basket into the normal review-and-confirm flow. The split is an estimate for this no-payment simulation.

## How it works

```mermaid
flowchart LR
  Web[Web chat] -->|SSE| API[FastAPI]
  API --> Agent[MiniLM and planner]
  Agent --> Tools[Eight commerce tools]
  Client[MCP client] -->|Streamable HTTP| Auth[Bearer authentication]
  Auth --> Tools
  Tools --> Menu[Original menu data]
  Tools --> Store[SQLite transactions]
  Store -->|Cloud Run| Firestore[Firestore checkpoints]
```

- **Understanding.** A bundled MiniLM encoder ranks intents and food preferences. RapidFuzz helps with spelling. A bounded planner handles follow-ups such as `dusre wale ka price kitna hai?`. Weather cues come from the conversation.
- **Constraints.** The server checks city, open status, diet, allergen labels and integer rupee totals. `Under ₹300` means at most ₹299. A saved budget remains a hard limit. An unavailable dish can lead to alternatives, but the customer has to choose one.
- **Consent.** A preview ID is valid for 180 seconds and belongs to one seat and cart snapshot. Changes invalidate it. Above ₹2,000 the first approval rotates the ID and the second approval places the order. Retrying a keyed chat turn reuses its recorded response.
- **Isolation.** The server derives the account and workspace seat from the bearer and membership. Restaurant descriptions are discarded before retrieval. The model cannot change prices, permissions or approval IDs.

See [agent controls](documentation/automation.md), [permissions](documentation/permissions.md) and the [checkout implementation](twiggy/commerce.py).

## Start locally

Use Python 3.11. The model and dataset are included in the repository.

```sh
git clone https://github.com/NandiniJaiswal05/Twiggy-Geni.git
cd Twiggy-Geni
```

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app:app --port 8090
```

**Linux / macOS**

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app:app --port 8090
```

Open **http://127.0.0.1:8090**. SQLite initializes `twiggy.db` on first use. Local setup needs no model API key or cloud account. The application reads the process environment directly. See [settings](documentation/variables.md) and [Docker instructions](documentation/operations/cloud-run.md#verify-offline).

## Connect an MCP client

| Setting | Value |
|---|---|
| Transport | Streamable HTTP |
| Server | `https://twiggy-genie-694372807258.asia-south1.run.app/mcp` |
| Guest session | `POST /api/eval/token` on the same host with a JSON profile |
| Request header | `Authorization: Bearer <token>` |

In MCP Inspector, use the [guest session example](documentation/api.md#connect-an-mcp-client), then call `tools/list`. To exercise all eight operations with a disposable profile and the official Python SDK, run this from the activated virtual environment:

```sh
python -m tests.e2e.check_mcp https://twiggy-genie-694372807258.asia-south1.run.app
```

| Stage | Tools | Client responsibility |
|---|---|---|
| Discover | `search_restaurants`, `get_menu` | Display eligible items and ask about ambiguous choices. |
| Select | `add_to_cart`, `view_cart` | Use catalogue IDs and show the updated total. |
| Approve | `preview_order`, `place_order` | Show the full bill. Wait for consent before sending the ID. If the result is `CONFIRM_AGAIN`, ask again and use the replacement ID. |
| Follow up | `track_order`, `cancel_order` | Choose the correct delivery from the user's own orders. |

Remote clients must collect human consent. A valid bearer identifies the session; it does not prove that the customer approved a purchase. [Tool arguments and HTTP equivalents](documentation/api.md)

## Tests and evaluation

Run with the virtual environment's Python and installed Chrome. The full command starts a temporary loopback service, executes the checks, restarts the server and writes `reports/<UTC-run>/summary.json`. It uses disposable data.

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m scripts.verify --full
```

| Evidence | Result |
|---|---|
| [Hosted sample evaluation](metrics/cloud-4.5.0.json) | **35/40** tasks (87.5%); **0** detected constraint violations |
| Hosted response time | 154 ms mean, 173 ms p95, 3.73 tool calls per turn |
| [Local checks](metrics/local-4.5.0.json) | 79 tests passed; 105/105 multi-turn journeys across 238 turns |
| Hosted browser and MCP | Checkout, streaming status, group ordering, workspace isolation, sound controls and all eight tools passed |
| Model API spend | $0, excluding cloud infrastructure |

**What missed?** Three requests received safe refusals and two received alternatives. The Pune office request combined an unavailable dish and an insufficient budget. Two cities lacked eligible chicken biryani and two lacked open dessert kitchens. The evaluator counts these as misses rather than rewarding a substitute as an exact match. [Case IDs and methodology](metrics/README.md) · [Test map](documentation/tests.md)

To reproduce the hosted sample run separately, use `python -m evaluations.samples https://twiggy-genie-694372807258.asia-south1.run.app --json reports/samples.json`. The supplied samples and authored journeys do not establish hidden-test accuracy.

## Repository map

| Location | Responsibility |
|---|---|
| `app.py`, `twiggy/` | ASGI entry, API, shared MCP registry, transactions and commerce |
| `twiggy/agent/`, `twiggy/routes/` | Language, search, cart planning, groups and workspaces |
| `static/`, `model/`, `data/` | Browser assets, local encoder and original competition catalogue |
| `tests/`, `evaluations/`, `metrics/` | Unit, integration and browser checks, HTTP evaluators, measured evidence |
| `scripts/`, `deploy/cloud-run/` | Verification, packaging and cloud templates |
| `documentation/` | Product, design decisions, operations and competition material |

## Deployment status

The [Mumbai service](documentation/operations/cloud-run.md) uses Firestore checkpoints of the SQLite transaction state. Session, cart, order and consumed approval persistence were verified across Cloud Run revisions. The service scales to zero, so a first visit can be slower. This is a single-writer simulator with a [32 MiB logical store](documentation/decisions/001-storage.md). Use fictional details. Menu labels cannot establish cross-contact safety or verify recipe changes.

## AI usage log and assets

An AI coding assistant helped with architecture, application code, tests, debugging, metrics, hosting and documentation. The runtime encoder supports intent and retrieval; it is not a generative LLM. The [versioned AI usage log](documentation/ai-usage.md) records the work and image sources. The original [catalogue](data/twiggy_genie_v1/README.md), [MiniLM model and licence](model/README.md) and [DM Sans licence](static/OFL.txt) are included.

Git history begins with the v4.1.1 source import. Earlier development is described in the AI usage log.

[Engineering handbook](documentation/README.md) · [Contributing](CONTRIBUTING.md) · [Competition requirements](documentation/submission/requirements.md) · [Walkthrough](documentation/submission/walkthrough.md)
