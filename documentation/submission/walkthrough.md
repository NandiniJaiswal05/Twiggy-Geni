# Round 2 walkthrough practice

## Three-line project description

```text
Twiggy Genie lets people search, edit a cart and track simulated food orders through web chat or an MCP assistant.
FastAPI, SQLite and eight typed MCP tools enforce diet, allergens, spending limits and expiring order confirmations.
Next steps are broader language understanding and better alternatives when a city has no matching dish.
```

## A 20-minute demo

1. **0–3 min:** Show the chat, set Bengaluru, vegetarian, peanut allergy and a ₹1,200 budget. Ask for spicy paneer. Explain that the search result is added to the cart but still needs confirmation.
2. **3–6 min:** Say “make it two” and “swap the paneer for something less spicy”. Expand the trace. Explain why an atomic swap matters: a failed replacement leaves the original cart intact. Say yes and show the live status update.
3. **6–9 min:** Open `twiggy/api.py`. Trace a bearer token through `identity`, then show how `twiggy/mcp_server.py:invoke` calls the same FastMCP registry exposed at `/mcp`. Run `python -m tests.e2e.check_mcp`. Describe the distinction between an MCP tool and the planner that decides which tool to use.
4. **9–13 min:** In `twiggy/commerce.py`, explain `search_restaurants`, `travel`, `build_cart` and `place_order`. Why enforce restrictions twice? A client can skip search and submit a dish ID directly. Why remove descriptions? A restaurant's marketing text must not decide tool execution.
5. **13–16 min:** Show `tests/integration/test_commerce.py`. Explain replay, expiry, ownership checks and the second confirmation for orders above ₹2,000. Explain the SQLite reader/writer regression and WAL fix.
6. **16–20 min:** Show `evaluations/samples.py` and README results. Explain why safe refusals can cost task-success points. Show how MiniLM ranks dishes and why the server computes exact totals independently.

## Version 4 demonstration

From the navigation drawer, open **Deliveries & live map** after checkout. Explain that the partner name, masked phone, vehicle, rating and map marker are synthetic details from the simulated order. Save “leave at reception” and send “I am in the lobby”; refresh the order to show both values remain attached to that owner's delivery. Use **Order history** to reopen the same card after the timeline advances.

In a workspace, have two members share one dish each, then open **Order together & split bill**. Show the contribution lines and split estimate. The workspace owner selects **Add shared items and review bill**, then the ordinary preview and approval flow remains in charge of the final simulated order.

Set Pune, non-veg and ₹500. Ask for `chicken biryani for two`, then `anything cheaper?`. Inspect the real menus, count the servings and show that the cart stays empty until selection. Contrast the exact task score with the response breakdown in `evaluations/samples.py`. Explain why the proxy and per-account rate limits serve different purposes, and how the replay log prevents a second checkout after a dropped reply. Run `python -m tests.e2e.check_recovery` against your local simulation.

## Version 3 demonstration

For 3.5, show a failure the original 40 cases missed. Previously a ₹272 dosa under ₹300 followed by “add another dosa” could produce a ₹544 preview when the profile budget was higher. Explain how search limits become cart constraints, how `current` keeps an incompatible line visible for removal, and why an allergy declaration invalidates an approval. Run `python -m evaluations.dialogues` and contrast its multi-turn checks with the official examples. Then demonstrate **Group order** from two signed-in browsers and explain how a versioned import prevents duplicate additions without granting guests checkout permission.

Ask `show masla dsoa 300 +/- 50`, check the corrections and ₹250–350 range, then select **−₹50**. Show that the menu still contains dosas, the ceiling is now ₹300 and no item has been added. Explain how `understanding.py`, `amounts.py` and the scoped conversation state cooperate. Contrast a semantic request such as `after the gym` with an explicit order.

## Version 2 demonstration

Start with an empty Bengaluru vegetarian cart and say “One dosa and a gulab jamun under ₹500”. Review the two kitchens, confirm and cancel only one delivery. Show that the other keeps progressing. Then sign in, create a workspace, generate an invitation and join from a second account in a separate browser profile. Share a dish and show the recipient's empty cart before they add it. Explain why the server resolves membership rather than trusting an account ID supplied by the client.

## Submission steps

Review the source and verify the flows yourself. Publish the extracted source tree in a public GitHub repository, keeping genuine development history. Follow README deployment instructions, verify in incognito, then provide the repository URL, public app URL and your own three-line description. The portal requires your personal authorship and understanding declaration. Only accept it if accurate.
