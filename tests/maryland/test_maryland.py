"""Maryland: one 6% rate set in statute, business SaaS at 3%. No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.maryland import SETUP as maryland

D = Decimal


class MarylandTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"MD"}, resolvers={"MD": maryland.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("21201", "20850", "21401", "20601", "21801", "19973"):   # Baltimore, Rockville, Annapolis, Waldorf, Salisbury, near Seaford DE
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "MD")
                self.assertEqual((result.combined_rate, result.total_tax, result.region), (D("0.06"), D("6.00"), "Maryland"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "21201", "MD", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("business-app", D("100"), category="software_as_a_service_business"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("6.00"), "water": D("0.00"), "vitamins": D("0.00"), "aspirin": D("0.00"),
                          "hot-meal": D("6.00"), "e-book": D("6.00"), "app": D("6.00"), "business-app": D("3.00"),
                          "newspaper": D("6.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed


if __name__ == "__main__":
    unittest.main()
