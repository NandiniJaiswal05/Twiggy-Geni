import unittest

from twiggy.config import Settings


class ConfigurationTests(unittest.TestCase):
    def test_cloud_run_needs_explicit_disposable_mode_and_https(self):
        env = {"K_SERVICE": "twiggy-preview"}
        with self.assertRaises(ValueError):
            Settings.load(env)
        env["TWIGGY_EPHEMERAL_DEMO"] = "1"
        for origin in (
            "",
            "http://example.test",
            "https://example.test/path",
            "https://user@example.test",
        ):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                Settings.load({**env, "PUBLIC_ORIGIN": origin})
        cfg = Settings.load({**env, "PUBLIC_ORIGIN": "https://demo.example.test/"})
        self.assertEqual(cfg.public_origin, "https://demo.example.test")

    def test_local_store_and_clock(self):
        self.assertEqual(Settings.load({"TWIGGY_DB": "custom.db"}).db, "custom.db")
        self.assertEqual(Settings.load({}).step_seconds, 20)
        for env in (
            {"STEP_SECONDS": "0"},
            {"TWIGGY_DB": ""},
            {"TWIGGY_HTTP_LOGS": "maybe"},
        ):
            with self.assertRaises(ValueError):
                Settings.load(env)
