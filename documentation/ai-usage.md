# AI usage log and assets

For 4.2.0 the assistant added owner-scoped synthetic delivery partner details, a simulated live timeline, persisted customer instructions and in-app delivery messages, plus a responsive navigation drawer with order history, account, preferences, workspaces and help surfaces. It added browser and API regressions for the new journey.

For 4.3.0 it added a key-free simulated delivery map and a workspace contribution ledger with owner-only combined-cart import and split estimates. The browser and integration suites cover the common order path.

For 4.4.0 it made tracking a chat-native interaction: tracked orders show a bold order number, inline map, simulated status and dummy partner card with map/message actions. The delivery browser regression now exercises that path.

For 4.5.0 it composed three original browser-local Web Audio loops—Calm, Energetic and Focus—with explicit play/pause, volume and mode controls. No external music files or autoplay are used.

For GitHub publication, the assistant prepared the 4.1.1 source import, checked the file list against the tested package, selected screenshots from synthetic browser sessions and expanded the README. The Git history starts with this version; the earlier work below took place before the repository was initialized.

For 4.1.1 the assistant implemented Firestore persistence, prepared a restricted service identity, deployed the approved Cloud Run demo, tested the public ordering and MCP endpoints, and verified saved state across revisions. It corrected the initial group-order button visibility during account loading.

For 4.1.0 the assistant reorganized Python modules and tests, added JSON measurements and opt-in request logs, and prepared local-only container and cloud templates. The owner selected local preparation; there was no cloud deployment.

For 4.0.1 the assistant reproduced the Pune rain suggestion from a screenshot, separated rainy-day picks from general comfort food and added checks for serving counts, exclusions, interrupted approval and the displayed recommendation.

For 4.0 the assistant implemented catalogue-based alternatives, Hinglish refinements, personal recommendation prompts, rate limits, response recovery and outcome reporting. It added isolated restart checks and exercised SDK, Inspector and browser flows. Paid model calls are not used; the user reviews and explains the project.

An AI coding assistant reviewed the brief, generated the backend, UI, tests and documentation, ran local checks, diagnosed SQLite concurrency and integrated the [bundled MiniLM encoder](../model/README.md). Review and understand the implementation before presenting it; record further assistance here.

For 3.5 the assistant reproduced multi-turn failures, implemented order-scoped constraints, group drafts, favourites and language handling, and added the independent dialogue checks. Review the trade-offs and approval boundary in architecture.md before submitting.

The official `twiggy_genie_v1` dataset retains the original IDs. DM Sans is bundled with its OFL license. Illustrative food photos: Unsplash [curry](https://images.unsplash.com/photo-1603894584373-5ac82b2ae398), [dosa](https://images.unsplash.com/photo-1668236543090-82eba5ee5976), [brownie](https://images.unsplash.com/photo-1606313564200-e75d5e30476c).
