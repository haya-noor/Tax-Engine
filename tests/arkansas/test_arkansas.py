"""Arkansas: rates from its SST files in taxengine/states/arkansas/sst-files/, and groceries
at local rates only. No network. Expected rates are Arkansas's posted rates for Q1 2027."""

import unittest
from decimal import Decimal

from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.arkansas import SETUP as arkansas

D = Decimal


class ArkansasTest(unittest.TestCase):
    def setUp(self):
        if not arkansas.rates_ready():
            self.skipTest("no Arkansas files in sst-files/")
        self.engine = TaxEngine(collect_in={"AR"}, resolvers={"AR": arkansas.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("72201", "Pulaski County (119)", "0.08625"),    # Little Rock
                                       ("72701", "Washington County (143)", "0.0975")]: # Fayetteville
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "AR")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "72201", "AR", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("cola", D("100"), category="soft_drinks"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("2.13"), "cola": D("8.63"), "download": D("0.00"), "movie": D("8.63")})

    def test_every_zip_has_a_rate_and_no_state_tax_on_food(self):
        resolver = arkansas.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "AR", zip_code))
            self.assertTrue(D("0.065") <= row.combined <= D("0.125"), (zip_code, row.combined))
            self.assertEqual(row.reduced.state_rate, 0, zip_code)


if __name__ == "__main__":
    unittest.main()
