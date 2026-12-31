"""Texas: 6.25% state tax plus the 1.75% single local use tax rate, everywhere. No network."""

import unittest
from decimal import Decimal

from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.texas import SETUP as texas

D = Decimal


class TexasTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"TX"}, resolvers={"TX": texas.address_resolver()})

    def test_one_rate_everywhere(self):
        for zip_code, city in (("77002", "Houston"), ("75201", "Dallas"), ("78701", "Austin"),
                               ("79901", "El Paso"), ("73960", "Texhoma"), ("88430", "Farwell")):
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "TX", address=Address("1 Main St", city, "TX", zip_code))
                self.assertEqual((result.total_tax, result.region), (D("8.00"), "Texas"))
                self.assertEqual([(l.layer, l.rate, l.jurisdiction) for l in result.layers if l.rate],
                                 [("state", D("0.0625"), ""), ("special", D("0.0175"), "Texas single local use tax rate")])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "77002", "TX", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("news", D("100"), category="digital_newspapers"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("8.00"), "water": D("0.00"), "vitamins": D("0.00"),
                          "aspirin": D("0.00"), "e-book": D("8.00"), "download": D("8.00"), "app": D("0.00"),
                          "news": D("6.40")})       # taxed on 80% of its price
        # shipping: the share of the taxed goods by price ($400 of $900: candy, e-book, download, news)
        self.assertEqual(cart.shipping.tax.total_tax, D("0.36"))


if __name__ == "__main__":
    unittest.main()
