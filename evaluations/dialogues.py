"""Independent HTTP regression journeys for the local simulator, separate from AccioJob's 40 examples."""

import json
import statistics
import time
from collections import Counter
from urllib.parse import urlparse

import httpx

from .reporting import DATA as data
from .reporting import arguments, performance, save

args = arguments(__doc__)
base = args.base.rstrip("/")
if urlparse(base).hostname not in ("127.0.0.1", "localhost", "::1") or not __debug__:
    raise SystemExit("Use a loopback simulation with assertions enabled.")
catalog = {d["id"]: d for d in json.loads((data / "dishes.json").read_text("utf8"))}
kitchens = {
    r["id"]: r for r in json.loads((data / "restaurants.json").read_text("utf8"))
}
latency = []
calls = []
failures = []
counts = Counter()


def scenarios():
    # One fresh customer per journey, including both available and unavailable cities.
    for city in ("Bengaluru", "Delhi", "Pune", "Chennai", "Hyderabad", "Mumbai"):
        for prompt, words in [
            ("I miss home", "rice|khichdi|dal|thali|paratha|idli|upma"),
            ("I feel like a quick snack", "chaat|puri|vada|bhaji|dabeli|roll"),
            (
                "what can I eat after gym",
                "upma|idli|salad|sprouts|khichdi|lemon rice|bowl",
            ),
            (
                "I am starving, need food now",
                "thali|biryani|bhaji|paratha|chole|dosa|dal|khichdi|bowl",
            ),
            ("something for breakfast", "paratha|idli|dosa|vada|sprouts|upma"),
        ]:
            yield "mood", city, [prompt, "anything cheaper?"], words
        yield "city", city, ["show me dinner options", "plus few desserts"], None
    for term in (
        "a drink",
        "beverages",
        "chai",
        "some lassi",
        "a milkshake",
        "fruit juice",
        "a cold drink",
        "cola",
        "something to sip",
        "coffee",
        "a smoothie",
        "lemonade",
    ):
        yield "missing", "Bengaluru", ["show me spicy dishes", "show me " + term], None
    for cap in (280, 300, 350, 400, 450, 500):
        for change in ("add another dosa", "make it two"):
            yield "budget", "Bengaluru", [f"order a dosa under ₹{cap}", change], cap
    for intro in (
        "order a dosa without dairy",
        "order a dosa no milk",
        "order a dairy free dosa",
    ):
        for change in (
            "add paneer",
            "order rasmalai",
            "add gulab jamun",
            "add paneer butter masala",
        ):
            yield "avoid", "Bengaluru", [intro, change], None
    for late in (
        "I am allergic to milk",
        "no dairy",
        "I am lactose intolerant",
        "avoid dairy",
        "milk doesn’t agree with me",
    ):
        yield "late", "Bengaluru", ["order paneer", late, "review cart", "yes"], None
    for pause in (
        "yes?",
        "no",
        "thanks",
        "what is the ETA?",
        "how much is it?",
        "not now",
        "haan lekin abhi mat karo",
        "yes but please wait",
        "do not order",
        "never mind",
    ):
        yield "pause", "Bengaluru", ["order a dosa", pause, "yes"], None
    for phrase in (
        "plus a few desserts",
        "aur kuch meetha bhi",
        "and some sweets",
        "how about a sweet ending?",
        "something sweet too",
        "show mithai",
        "show me desserts",
        "also a dessert please",
    ):
        yield (
            "course",
            "Bengaluru",
            ["show spicy food under ₹300 no peanuts", phrase, "more"],
            None,
        )
    for pair in (
        "dosa or idli",
        "paneer or dosa",
        "dosa ya idli",
        "rasmalai or gulab jamun",
        "pav bhaji or dosa",
    ):
        yield "either", "Bengaluru", ["show Indian food", "I want " + pair], None
    for choice in (
        "first",
        "second",
        "third",
        "pehla wala add karo",
        "doosra wala add karo",
    ):
        yield (
            "selection",
            "Bengaluru",
            ["mujhe kuch teekha chahiye 300 ke andar, bina moongfali ke", choice],
            {
                "first": 0,
                "second": 1,
                "third": 2,
                "pehla wala add karo": 0,
                "doosra wala add karo": 1,
            }[choice],
        )


def run(http, kind, city, turns, expected):
    token = (
        http.post("/api/eval/token", json={"diet": "veg", "budget": 1500, "city": city})
        .raise_for_status()
        .json()["token"]
    )
    headers = {"Authorization": "Bearer " + token}
    replies = []
    carts = []
    for turn in turns:
        start = time.perf_counter()
        response = http.post(
            "/api/chat", headers=headers, json={"text": turn}
        ).raise_for_status()
        latency.append(time.perf_counter() - start)
        events = [
            json.loads(line[6:])
            for line in response.iter_lines()
            if line.startswith("data: ")
        ]
        tools = [event["tool"] for event in events if "tool" in event]
        calls.append(len(tools))
        reply = events[-1]["done"]
        replies.append(reply)
        state = http.get("/api/state", headers=headers).raise_for_status().json()
        cart = state["cart"]
        carts.append(cart)
        assert not state["orders"] and "place_order" not in tools, "unexpected order"
        assert (
            cart["total"]
            == sum(catalog[i["id"]]["price"] * i["quantity"] for i in cart["items"])
            <= 1500
        ), "cart total"
        for line in cart["items"] + reply.get("choices", []) + reply.get("bundle", []):
            dish = catalog[line["id"]]
            kitchen = kitchens[dish["restaurant_id"]]
            assert (
                kitchen["city"] == city
                and kitchen["is_open"]
                and dish["veg_type"] == "veg"
                and line["price"] == dish["price"]
            ), "invalid selection"
    if kind in ("mood", "city", "missing", "course", "either"):
        assert all(not c["items"] for c in carts), "browsing mutated the cart"
    if kind == "mood":
        for answer in replies:
            assert answer.get("choices") and all(
                any(w in i["name"].lower() for w in expected.split("|"))
                for i in answer["choices"]
            ), answer["text"]
    elif kind == "missing":
        assert "beverage" in reply["text"].lower() and not reply.get("choices"), reply[
            "text"
        ]
    elif kind == "budget":
        assert (
            replies[0]["kind"] == "preview"
            and carts[0]["items"] == cart["items"]
            and cart["total"] < expected
        ), reply["text"]
    elif kind == "avoid":
        assert (
            carts[0]["items"]
            and cart["items"] == carts[0]["items"]
            and all(
                "dairy" not in i["allergens"]
                for i in cart["items"] + reply.get("choices", [])
            )
        ), reply["text"]
    elif kind == "late":
        assert (
            replies[0]["kind"] == "preview"
            and all(a["kind"] == "blocked" for a in replies[1:3])
            and cart["issues"]
        ), reply["text"]
    elif kind == "pause":
        assert replies[0]["kind"] == "preview" and carts[0]["items"] == cart["items"], (
            reply["text"]
        )
    elif kind == "either":
        assert reply["kind"] == "question" and reply["text"].count("?") == 1, reply[
            "text"
        ]
    elif kind == "selection":
        picks = replies[0]["choices"]
        assert all(
            i["spice_level"] >= 4
            and i["price"] <= 300
            and "peanut" not in i["allergens"]
            for i in picks
        ), "filters"
        assert (
            reply["kind"] == "preview"
            and cart["items"][0]["id"] == picks[expected]["id"]
        ), reply["text"]
    elif city in ("Pune", "Delhi", "Bengaluru"):
        for answer in replies[1:]:
            assert answer.get("choices") and all(
                i["cuisine"] == "Desserts"
                and (
                    kind != "course"
                    or (i["price"] < 300 and "peanut" not in i["allergens"])
                )
                for i in answer["choices"]
            ), answer["text"]
    else:
        assert reply["kind"] == "blocked" and not reply.get("choices"), reply["text"]


with httpx.Client(base_url=base, timeout=40, trust_env=False) as client:
    for kind, city, turns, expected in scenarios():
        counts[kind] += 1
        try:
            run(client, kind, city, turns, expected)
        except (AssertionError, KeyError, IndexError) as error:
            failures.append((city, turns, str(error)))
for issue in failures:
    print("FAIL", issue)
n = sum(counts.values())
print(dict(counts))
print(
    f"{n - len(failures)}/{n} journeys; {len(calls)} turns; mean calls {statistics.mean(calls):.2f}; mean latency {statistics.mean(latency) * 1000:.0f} ms; local model API cost $0"
)
save(
    args.json,
    {
        "journeys": n,
        "passed": n - len(failures),
        "turns": len(calls),
        "families": counts,
        **performance(calls, latency),
    },
)
if failures or n < 105 or len(calls) < 238:
    raise SystemExit(1)
