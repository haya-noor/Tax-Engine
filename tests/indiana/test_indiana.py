"""Indiana: one 7% rate everywhere, from its SST rate file (a flat-rate SST state). No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.indiana import SETUP as indiana

D = Decimal


class IndianaTest(unittest.TestCase):
    def setUp(self):
        if not indiana.rates_ready():
            self.skipTest("no Indiana rate file in sst-files/")
        self.engine = TaxEngine(collect_in={"IN"}, resolvers={"IN": indiana.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("46204", "46601", "47708", "46037-1234"):     # Indianapolis, South Bend, Evansville, Fishers
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "IN")
                self.assertEqual((result.combined_rate, result.total_tax, result.region, result.source),
                                 (D("0.07"), D("7.00"), "Indiana", "sst-state"))

    def test_invoice_has_one_state_line(self):
        result = self.engine.calculate("46204", "100", "IN")
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("IN", 700)])

    def test_malformed_zip_is_an_error(self):
        with self.assertRaises(ValueError):
            self.engine.calculate("ABCDE", "100", "IN")

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "46204", "IN", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("paper", D("100"), category="printed_newspapers"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("7.00"), "app": D("0.00"), "download": D("7.00"),
                          "paper": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.28"))      # 2 of 5 taxed: $4 of $10 shipping


if __name__ == "__main__":
    unittest.main()
