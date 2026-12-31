"""Mississippi: a 7% use tax everywhere for sellers outside the state, groceries at 5%.
No network."""

import unittest
from decimal import Decimal

from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.mississippi import SETUP as mississippi

D = Decimal


class MississippiTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"MS"}, resolvers={"MS": mississippi.address_resolver()})

    def test_one_rate_everywhere(self):
        # Jackson's 1% and Tupelo's 0.25% are sales taxes on sellers there, not on remote sellers.
        for zip_code, city in (("39201", "Jackson"), ("38801", "Tupelo"), ("39530", "Biloxi"),
                               ("38326", "")):     # a Tennessee-prefix ZIP that reaches into Mississippi
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "MS", address=Address("1 Main St", city, "MS", zip_code))
                self.assertEqual((result.total_tax, result.region), (D("7.00"), "Mississippi"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "39201", "MS", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="11")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("5.00"), "candy": D("5.00"), "soda": D("5.00"), "vitamins": D("7.00"),
                          "hot-meal": D("7.00"), "aspirin": D("7.00"), "prescription": D("0.00"),
                          "e-book": D("7.00"), "download": D("7.00"), "app": D("0.00"), "newspaper": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.56"))    # shipping: taxed in the share of taxed goods


if __name__ == "__main__":
    unittest.main()
