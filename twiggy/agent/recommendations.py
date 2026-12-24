"""Filtered alternatives, favourites and presentation of eligible options."""

import re
from collections import Counter

from .. import commerce as c
from . import amounts
from .conversation import question, remember, reply
from .parsing import ENTITY_WORDS, FAMILIES, REGIONS
from .understanding import MOOD_PICKS, STYLES

MOOD_LABELS = {value: label for label, value in MOOD_PICKS.items()}


async def mood_miss(call, search, opts, base, cart):
    """Quote a real alternative limit, but let the customer decide whether to change it."""
    remember(search=search)
    city = c.profile().city
    target = search["target"]
    qty = search["qty"]
    summary = f"I couldn’t find a match for “{MOOD_LABELS[search['mood']]}” in {city} with these filters."
    if search["mood"] == "sweet":
        dish = target.get("query") or (
            "spicy desserts" if "min_spice" in opts else "desserts"
        )
        summary = f"I couldn’t find any {dish} in {city} that fit your filters."
    suggestions = []
    if "max_eta" in opts:
        probe = {
            k: v
            for k, v in opts.items()
            if k not in ("max_eta", "near_price", "sort", "limit")
        }
        later = (
            await call("search_restaurants", **probe, **target, sort="eta", limit=1)
        )["matches"]
        if later:
            eta = later[0]["eta_minutes"]
            summary = f"The quickest match in {city} is {later[0]['name']} at about {eta} min. Would that work instead of {opts['max_eta']} min?"
            suggestions.append(f"Within {eta} minutes")
    if not suggestions and search["cap"] is not None:
        probe = {
            k: v
            for k, v in opts.items()
            if k not in ("max_price", "near_price", "sort", "limit")
        }
        cheapest = (
            await call("search_restaurants", **probe, **target, sort="price", limit=1)
        )["matches"]
        if cheapest:
            total = base + qty * cheapest[0]["price"]
            if search["cap"] < total <= cart["budget"]:
                summary = f"The lowest matching total in {city} is ₹{total}. Would you like to see it?"
                suggestions.append(f"Up to ₹{total}")
    if not suggestions and search["mood"] == "sweet":
        # A change of course needs consent; check real inventory before offering it.
        limit = min(cart["budget"], search["cap"] or cart["budget"])
        summary += f" Your total limit is ₹{limit}."
        snack = (
            await call(
                "search_restaurants", **{**opts, "meal_style": "snack", "limit": 1}
            )
        )["matches"]
        if snack:
            summary += " Would you like to see snacks within the same limit?"
            suggestions.append("Show snacks")
        else:
            other = {
                k: v
                for k, v in opts.items()
                if k
                not in (
                    "meal_style",
                    "sort",
                    "limit",
                    "max_price",
                    "near_price",
                    "min_price",
                )
            }
            floor = (await call("search_restaurants", **other, sort="price", limit=1))[
                "matches"
            ]
            if floor and (total := base + qty * floor[0]["price"]) > limit:
                summary += f" Even the lowest total for other dishes with these filters is ₹{total}."
    return reply(
        summary,
        "blocked",
        budget=amounts.Amount(**search["bounds"]).describe(),
        suggestions=[*suggestions, "Change mood", "Start over"],
    )


async def related_dishes(call, search, opts, scores):
    """Relax the dish name only. Match a requested ingredient, then a cuisine."""
    target = search["target"]
    query = target.get("query", "")
    if target.get("restaurant_id") or re.fullmatch(r"d\d{4}", query):
        return []
    terms = list(dict.fromkeys(w for w in query.split() if w in ENTITY_WORDS))
    found = {}
    if len(terms) > 1:
        for word in terms[:3]:
            rows = (await call("search_restaurants", query=word, field="dish", **opts))[
                "matches"
            ]
            found.update((i["id"], i) for i in rows)
    if not found and query:
        cuisines = {
            c.RESTAURANTS[i["restaurant_id"]]["cuisine"]
            for i in c.DISHES.values()
            if query in i["name"].lower()
        }
        for cuisine in sorted(cuisines)[:2]:
            rows = (await call("search_restaurants", cuisine=cuisine, **opts))[
                "matches"
            ]
            found.update((i["id"], i) for i in rows)
    result = list(found.values())
    if opts.get("sort"):
        field = "price" if opts["sort"] == "price" else "eta_minutes"
        result.sort(key=lambda i: i[field])
    else:
        result.sort(
            key=lambda i: (-scores.get(i["name"].lower().split(" (")[0], 0), i["price"])
        )
    return result


async def favourites(call, cart, opts, cap):
    counts = Counter(
        item.id
        for order in c.history()
        if order.status != "CANCELLED"
        for item in order.items
    )
    if not counts:
        return question(
            "No past orders here yet. What would you like to try?",
            ["Show me dinner options"],
        )
    remaining = min(cart["budget"], cap or cart["budget"]) - cart["total"]
    picks = []
    for did, count in counts.most_common(10):
        matches = (
            await call(
                "search_restaurants",
                query=did,
                field="dish",
                max_price=remaining,
                limit=1,
                **opts,
            )
        )["matches"]
        if matches:
            picks.append(matches[0])
    if opts.get("sort"):
        field = "price" if opts["sort"] == "price" else "eta_minutes"
        picks.sort(key=lambda i: i[field])
    if not picks:
        return reply(
            "None of your recent favourites fit your current menu and limits.",
            "blocked",
            suggestions=["Choose a mood"],
        )
    lead = picks[0]
    n = counts[lead["id"]]
    search = dict(
        target={},
        opts=opts,
        qty=1,
        cap=cap,
        bounds=vars(amounts.Amount(high=cap)),
        favourites=True,
    )
    return choices(
        picks,
        1,
        cap,
        f"You’ve ordered {lead['name']} from {lead['restaurant']} {n} {'time' if n == 1 else 'times'}. Would you like it again?",
        search,
    )


def choices(matches, qty, cap, description, search):
    options = {}
    for item in matches:
        options.setdefault(item["name"].split(" (")[0], item)
    picks = list(options.values())[:3]
    if search.get("mood") == "treat" and not search["opts"].get("sort"):
        # Include both a main and a dessert when the filtered local menu has both.
        different = next(
            (
                i
                for i in options.values()
                if (i["cuisine"] == "Desserts") != (picks[0]["cuisine"] == "Desserts")
            ),
            None,
        )
        if different and different not in picks:
            picks[-1] = different
    suggestions = []
    cuisine = search["target"].get("cuisine", "")
    if cuisine in FAMILIES:
        representatives = {}
        for item in matches:
            representatives.setdefault(item["cuisine"], item)
        picks = list(representatives.values())
        suggestions = sorted(representatives)
        if len(picks) > 1:
            examples = " or ".join(i["name"].split(" (")[0] for i in picks)
            description = (
                description
                or f"I found {' and '.join(suggestions)} food in {c.profile().city}. How about {examples}?"
            )
        else:
            description = (
                description
                or f"I found {picks[0]['cuisine']} food in {c.profile().city}. Which dish sounds good?"
            )
            suggestions = []
    elif cuisine in REGIONS.values():
        suggestions = [cuisine.split()[-1].title()]
    if len(picks) < 3:
        picks.extend(
            [item for item in options.values() if item not in picks][: 3 - len(picks)]
        )
    if len(picks) < 3 and search["target"].get("query"):
        picks.extend([item for item in matches if item not in picks][: 3 - len(picks)])
    lead = picks[0]
    name = lead["name"].split(" (")[0]
    opts = search["opts"]
    mood = search.get("mood")
    if mood:
        suggestions.append("Change mood")
        intro = {
            "fresh": "For something light",
            "comfort": "For a taste of home",
            "rainy": "For a rainy day",
            "snack": "For a quick bite",
            "filling": "For a hearty meal",
            "sweet": "For dessert",
            "breakfast": "For breakfast",
            "treat": "For a little celebration",
            "bold": "For a change of flavour",
        }[mood]
        if not description:
            portion = f"{qty} × " if qty > 1 else ""
            if mood == "rainy":
                reason = STYLES["rainy"][name.lower()]
                description = f"{intro} in {c.profile().city}, I’d pick {portion}{name} — {reason}. ₹{qty * lead['price']} · about {lead['eta_minutes']} min."
            else:
                description = f"{intro} in {c.profile().city}, I’d pick {portion}{name} for ₹{qty * lead['price']}. It could arrive in about {lead['eta_minutes']} min."
    if not description:
        topic = cuisine.title() or search["target"].get("query", "")
        if opts.get("sort") == "price":
            description = f"I’d go with {name} for ₹{qty * lead['price']}. Want to compare the prices?"
        elif opts.get("sort") == "eta":
            description = f"{name} could be there in about {lead['eta_minutes']} min. How does that sound?"
        else:
            intro = (
                f"For {topic}" + (" food" if cuisine else "") + ", " if topic else ""
            )
            description = f"{intro}I’d try {name} at ₹{qty * lead['price']}. Which one would you like?"
    filters = []
    if mood == "fresh":
        filters.append("Lighter picks by dish type. Nutrition values aren’t listed.")
    if opts.get("exclude_allergens"):
        filters.append(
            "Excluding " + ", ".join(opts["exclude_allergens"]).replace("_", " ")
        )
    if opts.get("max_eta"):
        filters.append(f"Within {opts['max_eta']} min")
    if "min_spice" in opts:
        filters.append("Spicy")
    if "max_spice" in opts:
        filters.append("Spice level 0" if opts["max_spice"] == 0 else "Mild")
    remember(
        ids=[item["id"] for item in picks], picks=picks, qty=qty, cap=cap, search=search
    )
    return reply(
        description,
        "choices",
        choices=picks,
        suggestions=suggestions,
        filters=filters,
        quantity=qty,
        budget=amounts.Amount(**search["bounds"]).describe(),
        can_refine=True,
    )
