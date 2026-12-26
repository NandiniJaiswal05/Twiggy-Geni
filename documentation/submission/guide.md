# Twiggy Genie · India AI Open Round 2 · AI Engineer (Build)

- **Public repository:** https://github.com/NandiniJaiswal05/Twiggy-Geni
- **Application base URL:** https://twiggy-genie-694372807258.asia-south1.run.app
- **MCP endpoint:** `https://twiggy-genie-694372807258.asia-south1.run.app/mcp`

## Portal description (three lines, under 600 characters)

```text
Twiggy Genie lets customers find food, share a group basket and track simulated deliveries in web chat or through an MCP assistant.
FastAPI, SQLite, local MiniLM and eight authenticated MCP tools enforce diet, allergens, budgets and expiring checkout approvals.
Next I’d improve mixed-language conversations and measure how often customers accept safe alternatives when a dish is unavailable.
```

## Before entering links

1. Review the [architecture](../architecture.md), [AI usage log](../ai-usage.md) and [walkthrough](walkthrough.md). Run `python -m scripts.verify --full` from the extracted project with the dependencies in the README, Playwright and Chrome.
2. Verify a fresh clone from the public repository. Check that the model, licences, `.env.example`, original dataset, tests and docs are included. Keep local databases, secrets, previous archives, raw reports and virtual environments private. This repository starts with the latest source import. Earlier local versions are described in the AI usage log.
3. Review the [storage decision](../decisions/001-storage.md) and [Cloud Run record](../operations/cloud-run.md). Keep the service available through 31 January. Restart persistence passed across revisions.
4. Open **https://twiggy-genie-694372807258.asia-south1.run.app** in a private window. Verify `/health` says `4.5.0`, create a guest, review a meal, type `track` in chat to see the simulated map and partner card, open **Sound & mood** to try Calm, Energetic or Focus, open **Deliveries & live map**, and try **Order together & split bill** in a workspace. Test group links on a second device. Check voice permissions on a physical device.
5. From a separate network, run `python -m tests.e2e.check_mcp https://YOUR-HOST` and `python -m evaluations.samples https://YOUR-HOST`. Check fresh tokens via `POST /api/eval/token` and Streamable HTTP at `/mcp` using [the connection guide](../api.md). Use disposable test profiles. Do not publish tokens.
6. Submit the public repository URL, public app base URL and your reviewed three lines via the [participant portal](https://placement.acciojob.com/aiopen/). Confirm the current deadline there and check both links before they lock. The participant completes the personal declaration and walkthrough.

## Walkthrough prompts

- **Why an approval ID?** The server compares the user's current cart to a single-use, expiring snapshot. Over ₹2,000, it rotates the ID and requires another approval. A remote assistant must collect the human's consent.
- **When does Genie ask?** “Dosa or idli” asks for a choice. “Order a dosa” can prepare a bill. Only an explicit affirmative after a current preview can place it.
- **What failed?** Previously, adding another dosa after a ₹300 limit could make a ₹544 bill. Cart-level rules now block this. For unavailable chicken biryani in Pune, a related dish requires a new selection and does not earn an exact-order pass.
