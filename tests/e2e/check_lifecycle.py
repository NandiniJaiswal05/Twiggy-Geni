"""Independent multi-customer smoke test against a loopback simulation only."""

import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import httpx


def shop(shopper):
    headers = {"X-Conversation": "same-tab-name"}
    with httpx.Client(
        base_url=base, headers=headers, timeout=30, trust_env=False
    ) as http:
        token = (
            http.post(
                "/api/eval/token",
                json={"budget": 5000, "diet": "veg", "allergens": ["peanut"]},
            )
            .raise_for_status()
            .json()["token"]
        )
        http.headers["Authorization"] = "Bearer " + token

        def state():
            return http.get("/api/state").raise_for_status().json()

        def say(text, nonce):
            data = {"text": text, "request_id": nonce}
            response = http.post("/api/chat", json=data).raise_for_status()
            events = [
                json.loads(line[6:])
                for line in response.iter_lines()
                if line.startswith("data: ")
            ]
            assert "confirmation_id" not in response.text
            return events[-1]["done"]

        start = time.perf_counter()
        assert not state()["orders"]
        assert say("yes", "no-review")["kind"] == "question"
        large = shopper % 2 == 0
        text = (
            "order 8 masala dosas and one gulab jamun"
            if large
            else "order one dosa and one gulab jamun"
        )
        review = say(text, "cart-edit")["preview"]
        assert len(review["deliveries"]) == 2 and all(
            "peanut" not in i["allergens"] for i in review["items"]
        )
        assert review["requires_double_confirmation"] == large
        assert not state()["orders"]
        answer = say("yes", "approval-1")
        assert answer == say("yes", "approval-1")
        if large:
            assert (
                answer["preview"]["status"] == "CONFIRM_AGAIN" and not state()["orders"]
            )
            answer = say("confirm again", "approval-2")
            assert answer == say("confirm again", "approval-2")
        ids = answer["order"]["order_ids"]
        after = state()
        assert not after["cart"]["items"] and len(after["orders"]) == len(ids) == 2
        assert sum(o["total"] for o in after["orders"]) == review["total"]
        assert say("track " + ids[0], "tracking")["order"]["order_id"] == ids[0]
        assert say("cancel " + ids[1], "cancel-one")["order"]["status"] == "CANCELLED"
        assert {
            o["order_id"] for o in state()["orders"] if o["status"] != "CANCELLED"
        } == {ids[0]}
        return ids, time.perf_counter() - start


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
    if not __debug__ or urlparse(base).hostname not in (
        "127.0.0.1",
        "localhost",
        "::1",
    ):
        raise SystemExit("Use normal Python and a local simulation.")
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(shop, range(8)))
    ids = {oid for orders, _ in results for oid in orders}
    assert len(ids) == 16
    durations = [t for _, t in results]
    print(
        f"8/8 shoppers, 16 unique deliveries, 8 targeted cancellations, 4 double approvals; median {statistics.median(durations):.2f}s, slowest {max(durations):.2f}s per journey"
    )
