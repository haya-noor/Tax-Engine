"""Maine: one 5.5% rate set in statute, prepared food at 8%. No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.maine import SETUP as maine

D = Decimal


class MaineTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"ME"}, resolvers={"ME": maine.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("04101", "04401", "04330", "03901", "03579"):     # Portland, Bangor, Augusta, Berwick, near Errol NH
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "ME")
                self.assertEqual((result.combined_rate, result.total_tax, result.region), (D("0.055"), D("5.50"), "Maine"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "04101", "ME", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("5.50"), "water": D("5.50"), "aspirin": D("5.50"),
                          "hot-meal": D("8.00"), "e-book": D("5.50"), "app": D("0.00"), "newspaper": D("5.50")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed


if __name__ == "__main__":
    unittest.main()
