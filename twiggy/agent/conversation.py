"""Conversation state, clarifications and read-only answers about choices."""

import json
import re

from .. import store
from .parsing import reference, subject


def remember(**values):
    with store.db(True) as con:
        if values:
            values["revision"] = store.account(con)["revision"]
        store.save_chat(con, json.dumps(values))


def reply(text, kind="message", **data):
    return dict(text=text, kind=kind, **data)


def question(
    text="Would you prefer a full meal, a snack or something sweet?", suggestions=()
):
    return reply(text, "question", suggestions=list(suggestions))


def resume(saved, lead=""):
    search = saved.get("search")
    if search:
        target = search["target"]
        topic = target.get("query") or target.get("cuisine", "").title() or "meal"
        return question(
            f"{lead}We were looking at {topic} options. Want to keep going or try something else?",
            ["Show those again", "Start over"],
        )
    if "cap" in saved:
        return question(
            f"{lead}Your cart is still here. Would you like to review it?",
            ["Review cart"],
        )
    return question(
        f"{lead}What sounds good right now: a meal, a snack or dessert?",
        ["Indian", "Street food", "Show desserts"],
    )


def explain(text, saved, items, labels=()):
    """Resolve questions against the list the person saw, never a new ranking."""
    offers = saved.get("picks", [])
    pool = offers or items
    if not pool:
        return resume(saved, "I don’t have a dish to check yet. ")
    position = reference(text)
    label = subject(
        re.split(r"\b(?:contain|contains|have|with|include)\b", text)[0]
    ).get("query")
    if label in store.ALLERGENS:
        label = None
    index = saved.get("focus") if offers else None
    if re.search(
        r"\b(cheapest|least expensive|fastest|quickest|mildest|least spicy|spiciest|highest rated)\b",
        text,
    ):
        metric = (
            "price"
            if re.search("cheap|expensive", text)
            else "eta_minutes"
            if re.search("fast|quick", text)
            else "rating"
            if "rated" in text
            else "spice_level"
        )
        compare = max if re.search("spiciest|highest", text) else min
        index = compare(range(len(pool)), key=lambda i: pool[i][metric])
    elif position is not None:
        index = position
        if index >= len(pool):
            return question(
                f"I have {len(pool)} options here. Which one should I check?",
                ["Show those again"] if offers else ["Review cart"],
            )
    elif label:
        matches = [i for i, d in enumerate(pool) if label in d["name"].lower()]
        if len(matches) != 1:
            return question(
                "Which dish do you mean? You can use its number.",
                ["Show those again"] if offers else ["Review cart"],
            )
        index = matches[0]
    elif re.search(r"compare|them|these|which", text):
        index = None
    if index is not None:
        pool = [pool[index]]
    if offers:
        remember(**{**saved, "focus": index})
    details = []
    for item in pool[:4]:
        qty = item.get("quantity", saved.get("qty", 1))
        allergens = ", ".join(item["allergens"]).replace("_", " ") or "none listed"
        spice = item["spice_level"]
        heat = "mild" if spice <= 2 else "medium" if spice == 3 else "hot"
        if re.search("spic|mild|hot|heat", text):
            fact = f"{heat} ({spice}/5 on the spice scale)"
        elif re.search("cost|price|much|cheap|expensive", text):
            fact = f"₹{item['price'] * qty} for {qty}" + (
                " serving" if qty == 1 else " servings"
            )
        elif re.search("arrive|deliver|long|fast|quick|eta|time", text):
            fact = f"about {item['eta_minutes']} min from {item['restaurant']}"
        elif re.search(
            "allerg|safe|contain|ingredient|nuts?|dairy|gluten|milk|soy|egg|shellfish",
            text,
        ):
            fact = f"allergens: {allergens}"
        elif re.search("rated|rating", text):
            fact = f"rated {item['rating']}/5"
        else:
            fact = f"₹{item['price'] * qty} for {qty}, about {item['eta_minutes']} min. Spice {spice}/5 · {item['veg_type']} · Allergens: {allergens}"
        details.append(f"{item['name']}: {fact}.")
    if re.search(
        r"allerg|safe|contain|ingredient|nuts?|dairy|gluten|milk|soy|egg|shellfish",
        text,
    ):
        details.append(
            "I only have menu labels, not full ingredients or cross-contact information."
        )
    if offers and labels:
        follow = [
            "Exclude " + " and ".join(labels).replace("_", " "),
            "Show those again",
        ]
    elif offers:
        follow = (
            ["Add that one", "Show those again"]
            if len(pool) == 1
            else ["Show those again"]
        )
    else:
        follow = ["Review cart"]
    return reply("\n".join(details), "details", suggestions=follow)
