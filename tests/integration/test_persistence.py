"""Exercise a cold start, competing commits and lost acknowledgements in isolation."""

import unittest
from unittest.mock import patch

from twiggy import commerce, store
from twiggy.config import Settings
from twiggy.persistence import Conflict, SnapshotStore


class MemoryBackend:
    def __init__(self):
        self.version = None
        self.image = None
        self.drop_ack = False

    def read(self, version, cached):
        return self.version, self.image

    def commit(self, version, before, image):
        if self.version != version:
            raise Conflict()
        self.version = (self.version or 0) + 1
        self.image = image
        if self.drop_ack:
            self.drop_ack = False
            raise TimeoutError()
        return self.version


class PersistentCheckout(unittest.TestCase):
    def setUp(self):
        self.backend = MemoryBackend()
        self.first = SnapshotStore(self.backend)
        self.enterContext(patch.object(store, "cloud", self.first))
        store.init()
        self.bearer = store.create(store.Profile())
        key = store.user.set(store.identify(self.bearer))
        self.addCleanup(store.user.reset, key)
        commerce.add_to_cart("D0001")
        self.preview = commerce.preview_order().confirmation_id

    def test_consumed_approval_survives_lost_ack_and_restart(self):
        self.backend.drop_ack = True
        with self.assertRaises(TimeoutError):
            commerce.place_order(self.preview)
        store.cloud = SnapshotStore(self.backend)
        store.init()
        self.assertEqual(store.identify(self.bearer), store.user.get())
        self.assertEqual(len(commerce.history()), 1)
        self.assertEqual(commerce.view_cart().total, 0)
        with self.assertRaises(ValueError):
            commerce.place_order(self.preview)

    def test_stale_writer_cannot_undo_checkout(self):
        with self.assertRaises(Conflict):
            with self.first.connection(True) as stale:
                stale.execute("UPDATE users SET cart='{}',preview=NULL")
                with patch.object(store, "cloud", SnapshotStore(self.backend)):
                    commerce.place_order(self.preview)
        self.assertEqual(len(commerce.history()), 1)
        self.assertEqual(commerce.view_cart().total, 0)

    def test_rollback_never_publishes_changes(self):
        with self.assertRaises(RuntimeError), store.db(True) as con:
            con.execute("UPDATE users SET cart='{}'")
            raise RuntimeError()
        store.cloud = SnapshotStore(self.backend)
        self.assertEqual(commerce.view_cart().total, 343)

    def test_named_database_required(self):
        env = {
            "K_SERVICE": "twiggy-genie",
            "PUBLIC_ORIGIN": "https://demo.example.test",
            "TWIGGY_FIRESTORE_PROJECT": "demo-project",
        }
        for bad in ("", "(default)", "another-db"):
            with self.assertRaises(ValueError):
                Settings.load({**env, "TWIGGY_FIRESTORE_DATABASE": bad})
        self.assertEqual(
            Settings.load(
                {**env, "TWIGGY_FIRESTORE_DATABASE": "twiggy-genie"}
            ).database,
            "twiggy-genie",
        )
