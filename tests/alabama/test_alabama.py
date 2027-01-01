"""Alabama: the flat 8% Simplified Sellers Use Tax everywhere, groceries included, and its
product rules. No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.alabama import SETUP as alabama

D = Decimal


class AlabamaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"AL"}, resolvers={"AL": alabama.address_resolver()})

    def address(self, zip_code, city):
        return Address("1 Main St", city, "AL", zip_code)

    def test_one_rate_everywhere(self):
        for zip_code, city in (("35203", "Birmingham"), ("36104", "Montgomery"), ("36602", "Mobile"),
                               ("35801", "Huntsville"), ("36830", "Auburn"),
                               ("30165", "Rome"), ("38852", "Iuka")):   # Georgia and Mississippi ZIPs reaching in
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "AL", address=self.address(zip_code, city))
                self.assertEqual((result.total_tax, result.region), (D("8.00"), "Alabama"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "35203", "AL", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("news", D("100"), category="digital_newspapers"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=self.address("35203", "Birmingham"))
        self.assertEqual({l.line_id for l in cart.lines if l.tax.total_tax},
                         {"bread", "vitamins", "aspirin", "shirt", "movie", "download", "news"})
        self.assertEqual({l.tax.total_tax for l in cart.lines if l.tax.total_tax}, {D("8.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))    # by carrier, billed separately

    def test_the_invoice_shows_one_line(self):
        result = self.engine.calculate("36104", "100", "AL", address=self.address("36104", "Montgomery"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(result)],
                         [(800, "AL")])


if __name__ == "__main__":
    unittest.main()
