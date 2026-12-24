"""Submission regressions: catalogue-grounded substitutions and safe follow-ups."""

from unittest.mock import patch


class RequestSafety:
    def test_api_headers_and_body_size(self):
        response = self.client.post("/api/eval/token", json={})
        self.assertEqual(response.headers.get("cache-control"), "no-store")
        self.assertEqual(response.headers.get("x-content-type-options"), "nosniff")
        for data in [b" " * 70000, iter([b" " * 35000, b" " * 35000])]:
            r = self.client.post("/api/chat", headers=self.a, content=data)
            self.assertEqual(r.status_code, 413)
        self.assertEqual(self.state(self.a)["cart"]["total"], 0)

    def test_account_rate_budget_and_retry(self):
        from twiggy.safeguards import LIMITS

        b = self.session()
        with patch.dict(LIMITS, chat=1):
            self.say(self.a, "show dosa")
            blocked = self.client.post(
                "/api/chat", headers=self.a, json={"text": "add dosa"}
            )
            self.assertEqual(blocked.status_code, 429)
            self.assertGreater(int(blocked.headers["retry-after"]), 0)
            self.assertFalse(self.state(self.a)["cart"]["items"])
            self.assertIn("choices", self.say(b, "show dosa"))

    def test_invalid_confirmation_and_malformed_credentials(self):
        response = self.client.post(
            "/api/login", json={"email": "invalid", "password": "short"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn('"input"', response.text)
        self.assertEqual(self.client.post("/mcp").status_code, 401)


class Dialogues:
    def test_related_alternatives_preserve_servings_and_filters(self):
        for city in ("Pune", "Delhi"):
            with self.subTest(city=city):
                h = self.session()
                self.client.put(
                    "/api/profile",
                    headers=h,
                    json={
                        "city": city,
                        "diet": "nonveg",
                        "budget": 500,
                        "allergens": ["peanut"],
                    },
                ).raise_for_status()
                for turn in ("chicken biryani for two", "anything cheaper?"):
                    result = self.say(h, turn)
                    self.assertEqual(result["kind"], "choices", result["text"])
                    self.assertIn("chicken biryani", result["text"].lower())
                    self.assertIn(city, result["text"])
                    self.assertEqual(result["quantity"], 2)
                    for item in result["choices"]:
                        self.assertRegex(item["name"], "Chicken|Biryani")
                        self.assertLessEqual(item["price"] * 2, 500)
                        self.assertNotIn("peanut", item["allergens"])
                    self.assertFalse(self.state(h)["cart"]["items"])
                line = self.say(h, "first")["preview"]["items"][0]
                self.assertEqual(line["quantity"], 2)
                self.assertEqual(line["id"], result["choices"][0]["id"])

    def test_no_dessert_offers_a_choices_only_pivot(self):
        for city in ("Mumbai", "Hyderabad"):
            h = self.session()
            self.client.put(
                "/api/profile",
                headers=h,
                json={"city": city, "diet": "veg", "allergens": ["tree_nut"]},
            ).raise_for_status()
            result = self.say(h, "a dessert under 150")
            self.assertEqual(result["kind"], "blocked")
            self.assertNotIn("choices", result)
            self.assertIn("₹149", result["text"])
            if city == "Hyderabad":
                # The cheapest compatible menu item is ₹184; no ₹149 pivot exists.
                self.assertIn("₹184", result["text"])
                self.assertFalse(
                    any("snack" in s.lower() for s in result["suggestions"])
                )
                self.assertFalse(self.state(h)["cart"]["items"])
                continue
            self.assertTrue(any("snack" in s.lower() for s in result["suggestions"]))
            next_turn = self.say(
                h, next(s for s in result["suggestions"] if "snack" in s.lower())
            )
            self.assertTrue(next_turn.get("choices"), next_turn["text"])
            self.assertTrue(
                all(
                    i["price"] < 150 and "tree_nut" not in i["allergens"]
                    for i in next_turn["choices"]
                )
            )
            self.assertFalse(self.state(h)["cart"]["items"])

    def test_unavailable_office_meal_never_invents_a_price(self):
        self.client.put(
            "/api/profile",
            headers=self.a,
            json={"city": "Pune", "budget": 400, "diet": "veg"},
        ).raise_for_status()
        result = self.say(self.a, "order 10 paneer biryanis for the office")
        self.assertIn("paneer biryani", result["text"].lower())
        self.assertIn("₹40 per serving", result["text"])
        self.assertEqual(result["kind"], "blocked")
        self.assertFalse(self.state(self.a)["cart"]["items"])

    def test_language_refinements_are_safe(self):
        answer = self.say(self.a, "zyada spicy nahi aur sasta dikhao")
        self.assertTrue(answer.get("choices"), answer["text"])
        self.assertTrue(all(i["spice_level"] <= 2 for i in answer["choices"]))
        detail = self.say(self.a, "dusre wale ka price kitna hai?")
        self.assertEqual(detail["kind"], "details")
        self.assertIn(answer["choices"][1]["name"], detail["text"])
        self.assertFalse(self.state(self.a)["cart"]["items"])

    def test_weather_context_and_negation(self):
        for phrase, label in [
            ("I miss home", "taste of home"),
            ("baarish ho rahi hai kuch garam khana hai", "rainy day"),
            ("I want a cold meal on a hot day", "something light"),
        ]:
            answer = self.say(self.a, phrase)
            self.assertIn(label, answer["text"])
            self.assertTrue(all(i["cuisine"] != "Desserts" for i in answer["choices"]))
        self.assertNotIn("choices", self.say(self.a, "I am not in the mood for sweets"))
        for phrase in ("it is sunny outside", "it is not raining"):
            self.assertNotIn("rainy day", self.say(self.a, phrase)["text"])
        self.assertFalse(self.state(self.a)["cart"]["items"])

    def test_rainy_day_in_pune_and_refinements(self):
        h = self.a
        self.client.put(
            "/api/profile",
            headers=h,
            json={"city": "Pune", "budget": 500, "diet": "veg"},
        ).raise_for_status()
        result = self.say(h, "its rainy what i should order")
        self.assertEqual(result["kind"], "choices")
        lead = result["choices"][0]
        self.assertRegex(lead["name"], "Vada Pav|Pav Bhaji|Medu Vada")
        self.assertIn("rainy day in Pune", result["text"])
        self.assertIn(lead["name"].split(" (")[0], result["text"])
        self.assertIn(f"₹{lead['price']}", result["text"])
        self.assertIn(f"{lead['eta_minutes']} min", result["text"])
        self.assertFalse(self.state(h)["cart"]["items"])

        for request in (
            "rainy evening snack for two, no peanuts",
            "under ₹300",
            "anything cheaper?",
        ):
            result = self.say(h, request)
            self.assertIn("rainy day", result["text"])
            self.assertEqual(result["quantity"], 2)
            self.assertTrue(result["choices"])
            for dish in result["choices"]:
                self.assertNotIn("peanut", dish["allergens"])
                self.assertNotIn("Rice", dish["name"])
        self.assertTrue(all(i["price"] * 2 < 300 for i in result["choices"]))
        self.assertFalse(self.state(h)["cart"]["items"])
        bill = self.say(h, "first")["preview"]
        self.assertEqual(bill["total"], 2 * result["choices"][0]["price"])
        self.assertFalse(self.state(h)["orders"])

    def test_rain_is_context_not_an_order_or_a_forecast(self):
        h = self.a
        self.say(h, "order a dosa")
        answer = self.say(h, "It's pouring outside, what should I eat?")
        self.assertIn("rainy day", answer["text"])
        self.assertEqual(self.say(h, "yes")["kind"], "question")
        self.assertFalse(self.state(h)["orders"])
        forecast = self.say(h, "Is it raining in Bengaluru?")
        self.assertNotIn("choices", forecast)
        self.assertIn("weather", forecast["text"])
        answer = self.say(h, "It’s raining, show me idli")
        self.assertTrue(answer.get("choices"), answer["text"])
        self.assertTrue(all("Idli" in item["name"] for item in answer["choices"]))
        self.assertEqual(len(self.state(h)["cart"]["items"]), 1)

    def test_history_recommendations_are_user_scoped(self):
        h = self.a
        for did in ["D0005", "D0005", "D0001"]:
            self.say(h, "add " + did)
            self.say(h, "yes")
        for phrase in [
            "recommend something based on my past orders",
            "what should I eat based on my history?",
        ]:
            result = self.say(h, phrase)
            self.assertEqual(result["choices"][0]["id"], "D0005")
            self.assertIn("2 times", result["text"])
            self.assertFalse(self.state(h)["cart"]["items"])
            self.assertNotIn("choices", self.say(self.session(), phrase))
