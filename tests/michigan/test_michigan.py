"""Michigan: one 6% rate everywhere, from its SST rate file (a flat-rate SST state). No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.michigan import SETUP as michigan

D = Decimal


class MichiganTest(unittest.TestCase):
    def setUp(self):
        if not michigan.rates_ready():
            self.skipTest("no Michigan rate file in sst-files/")
        self.engine = TaxEngine(collect_in={"MI"}, resolvers={"MI": michigan.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("48226", "49503", "48104"):      # Detroit, Grand Rapids, Ann Arbor
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "MI")
                self.assertEqual((result.combined_rate, result.total_tax, result.region),
                                 (D("0.06"), D("6.00"), "Michigan"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "48226", "MI", [
            CartLine("candy", D("100"), category="candy"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"candy": D("0.00"), "vitamins": D("0.00"), "hot-meal": D("6.00"), "e-book": D("0.00"),
                          "download": D("6.00"), "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed


if __name__ == "__main__":
    unittest.main()
