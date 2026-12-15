"""Kentucky: one 6% rate everywhere, from its SST rate file (a flat-rate SST state). No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.kentucky import SETUP as kentucky

D = Decimal


class KentuckyTest(unittest.TestCase):
    def setUp(self):
        if not kentucky.rates_ready():
            self.skipTest("no Kentucky rate file in sst-files/")
        self.engine = TaxEngine(collect_in={"KY"}, resolvers={"KY": kentucky.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("40202", "40507", "42101"):      # Louisville, Lexington, Bowling Green
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "KY")
                self.assertEqual((result.combined_rate, result.total_tax, result.region),
                                 (D("0.06"), D("6.00"), "Kentucky"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "40202", "KY", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("6.00"), "water": D("0.00"), "movie": D("0.00"),
                          "e-book": D("6.00"), "app": D("6.00")})
        # shipping is taxed in the share of taxed goods: $300 of $600, so $5 of the $10
        self.assertEqual(cart.shipping.tax.total_tax, D("0.30"))


if __name__ == "__main__":
    unittest.main()
