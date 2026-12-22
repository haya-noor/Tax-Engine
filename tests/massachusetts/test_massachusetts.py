"""Massachusetts: one 6.25% rate set in statute, clothing exempt up to $175 an item. No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.massachusetts import SETUP as massachusetts

D = Decimal


class MassachusettsTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"MA"}, resolvers={"MA": massachusetts.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("02108", "01103", "01608", "02740", "05501", "02861"):   # Boston, Springfield, Worcester, New Bedford, Andover IRS, near Pawtucket RI
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "MA")
                self.assertEqual((result.combined_rate, result.total_tax, result.region), (D("0.0625"), D("6.25"), "Massachusetts"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "02108", "MA", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("coat", D("275"), category="clothing"),             # $100 over $175
            CartLine("candy", D("100"), category="candy"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),   # state rate only (see README)
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("0.00"), "coat": D("6.25"), "candy": D("0.00"), "vitamins": D("6.25"),
                          "aspirin": D("6.25"), "hot-meal": D("6.25"), "e-book": D("0.00"), "app": D("6.25"), "newspaper": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed


if __name__ == "__main__":
    unittest.main()
