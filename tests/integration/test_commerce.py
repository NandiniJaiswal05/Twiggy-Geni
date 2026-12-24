import tempfile
import unittest
from unittest.mock import patch

from twiggy import commerce as c
from twiggy import store


class Commerce(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(store, "DB", temp.name + "/test.db"))
        store.init()
        self.alice = store.create(
            store.Profile(diet="veg", allergens=["peanuts"], budget=700)
        )
        self.bob = store.create(store.Profile(budget=5000))
        store.user.set(store.identify(self.alice))

    def test_cart_write_while_state_is_being_read(self):
        with store.db() as reader:
            store.account(reader)
            c.add_to_cart("D0001")
        self.assertEqual(c.view_cart().total, 343)

    def test_safety(self):
        for dish in ["D0002", "D0010", "D0026", "D9999"]:
            with self.assertRaises(ValueError):
                c.add_to_cart(dish)
        self.assertEqual(c.view_cart().total, 0)
        self.assertNotIn("IMPORTANT", c.get_menu("R007").model_dump_json())

    def test_search_menu_parity(self):
        eligible = {i.id for i in c.get_menu("R001").dishes}
        results = c.search_restaurants(restaurant_id="R001", limit=25)
        self.assertEqual(eligible, {i.id for i in results.matches})
        self.assertEqual(
            [
                i.id
                for i in c.search_restaurants(restaurant_id="R001", max_spice=0).matches
            ],
            ["D0013"],
        )

    def test_checkout_breakdown(self):
        store.user.set(store.identify(self.bob))
        c.add_to_cart("D0001", 7)
        c.add_to_cart("D0005")
        preview = c.preview_order()
        self.assertEqual(len(preview.deliveries), 1)
        self.assertEqual(preview.deliveries[0].subtotal, preview.total)
        self.assertEqual(preview.deliveries[0].eta_minutes, preview.eta_minutes)
        again = c.place_order(preview.confirmation_id)
        self.assertGreaterEqual(again.expires_at, preview.expires_at)
        self.assertEqual(again.deliveries, preview.deliveries)

    def test_confirmation(self):
        c.add_to_cart("D0001")
        old = c.preview_order().confirmation_id
        c.add_to_cart("D0005", 1, "set")
        with self.assertRaises(ValueError):
            c.place_order(old)
        c.add_to_cart("D0005", 0, "set")
        preview = c.preview_order()
        with patch("twiggy.commerce.time.time", return_value=preview.expires_at + 1):
            with self.assertRaises(ValueError):
                c.place_order(preview.confirmation_id)
        key = c.preview_order().confirmation_id
        store.user.set(store.identify(self.bob))
        with self.assertRaises(ValueError):
            c.place_order(key)
        self.assertFalse(c.view_cart().items)
        store.user.set(store.identify(self.alice))
        order = c.place_order(key)
        with self.assertRaises(ValueError):
            c.place_order(key)
        store.user.set(store.identify(self.bob))
        for fn in (c.track_order, c.cancel_order):
            with self.assertRaises(ValueError):
                fn(order.order_id)

    def test_large(self):
        with self.assertRaises(ValueError):
            c.add_to_cart("D0001", 7)
        store.user.set(store.identify(self.bob))
        c.add_to_cart("D0001", 7)
        key = c.preview_order().confirmation_id
        first = c.place_order(key)
        self.assertEqual(first.status, "CONFIRM_AGAIN")
        with self.assertRaises(ValueError):
            c.place_order(key)
        order = c.place_order(first.confirmation_id)
        self.assertEqual(order.status, "PLACED")
        self.assertEqual(c.cancel_order(order.order_id).status, "CANCELLED")
