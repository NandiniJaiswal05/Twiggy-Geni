"""Catalogue entities, portions, references and preference constraints."""

import re

from .. import commerce as c
from .. import store
from . import amounts
from .understanding import ALLERGEN, POSITION, STYLES, cuisines, names

NAMES = sorted(names, key=len, reverse=True)
ENTITY_WORDS = set(" ".join(names).split()) - {
    "veg",
    "nonveg",
    "special",
    "large",
    "butter",
    "masala",
    "fried",
    "dum",
    "tikka",
    "grilled",
    "regular",
    "chilli",
}
# Build broad categories from the catalogue (North/South Indian → Indian).
FAMILIES = {
    tail: [name for name in cuisines if name.endswith(" " + tail)]
    for tail in {name.split()[-1] for name in cuisines}
    if sum(name.endswith(" " + tail) for name in cuisines) > 1
}
REGIONS = {name.split()[0]: name for members in FAMILIES.values() for name in members}
WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "char": 4,
    "paanch": 5,
}

ORDINALS = {
    "first": 0,
    "second": 1,
    "third": 2,
    "fourth": 3,
    "1": 0,
    "2": 1,
    "3": 2,
    "4": 3,
    "last": -1,
}
ORDINAL = r"(first|second|third|fourth|last|[1-4])"


def reference(text):
    position = POSITION.search(text)
    if not position:
        return None
    words = re.findall(r"[a-z]+|\d+", position[0])
    for word in words:
        if word in ORDINALS:
            return ORDINALS[word]
        if word == "middle":
            return 1
        if word in WORDS:
            return WORDS[word] - 1
    return None


def food_labels(ingredients):
    return store.exclusions(
        [
            "dairy" if value == "lactose" else value.replace("treenut", "tree_nut")
            for value in ingredients
        ]
    )


def quantity(text):
    match = re.search(
        r"\b(?:make it |for |add |order |get |to |me |^)(\d+|"
        + "|".join(WORDS)
        + r")\b(?!\s*(?:min|rs|rupee|baje))",
        text,
    )
    if not match:
        return 1
    val = match[1]
    qty = int(val) if val.isdigit() else WORDS[val]
    if not 1 <= qty <= 99:
        raise ValueError("Choose between 1 and 99 servings per dish.")
    return qty


EXCLUSIONS = re.compile(
    rf"\b(?:without|no|allergic to|avoid|exclude)\s+{ALLERGEN.pattern}"
    rf"(?:\s*(?:,|and|or|&)\s*{ALLERGEN.pattern})*"
    rf"|{ALLERGEN.pattern}(?:[ -]free| allergy| nahi)\b"
)


def constraints(text):
    opts = {}
    cleaned = text.replace("non-veg", "nonveg").replace("non veg", "nonveg")
    if "jain" in cleaned:
        opts["diet"] = "jain"
    elif re.search(r"\b(veg|vegetarian|shakahari)\b", cleaned):
        opts["diet"] = "veg"
    elif "nonveg" in cleaned:
        opts["veg"] = False
    if re.search(r"\b(?:no spice|zero spice|spice level 0)\b", text):
        opts["max_spice"] = 0
    elif re.search(
        r"less spicy|not spicy|mild|kam teekha|(?:spicy|teekha) (?:nahi|nahin)", text
    ):
        opts["max_spice"] = 2
    elif re.search(r"spicy|teekha|tikha|hot food", text):
        opts["min_spice"] = 4
    if re.search(
        r"cheap|sasta|lower price|less expensive|budget friendly|affordable", text
    ):
        opts["sort"] = "price"
    if re.search(
        r"\b(?:fast|faster|fastest|quick|quickly|jaldi|now|asap|in a hurry|in a rush|abhi)\b",
        text,
    ):
        opts["sort"] = "eta"
    eta = re.search(r"(\d+)\s*(?:mins?|minutes?)\b", text)
    if eta:
        opts["max_eta"] = int(eta[1])
    rating = re.search(
        r"(?:rating|rated)\s*(?:above|over|at least)?\s*(\d(?:\.\d)?)", text
    )
    if rating:
        opts["min_rating"] = float(rating[1])
    excluded = ALLERGEN.findall(" ".join(EXCLUSIONS.findall(text)))
    if excluded:
        opts["exclude_allergens"] = food_labels(excluded)
    return opts, amounts.parse(text).high


def subject(text):
    text = (
        text.replace("biryanis", "biryani")
        .replace("dosas", "dosa")
        .replace("idlis", "idli")
        .replace("vadas", "vada")
        .replace("sambhar", "sambar")
        .replace("mithai", "dessert")
    )
    # A trailing allergen in “without dairy and peanuts” isn't a dish query.
    text = EXCLUSIONS.sub(" ", text)
    text = re.sub(r"\b(no|without|avoid|allergic to)\s+\w+|\b\w+[ -]free\b", "", text)
    restaurant = re.search(r"\bfrom (?:the )?([a-z ]+? \d+)\b", text)
    if restaurant:
        rid = next(
            (
                r["id"]
                for r in c.RESTAURANTS.values()
                if r["name"].lower() == restaurant[1]
            ),
            "unavailable",
        )
        return {**subject(text[: restaurant.start()]), "restaurant_id": rid}
    code = re.search(r"\bd\d{4}\b", text)
    if code:
        return {"query": code[0], "field": "dish"}
    for name in NAMES:
        if name in text:
            return {"query": name, "field": "dish"}
    tokens = re.findall(r"[a-z]+", text)
    clues = [w for w in tokens if w in ENTITY_WORDS]
    if clues:
        terms = [
            w
            for w in tokens
            if w in clues
            or w in {"butter", "masala", "fried", "chilli", "tikka", "grilled"}
        ]
        return {"query": " ".join(dict.fromkeys(terms)), "field": "dish"}
    for name in cuisines:
        if re.search(r"\b" + re.escape(name.rstrip("s")) + r"s?\b", text):
            return {"cuisine": name}
    for token in tokens:
        if token in REGIONS or token in FAMILIES:
            return {"cuisine": REGIONS.get(token, token)}
    if "sweet" in text:
        return {"cuisine": "desserts"}
    return {}


def clauses(text):
    # Keep preference lists and trailing delivery constraints out of dish lists.
    text = re.sub(amounts.PM, "±", text)
    parts = re.split(
        r"\s*(?:,\s*(?:and\s+)?|\+|&|;|\b(?:and|plus|aur|along with)\b)\s*", text
    )
    return [
        p
        for p in parts
        if p
        and not re.match(
            r"^(?:no |avoid |exclude |without |allergic |i am |i.m |within |under |budget |gluten free|dairy free|peanuts?$|tree nuts?$|dairy$|gluten$|soy$|shellfish$|whatever they recommend|please$)",
            p,
        )
    ]


def is_dessert(target, mood):
    if (not target and mood == "sweet") or target.get("cuisine") == "desserts":
        return True
    query = target.get("query")
    return bool(query and any(query in name for name in STYLES["sweet"]))


def order_filters(opts):
    return {
        k: opts[k]
        for k in ("diet", "exclude_allergens", "max_eta", "min_rating")
        if k in opts
    }
