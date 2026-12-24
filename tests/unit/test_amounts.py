import unittest

from twiggy.agent.amounts import parse


class AmountTests(unittest.TestCase):
    def test_ranges(self):
        for expression, expected in [
            ("₹300 ± ₹50", (250, 350)),
            ("300+-10%", (270, 330)),
            ("₹1,000 plus or minus 50", (950, 1050)),
            ("under 300", (0, 299)),
            ("up to 300", (0, 300)),
            ("around 200", (180, 220)),
            ("₹150–₹200", (150, 200)),
            ("under 30 minutes", (0, None)),
            ("2 dosas + 3 idlis", (0, None)),
        ]:
            with self.subTest(expression=expression):
                result = parse(expression)
                self.assertEqual((result.low, result.high), expected)

    def test_ambiguous_ranges(self):
        for text in ("₹300 ±", "₹350 to 250", "under ₹0"):
            with self.assertRaises(ValueError):
                parse(text)
