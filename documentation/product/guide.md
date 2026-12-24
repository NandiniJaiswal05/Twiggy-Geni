# Using Twiggy Genie

## Try the new search

**Unavailable items.** Set Pune, non-veg and ₹500. Try `Chicken biryani for two` → `anything cheaper?`. Genie explains the missing dish and checks chicken or biryani alternatives for two. It waits for a selection. In Mumbai with a vegetarian profile, `a dessert under 150` offers to show compatible snacks. In Hyderabad the same request explains the ₹149 ceiling and the ₹184 minimum for other eligible dishes.

**Rainy days.** Set Pune and ask `its rainy what i should order` or `Baarish ho rahi hai kuch garam khana hai`. Genie suggests local options such as Pav Bhaji, Vada Pav and Medu Vada, explains its first pick and shows the menu price and estimated delivery time. Try `no peanuts` → `anything cheaper?`. The **Rainy day picks** button is also under **Choose a mood**. Weather comes from your message, with no live lookup.

**Context.** Try `zyada spicy nahi aur sasta dikhao` → `dusre wale ka price kitna hai?`. Try `recommend something based on my past orders` after placing simulated orders.

**Order limits.** Try `Order a dosa under ₹300` → `Add another dosa`. The first selection binds the bill to ₹299. Try `Clear cart` → `Order spicy paneer` → `I am allergic to dairy`. The incompatible line stays visible for removal, but checkout pauses and the old approval expires. The cart panel shows the active limits. Clear the cart or complete checkout to end order-level restrictions. Always store lasting allergies in Preferences.

**Conversation.** Try `mujhe kuch teekha chahiye 300 ke andar, bina moongfali ke` → `pehla wala add karo`. A drink request explains that the catalogue has no beverages; `dosa or idli` asks which dish you want. **My orders → Show my favourites** suggests frequently ordered dishes that still fit. It counts non-cancelled deliveries, checks the ten most frequent dish IDs and offers up to three distinct dishes. Selecting one opens a fresh review.

In Bengaluru, try `Show me spicy dishes under ₹500, no peanuts` → `plus few desserts` → `more` → `first`. Genie shows dessert choices without carrying over the main’s spice preference or serving count. It keeps the budget, delivery deadline and exclusions. If a main is already in your cart, the dessert must fit the remaining budget. Asking for a few options leaves the cart alone until you choose.

Try `I got the job! What would you recommend for dinner?` to see celebration picks. Then try `Show me paneer under ₹300` → `Does the second one contain dairy?` → `Can we do that without milk?`. Genie checks the displayed dish and searches for similar options. Chat exclusions apply to this order without editing the saved profile. Menu labels cannot verify cross-contact or recipe changes.

Tap **Choose a mood** or ask `I want to eat something healthy what i can eat now`. Try `no peanuts`, `within 25 minutes`, or **Change mood**. Genie checks open kitchens across cuisines; `now` favours shorter ETAs. The optional `search_restaurants` filter `meal_style` accepts `fresh`, `comfort`, `rainy`, `sweet`, `snack`, `filling`, `breakfast`, `treat` and `bold`. The local encoder matches cravings to examples and `model/meal_styles.json` provides editorial dish categories. These are suggestions by dish type; the catalogue has no verified nutrition values.

In Bengaluru, try `show masla dsoa 300 +/- 50 no peanust`. Check the spelling interpretation, then select **−₹50**, **Cheaper** or **Faster**. Choose a dish before approving the bill. Other examples: `after the gym`, `show me two dosas under ₹300 each`, `show me paneer around ₹250` and `show dosa and gulab jamun under ₹500`. The menu also supports spelling corrections, price and delivery-time filters.

`₹300 ± ₹50` means ₹250–350; `around ₹300` assumes ±10%; `under ₹300` stops at ₹299. Adjusting a search never changes the saved profile limit. A signed amount changes the latest search ceiling. With a single cart item and no active priced search, `+1` or `-1` changes portions. See [Customer research](customer-research.md).

## Try the conversation

**Guided search:** In Bengaluru, try `I want some Indian` → `South please` → `under ₹300` → `no peanuts` → `Is the second one spicy?` → `How much is it?` → `Add that one`. The first turns browse; the last adds the identified dish for review. Try `Show those again`, `More options`, or `Start over` to change direction. The numbered list belongs to this tab and cart revision. After a question interrupts checkout, choose **Review cart** to get a fresh preview before confirming. Put lasting restrictions in Preferences.

1. Choose Bengaluru, Vegetarian, ₹1,200 and peanut avoidance in Preferences.
2. Ask `order spicy paneer`, then `make it two`, then `swap the paneer for something less spicy`. Expand the tool trace to see arguments. Check the bill before saying `yes`.
3. Wait for status changes, or use **My orders**. Orders advance every 20 seconds; cancellation closes at dispatch. Try `my usual` after placing an order.
4. For a large cart, set ₹5,000 and add seven servings of D0001 using MCP. A ₹2,401 order needs two separate confirmations.

## Multiple dishes, orders and workspaces

**Group order by link:** in a registered personal account, select **Group order → Create group link**. Share the one-hour link privately. Friends in the same city sign in, choose items in their own cart, reopen **Group order** and select **Share my items**. This publishes a copy of their entire basket to link holders. Friends can replace or withdraw it. The host chooses **Refresh → Add group items and review**. Import closes the link and appends the shared items once; the host checks the combined bill and approves separately. No payments are split. A new link replaces the old draft. Local links only work on this machine; use separate browser profiles for testing.

- Start with an empty Bengaluru cart. Try `One dosa and a gulab jamun under ₹500`. The planner checks the combined price before adding either dish. For exact selections, **Browse menu** lets you change searches while keeping your quantities. Click a restaurant name to narrow the results.
- Confirm the full bill. Items from one kitchen travel together; each kitchen gets its own order ID. Under **My orders**, track, cancel before dispatch or reorder a single delivery. Reordering adds the lines for review. You can place another order while the first is active.
- Sign in, open **Workspaces**, create a group, reopen Workspaces and create a one-use code (valid one hour). A second registered user can join from another browser. Use **Share dish** on a cart line to publish a suggestion. The recipient can add it to their own cart. Workspace owners see membership emails, not other members’ private orders. Select **Personal** to return to the original cart.
