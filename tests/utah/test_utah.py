"""Utah: rates from its SST files in taxengine/states/utah/sst-files/, and groceries at the
3% food rate. No network. Expected rates are Utah's posted rates for Q1 2027."""

import unittest
from decimal import Decimal

from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.utah import SETUP as utah

D = Decimal


class UtahTest(unittest.TestCase):
    def setUp(self):
        if not utah.rates_ready():
            self.skipTest("no Utah files in sst-files/")
        self.engine = TaxEngine(collect_in={"UT"}, resolvers={"UT": utah.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("84101", "Salt Lake County (035)", "0.0845"),   # Salt Lake City
                                       ("84601", "Utah County (049)", "0.0745")]:       # Provo
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "UT")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "84101", "UT", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("3.00"), "candy": D("3.00"), "hot-meal": D("8.45"), "app": D("8.45")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed

    def test_every_zip_has_a_rate_and_the_3_percent_food_rate(self):
        resolver = utah.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "UT", zip_code))
            self.assertTrue(D("0.061") <= row.combined <= D("0.1005"), (zip_code, row.combined))
            self.assertEqual(row.reduced.combined, D("0.03"), zip_code)


if __name__ == "__main__":
    unittest.main()
