# Twiggy Genie · 4.1.1

**[Open the live Cloud Run demo](https://twiggy-genie-694372807258.asia-south1.run.app)** · [Health](https://twiggy-genie-694372807258.asia-south1.run.app/health)

Order simulated meals in web chat or through an authenticated MCP client. Both use the same eight commerce operations, 120 restaurants and 3,000 dishes across six cities. Local MiniLM embeddings match cravings to menu items. The server checks availability, diet, allergens, prices and consent.

[Documentation](documentation/README.md) · [Architecture](documentation/architecture.md) · [API & MCP](documentation/api.md) · [Measured results](metrics/README.md) · [Submission](documentation/submission/guide.md)

## Start locally

Use Python 3.11 from the extracted root. PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app:app --port 8090
```

On Linux or macOS use `python3.11 -m venv .venv` and replace `.\.venv\Scripts\python` with `.venv/bin/python`. Open **http://127.0.0.1:8090**. No model API key or payment account is required. The default local database is `twiggy.db`. See [settings](documentation/variables.md) before changing environments.

**Test login:** use a private window to get a new authenticated guest. For returning access or group orders, choose **Sign in → Create an account**, supply a unique fictional email and disposable password, then sign out and back in. Registration copies preferences, not previous guest orders.

**Try it:** set Pune, vegetarian, ₹500. Ask `its rainy what i should order` → `no peanuts` → `anything cheaper?` → `first`. A selection prepares a bill. Only an explicit yes after a valid preview can place an order in chat. Totals above ₹2,000 require a second approval. See [more examples](documentation/product/guide.md).

## Connect an MCP client

Create a test bearer with `POST /api/eval/token` on the same host. Use Streamable HTTP at `https://twiggy-genie-694372807258.asia-south1.run.app/mcp` with `Authorization: Bearer <token>`. See the [request example and tool contracts](documentation/api.md). Remote clients must collect human consent before using a confirmation ID.

## Tests and evaluation

Run with the virtual environment's Python and installed Chrome. The full command starts a temporary loopback service, executes the checks, restarts the server and writes `reports/<UTC-run>/summary.json`. It uses disposable data.

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m scripts.verify --full
```

The [hosted evaluation](metrics/cloud-4.1.1.json) shows **35/40** supplied scenarios with **zero detected violations**. The [local suite](metrics/local-4.1.1.json) passed **105/105** authored journeys and **77 tests**. [Scoring and five misses](metrics/README.md) explain what these checks measure. Hidden grading is unknown.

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

The [Mumbai service](documentation/operations/cloud-run.md) uses Firestore checkpoints of the SQLite transaction state. Session, cart, order and consumed approval persistence were verified across Cloud Run revisions. This is a bounded competition simulator, with a 32 MiB logical store. Use fictional details.

## AI usage log and assets

An AI coding assistant helped with architecture, application code, tests, debugging, metrics and documentation. The local encoder supports intent and retrieval; it is not a generative LLM. See the [versioned AI log and asset sources](documentation/ai-usage.md). Review and understand the implementation before presenting it.
