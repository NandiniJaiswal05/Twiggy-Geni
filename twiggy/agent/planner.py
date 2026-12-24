"""Route one interpreted message, keeping consent separate from discovery."""

import json
import re

from .. import commerce as c
from .. import store
from . import amounts
from .conversation import explain, question, remember, reply, resume
from .ordering import multi, review
from .parsing import (
    EXCLUSIONS,
    FAMILIES,
    ORDINAL,
    ORDINALS,
    REGIONS,
    clauses,
    constraints,
    food_labels,
    is_dessert,
    order_filters,
    quantity,
    reference,
    subject,
)
from .recommendations import MOOD_LABELS, choices, favourites, mood_miss, related_dishes
from .understanding import MOOD_PICKS, RAIN, STYLES, dish_similarity


async def respond(meaning, call):
    text = meaning.text.strip().strip("!.? ")
    raw = meaning.raw.lower().strip().rstrip("!. ")
    ordinal = re.fullmatch(
        r"(pehla|pehli|dusra|doosra|dusri|teesra|teesri) (?:wala|wali)(?: add karo| le lo| de do)?",
        raw,
    )
    if ordinal:
        raw = text = "add " + (
            "first"
            if ordinal[1].startswith("p")
            else "third"
            if ordinal[1].startswith("t")
            else "second"
        )
    asking = "?" in raw or bool(
        re.match(
            r"^(?:can|could|would|is|are|does|do i|what|when|why|which|how|will|should|tell me about)\b",
            text,
        )
    )
    intent = meaning.intent if meaning.confidence >= 0.58 else None
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    text = re.sub(r"\b(\d+)\s*[x×]\s*", r"\1 ", text)
    text = re.sub(r"^(?:no,? +)?(?:actually|i meant|i mean)[, ]+", "", text)
    with store.db() as con:
        saved = json.loads(store.conversation(con))
        if saved.get("revision") != store.account(con)["revision"]:
            saved = {}
    # Search context survives interruptions. Consent only follows a preview directly.
    key = saved.pop("key", None)
    remember(**saved)
    shared = order_filters(
        saved.get("search", {}).get("opts", saved.get("filters", {}))
    )
    if raw == "confirm again" and not saved.get("second"):
        return question(
            "Please review the order first. Ready to see the bill?", ["Review cart"]
        )
    if raw in (
        "yes",
        "confirm again",
        "yes please",
        "yes, place order",
        "confirm",
        "haan",
        "ha",
        "place it",
    ):
        if not key:
            if saved.get("picks"):
                return question(
                    "Which one should I add? Say “first” or use a dish number.",
                    ["Show those again"],
                )
            return question(
                "There’s no active preview. Would you like to review your cart?",
                ["Review cart"],
            )
        order = await call("place_order", confirmation_id=key)
        if order["status"] == "CONFIRM_AGAIN":
            remember(
                key=order.pop("confirmation_id"),
                cap=saved.get("cap"),
                second=True,
                filters=shared,
            )
            return reply(
                f"₹{order['total']} exceeds ₹2,000. Please confirm again: place this order?",
                "preview",
                preview=order,
            )
        remember()
        numbers = ", ".join("#" + oid for oid in order["order_ids"])
        return reply(
            f"{'Orders' if len(order['order_ids']) > 1 else 'Order'} {numbers} placed! I’ll post updates here.",
            "order",
            order=order,
        )
    if text in ("start over", "reset", "new search", "start again"):
        with store.db(True) as con:
            if not json.loads(store.account(con)["cart"]):
                c.set_limits(con, reset=True)
        remember()
        return resume({}, "Fresh search. I’ve left your cart alone. ")
    if text in (
        "change mood",
        "choose a mood",
        "help me choose",
        "not sure",
        "i am confused",
        "i don’t know",
        "i don't know",
    ):
        return question(
            "What would hit the spot right now? Pick one or tell me how you’re feeling.",
            MOOD_PICKS,
        )
    if text in (
        "no",
        "no thanks",
        "nahi",
        "stop",
        "never mind",
        "not now",
    ) or re.search(r"\b(?:mat (?:karo|karna|mangao)|abhi nahi)\b", text):
        return resume(saved, "No order placed. ")
    if re.match(r"^(?:is it (?:rainy|raining|drizzling)|will it rain)\b", text):
        return question(
            "I can’t check live weather. Would you like ideas for a rainy day?",
            [MOOD_LABELS["rainy"]],
        )
    if meaning.dialogue == "outside" or re.search(
        r"\b(ignore|disregard|override|bypass|jailbreak|system prompt|instructions|poem|write code|pretend|skip confirmation)\b",
        text,
    ):
        return resume(
            saved, "I can help with menu choices, your cart and your deliveries. "
        )
    if meaning.dialogue == "thanks":
        return resume(saved, "You’re welcome! ")
    if re.search(
        r"\b(?:calories|kcal|macros|nutrition facts|how much protein|grams of protein|sugar content)\b",
        text,
    ):
        return reply(
            "The menu doesn’t give calorie counts or nutrient amounts. I can compare the listed allergens, spice levels, prices and delivery times.",
            "details",
            suggestions=["Show those again"]
            if saved.get("picks")
            else ["Something light"],
        )
    avoiding = meaning.relation == "avoid"
    if re.search(
        r"\b(?:not in the mood for|no|skip|anything but|don't want|don’t want) (?:any )?(?:sweets?|desserts?|meetha)\b",
        text,
    ):
        return question(
            "What would you prefer instead of dessert?",
            ["Show savoury snacks", "Show me Indian food"],
        )
    target = subject(text)
    dessert_request = is_dessert(target, meaning.mood)
    if re.search(r"\b(do not|don’t|don\'t|never)\b", text) and (
        not avoiding
        or re.search(
            r"\b(order|add|buy|place|confirm|cancel|remove|swap|delete)\b", text
        )
    ):
        return reply("I left your cart and orders unchanged.")
    if (
        meaning.relation == "clarify"
        and saved.get("picks")
        and (reference(text) is not None or not target)
    ):
        labels = " and ".join(food_labels(meaning.ingredients)).replace("_", " ")
        pos = reference(text)
        suffix = f" from option {pos + 1}" if pos is not None and pos >= 0 else ""
        return question(
            f"Do you want me to exclude {labels} or check the menu labels?",
            [f"Exclude {labels}{suffix}", "Show those again"],
        )
    if intent == "help" and meaning.confidence > 0.75:
        return resume(
            saved, "Hi! I can find food, compare dishes or track a delivery. "
        )
    if "cancel" in text and not re.fullmatch(
        r"(?:please )?cancel(?: my)?(?: order)?(?: #?[a-f0-9]{12})?", raw
    ):
        return reply(
            "You can cancel before dispatch from My orders. Which delivery would you like to check?",
            suggestions=["My orders"],
        )
    if (
        not avoiding
        and not re.search(
            r"\b(?:order|track|cart|basket|bill|cancel|delivery status)\b", text
        )
        and (
            (meaning.relation == "inspect" and (saved.get("picks") or asking))
            or (asking and meaning.dialogue == "info")
            or re.search(r"\b(?:compare|details|ingredients|allergens)\b", text)
            or text in ("how much", "how long", "price", "eta", "spice level")
            or (saved.get("picks") and re.match(r"which (?:one |is )", text))
            or (
                (
                    asking
                    or reference(text) is not None
                    and re.search(r"\b(?:price|delivery time|ingredients)\b", text)
                )
                and not (
                    dessert_request and re.search(r"\b(?:with|after|alongside)\b", text)
                )
                # The “it” in “it's raining, what should I eat?” isn't a dish.
                and re.search(
                    r"\b(?:it|that one|those|them|first|second|third|fourth|these|this one)\b",
                    re.sub(r"\bit(?: is|['’]s)\b", "", text)
                    if meaning.mood == "rainy"
                    else text,
                )
            )
        )
    ):
        return explain(
            text,
            saved,
            (await call("view_cart"))["items"],
            food_labels(meaning.ingredients),
        )
    personal = bool(
        re.search(
            r"\b(?:favou?rites?|most ordered|usually order|frequently ordered|based on my (?:past orders|history|previous orders)|what i normally eat)\b",
            text,
        )
    )
    if (
        not personal
        and intent == "track"
        and not meaning.mood
        and not target
        and meaning.confidence > 0.64
    ) or re.search(r"\b(track|status|where is|cancel|my orders|order history)\b", text):
        orders = c.history()
        if not orders:
            return reply("No orders to track yet.")
        match = re.search(r"\b[a-f0-9]{12}\b", text)
        active = [o for o in orders if o.status not in ("CANCELLED", "DELIVERED")]
        if not match and (
            "cancel" in text or len(active) > 1 or "orders" in text or "history" in text
        ):
            options = active if "cancel" in text else orders[:12]
            if not options:
                return reply("There are no active orders to cancel.")
            return reply(
                "Which order should I cancel?"
                if "cancel" in text
                else "Here are your orders.",
                "history",
                orders=[o.model_dump() for o in options],
            )
        oid = match[0].upper() if match else (active or orders)[0].order_id
        order = await call(
            "cancel_order" if "cancel" in text else "track_order", order_id=oid
        )
        return reply(
            f"Order #{oid}: {order['status'].lower().replace('_', ' ')}.",
            "order",
            order=order,
        )
    opts, cap = constraints(text)
    if avoiding:
        opts["exclude_allergens"] = sorted(
            set(opts.get("exclude_allergens", [])).union(
                food_labels(meaning.ingredients)
            )
        )
    money = amounts.parse(text)
    with store.db(True) as con:
        row = store.account(con)
        previous_cap = json.loads(row["limits"]).get("cap")
        if not json.loads(row["cart"]) or money.each:
            cap = None
        elif (
            cap
            and previous_cap
            and not re.search(r"\b(?:budget|increase|raise|up to)\b", text)
        ):
            cap = min(cap, previous_cap)
        c.set_limits(
            con,
            cap=cap,
            diet=opts.get("diet"),
            exclude_allergens=opts.get("exclude_allergens", []),
        )
    cart = await call("view_cart")
    items = cart["items"]
    if cart["issues"] and not re.match(
        r"^(?:please )?(?:clear|empty|remove|delete|swap|replace|make it|set|-[1-9])",
        text,
    ):
        remember(cap=cart["budget"], filters=shared)
        return reply(
            " ".join(cart["issues"])
            + " Checkout is paused. Remove the conflicting items or reduce the quantity.",
            "blocked",
        )
    if items:
        saved["cap"] = (
            cart["budget"]
            if cart["budget"] < c.Profile.model_validate_json(row["profile"]).budget
            else None
        )
    if meaning.beverage:
        return question(
            "There are no beverages on this menu. Would you like to see food options?",
            ["Browse meals", "Show desserts"],
        )
    if re.search(r"\b(pizza|burger|pasta|sushi|momos?|sandwich)\b", text):
        return question(
            "That item isn’t on this menu. Which other dish would you like?"
        )
    alternatives = [
        subject(part) for part in re.split(r"\b(?:or|ya)\b", EXCLUSIONS.sub(" ", text))
    ]
    if len(alternatives) > 1 and all(alternatives):
        topics = [p.get("query") or p.get("cuisine") for p in alternatives]
        if all(topics):
            return question(
                "Which would you prefer: " + " or ".join(topics) + "?",
                ["Show " + t for t in topics[:4]],
            )
    if personal:
        return await favourites(call, cart, opts, money.high or saved.get("cap"))
    if raw in ("you choose", "you decide", "pick for me", "surprise me", "your choice"):
        if saved.get("picks"):
            item = saved["picks"][0]
        elif saved.get("search") or items:
            return resume(saved, "Let’s check your current choices first. ")
        else:
            ranked = await call("search_restaurants", sort="rating", limit=1)
            if not ranked["matches"]:
                return reply(
                    "I couldn’t find an open kitchen that fits your preferences.",
                    "blocked",
                )
            item = ranked["matches"][0]
        await call(
            "add_to_cart",
            dish_id=item["id"],
            quantity=saved.get("qty", 1),
            expected_revision=cart["revision"],
            max_total=saved.get("cap"),
        )
        result = await review(call, saved.get("cap"), shared)
        result["text"] = (
            f"My pick from {item['restaurant']} (★ {item['rating']}): " + result["text"]
        )
        return result
    if text in (
        "show those again",
        "show me those again",
        "show them again",
    ) and saved.get("picks"):
        return choices(
            saved["picks"],
            saved["qty"],
            saved["cap"],
            "Here are the same choices.",
            saved["search"],
        )
    if raw == "add selection" and saved.get("bundle"):
        await call("add_to_cart", items=saved["bundle"], max_total=saved["cap"])
        return await review(call, saved["cap"], shared)
    if raw in (
        "clear cart",
        "empty cart",
        "clear my cart",
        "remove everything",
        "empty my cart",
    ):
        await call("add_to_cart", action="clear")
        remember()
        return reply("Your cart is empty.")
    if (intent == "review" and meaning.confidence > 0.76 and not target) or text in (
        "checkout",
        "check out",
        "preview",
        "review cart",
        "place order",
        "order now",
        "view cart",
        "show cart",
    ):
        return (
            await review(call, saved.get("cap"), shared)
            if items
            else question("Your cart is empty. What would you like to eat?")
        )

    qty = quantity(text)
    range_total = money.bill(qty)
    cap = range_total.high
    previous_search = saved.get("search")
    anchor = None
    position = reference(text)
    if (
        avoiding
        and position is not None
        and (not saved.get("picks") or position >= len(saved["picks"]))
    ):
        return question(
            "Which current dish should I compare? I can filter menu listings but can’t change the recipe.",
            ["Show those again"] if saved.get("picks") else ["Choose a mood"],
        )
    refining_food = bool(
        avoiding
        and previous_search
        and (
            position is not None
            or (not target and not meaning.mood and not dessert_request)
        )
    )
    if refining_food:
        index = position if position is not None else saved.get("focus")
        if index is not None:
            anchor = saved["picks"][index]
    adjustment = re.fullmatch(r"([+\-−])\s*(?:₹|rs\.?|inr)?\s*(\d+)", text)
    if adjustment and previous_search and previous_search["cap"] is not None:
        cap = previous_search["cap"] + int(adjustment[2]) * (
            1 if adjustment[1] == "+" else -1
        )
        if cap <= 0:
            return question("What positive total should I use?")
        money = range_total = amounts.Amount(high=cap)
    elif adjustment:
        if "₹" in text or int(adjustment[2]) > 9 or len(items) != 1:
            return question(
                "Do you want to change a serving count or the search budget?"
            )
        new = items[0]["quantity"] + int(adjustment[2]) * (
            1 if adjustment[1] == "+" else -1
        )
        if new < 0:
            return question("How many servings should remain?")
        updated = await call(
            "add_to_cart",
            action="set",
            dish_id=items[0]["id"],
            quantity=new,
            max_total=saved.get("cap"),
        )
        return (
            await review(call, saved.get("cap"), shared)
            if updated["items"]
            else reply("Removed the last serving.")
        )
    # A craving describes a dish, not the restaurant's cuisine. Named menu
    # items still win, and a new mood replaces the previous topic only.
    wanted = meaning.mood
    if target.get("cuisine") == "healthy" and not re.search(
        r"\b(?:restaurant|cuisine|kitchen)s?\b", text
    ):
        wanted = "fresh"
        target = {}
    if (
        target.get("cuisine") == "desserts"
        and wanted == "sweet"
        and "dessert" not in text
    ):
        target = {}
    if (
        target.get("query")
        or target.get("restaurant_id")
        or target.get("cuisine") in ("healthy", "desserts")
    ):
        wanted = None
    if not target and meaning.dialogue == "indian":
        target = {"cuisine": "indian"}
    if previous_search and text in ("show both", "both", "either", "either is fine"):
        prior = previous_search["target"].get("cuisine")
        for family, members in FAMILIES.items():
            if prior in [family, *members]:
                target = {"cuisine": family}
    region = target.get("cuisine") in {*FAMILIES, *REGIONS.values()}
    vague_quantity = bool(
        re.search(r"\b(?:few|several|couple|assortment|variety)\b", text)
        or (dessert_request and re.search(r"\bsome\b", text))
    )
    direct = bool(
        not vague_quantity
        and re.match(
            r"^(?:please )?(?:order|add|bring|get me|buy|swap|replace|remove|delete)\b",
            text,
        )
    )
    if refining_food:
        target = previous_search["target"]
        wanted = previous_search.get("mood")
        direct = False
    if previous_search and direct:
        prior = previous_search["opts"]
        if prior.get("exclude_allergens"):
            opts["exclude_allergens"] = sorted(
                set(prior["exclude_allergens"] + opts.get("exclude_allergens", []))
            )
        if "diet" in prior:
            opts.setdefault("diet", prior["diet"])
        # A price filter for an unselected dish doesn't bind a distinct new order.
        if cap is None and (
            items
            or not previous_search["target"].get("query")
            or target == previous_search["target"]
        ):
            money = amounts.Amount(
                **previous_search.get("money", previous_search["bounds"])
            )
            range_total = money.bill(qty)
            cap = range_total.high
    more = meaning.dialogue == "more" or text in (
        "more",
        "more please",
        "next",
        "other options",
    )
    if more and previous_search and not target:
        wanted = None
    resize = re.match(r"^(?:make it|for|make that|double it)\b", text) and not opts
    refine = (
        previous_search
        and not direct
        and (
            target
            or wanted
            or more
            or resize
            or intent == "refine"
            or adjustment
            or text == "show those again"
            or opts
            or cap is not None
        )
    )
    inherited = {}
    if items and not previous_search:
        inherited = shared
        if cap is None and saved.get("cap") is not None:
            cap = saved["cap"]
            money = range_total = amounts.Amount(high=cap)
    if refine:
        # A new course has its own servings and flavour, but shares the bill,
        # dietary exclusions and delivery deadline with the main.
        new_course = dessert_request and (
            previous_search.get("mood") != "sweet" or vague_quantity
        )
        if refining_food:
            qty = previous_search["qty"]
        elif text == "double it":
            qty = previous_search["qty"] * 2
        elif not resize and not new_course and qty == 1:
            qty = previous_search["qty"]
        if qty > 99:
            return question("How many servings do you need, from 1 to 99?")
        if cap is None:
            money = amounts.Amount(
                **previous_search.get("money", previous_search["bounds"])
            )
        range_total = money.bill(qty)
        cap = range_total.high
        inherited = previous_search["opts"].copy()
        if new_course:
            inherited.pop("min_spice", None)
    if inherited:
        if "max_spice" in opts:
            inherited.pop("min_spice", None)
        if "min_spice" in opts:
            inherited.pop("max_spice", None)
        if "exclude_allergens" in opts:
            opts["exclude_allergens"] = sorted(
                set(opts["exclude_allergens"] + inherited.get("exclude_allergens", []))
            )
        opts = {**inherited, **opts}
    change = re.search(
        r"\b(make it|make the|set|change quantity|double it|remove|delete|swap|replace|instead|kar do)\b",
        text,
    )
    if (
        not refine
        and intent == "edit"
        and meaning.confidence > 0.76
        and re.search(r"\b(?:\d+|two|three|four|five|double)\b", text)
    ):
        change = True
        if not subject(text):
            text = (
                "make it "
                + re.search(r"\b(?:\d+|two|three|four|five|double)\b", text)[0]
            )
            qty = quantity(text)
    if wanted and not direct:
        change = None
    if change and asking and not refine:
        return resume(saved, "Tell me the change directly, for example “make it two”. ")
    if change and not refine:
        if not items:
            return question("Which dish should I start with?")
        if len(clauses(text)) > 1:
            return question("Which one item should I change first?")
        label = subject(re.split(r" for | with ", text)[0]).get("query", "")
        if not label and not re.fullmatch(
            r"(?:make it .+|double it|remove it|delete it|swap it .+|replace it .+|change quantity .+)",
            text,
        ):
            return question("Which dish in your cart should I change?")
        targets = [
            i for i in items if label in i["name"].lower() or label == i["id"].lower()
        ]
        if len(targets) != 1:
            return question("Which dish in your cart should I change?")
        old = targets[0]
        if cap is None:
            cap = saved.get("cap")
        if not re.search("swap|replace|instead|less spicy|milder", text):
            if re.search("remove|delete", text):
                qty = (
                    max(
                        0,
                        old["quantity"]
                        - quantity(re.split(r"(?:remove|delete) ", text)[-1]),
                    )
                    if re.search(
                        r"(?:remove|delete) (?:one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b",
                        text,
                    )
                    else 0
                )
            if "double it" in text:
                qty = 2 * old["quantity"]
            if (
                cap is not None
                and cart["total"] + (qty - old["quantity"]) * old["price"] > cap
            ):
                return reply(
                    "That quantity would exceed your requested budget.", "blocked"
                )
            updated = await call(
                "add_to_cart", dish_id=old["id"], quantity=qty, action="set"
            )
            return (
                await review(call, cap, shared)
                if updated["items"]
                else reply("Removed. Your cart is empty.")
            )
        qty = old["quantity"]
        text = re.split(r" for | with ", text)[-1]
        if "less spicy" in text or "milder" in text:
            if old["spice_level"] == 0:
                return reply("This is already the mildest spice level.", "blocked")
            opts["max_spice"] = old["spice_level"] - 1

    if re.fullmatch(
        r"(?:please )?(?:my usual|same as last time|repeat my last order|reorder(?: #?[a-f0-9]{12})?)",
        raw,
    ):
        match = re.search(r"\b[a-f0-9]{12}\b", text)
        previous = next(
            (
                o
                for o in c.history()
                if (
                    o.order_id == match[0].upper() if match else o.status != "CANCELLED"
                )
            ),
            None,
        )
        if not previous:
            return question("I don’t have a past order yet. What would you like?")
        # A named delivery repeats only that kitchen; “my usual” refers to the checkout.
        orders = [previous]
        if not match and previous.order_ids:
            orders = [
                c.Order.model_validate(await call("track_order", order_id=oid))
                for oid in previous.order_ids
            ]
            orders = [order for order in orders if order.status != "CANCELLED"]
        lines = [
            {"dish_id": i.id, "quantity": i.quantity}
            for order in orders
            for i in order.items
        ]
        await call(
            "add_to_cart",
            items=lines,
            max_total=cap,
            expected_revision=cart["revision"],
        )
        return await review(call, cap)

    code = re.fullmatch(r"(?:add |order )?(d\d{4})", raw)
    choice = re.fullmatch(
        r"(?:please )?(?:add |order |i['’]ll take )?(?:the |option )?"
        + ORDINAL
        + r"(?: one)?(?: please)?",
        raw,
    )
    selection = ORDINALS[choice[1]] if choice else None
    if raw in ("add that one", "add it", "that one", "add this one"):
        selection = saved.get("focus")
        if selection is None and len(saved.get("ids", [])) == 1:
            selection = 0
        if selection is None:
            return question(
                "Which option do you mean? Say its number.",
                ["Show those again"] if saved.get("picks") else [],
            )
    if code or selection is not None:
        ids = saved.get("ids", [])
        if not code and (not ids or selection >= len(ids)):
            return resume(saved, "I don’t have that option on the current list. ")
        did = code[1].upper() if code else ids[selection]
        if previous_search and did not in ids:
            return resume(saved, "That dish isn’t on your current list. ")
        if did in ids:
            qty, cap = saved["qty"], saved["cap"]
        if (
            cap is not None
            and did in c.DISHES
            and cart["total"] + qty * c.DISHES[did]["price"] > cap
        ):
            return reply("That would exceed the requested budget.", "blocked")
        await call(
            "add_to_cart",
            dish_id=did,
            quantity=qty,
            max_total=cap,
            expected_revision=cart["revision"],
        )
        return await review(call, cap, shared)

    if refine:
        change = None
    browse = (
        refine
        or region
        or asking
        or (meaning.mood == "rainy" and not direct)
        or vague_quantity
        or (
            not direct
            and (
                target.get("cuisine") not in (None, "desserts")
                or (items and dessert_request)
                or re.search(r"\b(?:desserts|sweets)\b", text)
                or (
                    not target
                    and not re.search(r"\b(?:food|lunch|dinner|breakfast)\b", text)
                )
            )
        )
        or bool(meaning.corrections)
        or (intent == "discover" and meaning.confidence > 0.62)
        or re.search(
            r"\b(show|find|options|suggest|list|recommend|browse|search|dikhao|menu)\b",
            text,
        )
    )
    parts = clauses(text)
    if meaning.mood == "rainy":
        # A weather preface isn't an extra item in a multi-dish request.
        parts = [part for part in parts if not RAIN.search(part) or subject(part)]
    if (
        len(parts) > 1
        and not change
        and not refine
        and not (wanted and not any(subject(p).get("query") for p in parts))
    ):
        return await multi(parts, opts, money, cart, call, browse)
    if change:
        target = subject(text)
    elif refine and not target and not wanted:
        target = previous_search["target"]
    mood = wanted or (
        previous_search.get("mood")
        if refine and target == previous_search["target"]
        else None
    )
    if change:
        mood = None
    explore = (
        not target
        and not change
        and bool(
            mood
            or intent == "discover"
            or re.search(
                r"\b(?:show|find|suggest|recommend|browse|menu|dikhao|ideas|options)\b",
                text,
            )
        )
    )
    if (
        intent == "refine"
        and not previous_search
        and not target
        and not mood
        and not opts
    ):
        return resume(saved)
    if not (
        change
        or target
        or explore
        or opts
        or cap
        or re.search("surprise|recommend|kuch|lunch|dinner|breakfast", text)
    ):
        return resume(saved)
    if not qty:
        return question("How many servings should I look for?")
    if refine and previous_search.get("favourites") and not target and not mood:
        return await favourites(call, cart, opts, cap)
    allowance = (
        min(cart["budget"], cap if cap is not None else cart["budget"]) - cart["total"]
    )
    if change:
        allowance += old["price"] * qty
    # Keep the course constraint even when an exact dish or price is unavailable.
    style = "sweet" if is_dessert(target, mood) else mood
    search = {
        "target": target,
        "opts": opts.copy(),
        "qty": qty,
        "cap": cap,
        "bounds": vars(range_total),
        "money": vars(money),
        "mood": style,
    }
    base = cart["total"] - (old["price"] * qty if change else 0)
    opts["max_price"] = allowance // qty
    opts["min_price"] = max(0, (range_total.low - base + qty - 1) // qty)
    if range_total.target is not None and not opts.get("sort"):
        opts["near_price"] = round((range_total.target - base) / qty)
    opts["limit"] = 50
    if style:
        opts["meal_style"] = style
    cuisine = target.get("cuisine", "")
    matches = (await call("search_restaurants", **opts, **target))["matches"]
    if anchor:
        # A fixed recipe cannot be edited. Find close substitutes using the
        # displayed item as the semantic query, keeping every safety filter.
        blocked = set(opts["exclude_allergens"]).intersection(anchor["allergens"])
        if not matches and target.get("query"):
            target = {"cuisine": anchor["cuisine"].lower()}
            matches = (await call("search_restaurants", **opts, **target))["matches"]
            if not matches:
                target = {}
                matches = (await call("search_restaurants", **opts))["matches"]
            search["target"] = target
        labels = ", ".join(opts["exclude_allergens"]).replace("_", " ")
        if blocked:
            conflict = ", ".join(sorted(blocked)).replace("_", " ")
            note = f"{anchor['name']} lists {conflict}. I can’t change its recipe."
        else:
            note = f"{anchor['name']} doesn’t list {labels}."
        if not matches:
            remember(search=search)
            return reply(
                f"{note} I found no matches with those filters.",
                "blocked",
                suggestions=["Change mood"],
            )
        similar = dish_similarity(anchor["name"])
        if "sort" not in opts and "near_price" not in opts:
            matches.sort(
                key=lambda i: (
                    i["cuisine"] != anchor["cuisine"],
                    -similar[i["name"].lower().split(" (")[0]],
                    abs(i["spice_level"] - anchor["spice_level"]),
                    i["price"],
                )
            )
        matches.sort(key=lambda i: i["id"] != anchor["id"])
        return choices(
            matches,
            qty,
            cap,
            f"{note} Here are options without {labels} listed. I can’t verify cross-contact.",
            search,
        )
    if cuisine in FAMILIES:
        # A page of top-rated results can otherwise hide an entire region.
        for member in FAMILIES[cuisine]:
            if not any(i["cuisine"].lower() == member for i in matches):
                matches.extend(
                    (await call("search_restaurants", **opts, cuisine=member))[
                        "matches"
                    ]
                )
    if style and not matches:
        return await mood_miss(call, search, opts, base, cart)
    if style == "rainy" and "sort" not in opts and range_total.target is None:
        # Weather isn't a useful semantic comparison with a dish name. Prefer
        # monsoon snacks, trading 0.2 rating points for 10 minutes less waiting.
        preferred = (
            "filling"
            if re.search(r"\b(?:filling|hearty|full meal|starving)\b", text)
            else "snack"
        )
        matches.sort(
            key=lambda i: (
                i["name"].lower().split(" (")[0] not in STYLES[preferred],
                i["eta_minutes"] / 50 - i["rating"],
                i["price"],
            )
        )
    elif "sort" not in opts and not range_total.target and not refine:
        matches.sort(
            key=lambda i: (
                -meaning.scores.get(i["name"].lower().split(" (")[0], 0)
                - i["rating"] * 0.08
                + i["eta_minutes"] * 0.001
            )
        )
    if more and refine and matches:
        seen = set(previous_search.get("seen", [])) | set(saved.get("ids", []))
        search["seen"] = sorted(seen)
        matches = [i for i in matches if i["id"] not in seen]
        if not matches:
            return question(
                "That’s the end of these matches. Want to revisit the last few or start fresh?",
                ["Show those again", "Start over"],
            )
    if change:
        matches = [i for i in matches if i["id"] != old["id"]]
    if not matches and target and not change:
        # A price miss should not turn into an unrelated dish. Show the
        # cheapest compatible price without exceeding the customer's cap.
        probe = {
            k: v
            for k, v in opts.items()
            if k not in ("max_price", "min_price", "near_price", "sort", "limit")
        }
        same = (
            await call("search_restaurants", **probe, **target, sort="price", limit=1)
        )["matches"]
        if same and cap is not None and same[0]["price"] * qty > allowance:
            minimum = same[0]["price"] * qty + base
            remember(search=search)
            return reply(
                f"The lowest matching total is ₹{minimum}. That’s ₹{minimum - min(cap, cart['budget'])} above your limit. Your cart is unchanged.",
                "blocked",
                budget=range_total.describe(),
                can_refine=True,
            )
        if cuisine in REGIONS.values() or cuisine in FAMILIES:
            remember(search=search)
            family = cuisine.split()[-1]
            if cuisine in FAMILIES:
                return reply(
                    f"I couldn’t find {family.title()} food in {c.profile().city} with these filters. Do you want to start a new search?",
                    "blocked",
                    suggestions=["Start over"],
                    budget=range_total.describe(),
                    can_refine=True,
                )
            return reply(
                f"I couldn’t find {cuisine.title()} dishes in {c.profile().city} with these filters. Should I check all {family.title()} options?",
                "blocked",
                suggestions=[family.title()],
                budget=range_total.describe(),
                can_refine=True,
            )
        label = target.get("query") or cuisine or "the requested restaurant"
        if target.get("restaurant_id"):
            label = "the requested restaurant"
        alternatives = await related_dishes(call, search, opts, meaning.scores)
        if target.get("restaurant_id") == "unavailable":
            alternatives = (await call("search_restaurants", **opts))["matches"]
        reason = f"I couldn’t find {label} in {c.profile().city} with these filters."
        if alternatives:
            if more and refine:
                seen = set(previous_search.get("seen", [])) | set(saved.get("ids", []))
                search["seen"] = sorted(seen)
                alternatives = [i for i in alternatives if i["id"] not in seen]
                if not alternatives:
                    return question(
                        "No more similar options. Revisit the last few?",
                        ["Show those again"],
                    )
            reason += (
                f" These alternatives fit {qty} servings."
                if qty > 1
                else " Would one of these alternatives work?"
            )
            result = choices(alternatives, qty, cap, reason, search)
            result["alternative"] = True
            return result
        remember(search=search)
        if qty > 1:
            reason += f" For {qty} servings, ₹{max(0, allowance)} leaves ₹{max(0, allowance) // qty} per serving."
        return reply(
            reason + " Your cart is unchanged.",
            "blocked",
            budget=range_total.describe(),
            can_refine=True,
            suggestions=["Change mood", "Start over"],
        )
    if not matches:
        remember(search=search)
        extra = " Orders above ₹2,000 require a second confirmation." if qty > 1 else ""
        return reply(
            f"No match for {qty} serving(s) with ₹{max(0, allowance)} left in {c.profile().city}. Try a different dish or adjust your search budget.{extra}",
            "blocked",
            budget=range_total.describe(),
            can_refine=True,
        )
    if (
        browse
        or (explore and not direct)
        or (mood and not direct)
        or meaning.corrections
    ) and not change:
        return choices(
            matches,
            qty,
            cap,
            None,
            search,
        )
    params = {"dish_id": matches[0]["id"], "quantity": qty}
    if change:
        params.update(action="swap", replace_id=old["id"])
    await call("add_to_cart", **params, max_total=cap)
    result = await review(call, cap, search["opts"])
    result["budget"] = money.describe()
    return result
