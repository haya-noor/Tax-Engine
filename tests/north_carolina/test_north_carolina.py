"""North Carolina: rates from its SST files in taxengine/states/north_carolina/sst-files/,
and groceries at the 2% food rate. No network.

Expected rates are North Carolina's posted rates for Q1 2027 (state 4.75% plus county
2% or 2.25%, plus transit taxes). Update them when a new quarter's files change them."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.north_carolina import SETUP as north_carolina

D = Decimal


class NorthCarolinaRatesTest(unittest.TestCase):
    def setUp(self):
        if not north_carolina.rates_ready():
            self.skipTest("no North Carolina files in sst-files/")
        self.engine = TaxEngine(collect_in={"NC"}, resolvers={"NC": north_carolina.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("28202", "Mecklenburg County (119)", "0.0825"),   # Charlotte
                                       ("27601", "Wake County (183)", "0.0725"),          # Raleigh
                                       ("27401", "Guilford County (081)", "0.0675")]:     # Greensboro
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "NC")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))
                self.assertEqual(result.layers[0].rate, D("0.0475"))

    def test_charlotte_invoice_names_both_transit_taxes(self):
        result = self.engine.calculate("28202", "100", "NC")
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)], [
            ("NC", 475), ("Mecklenburg County", 200),
            ("Mecklenburg County transit + Mecklenburg County transportation", 150)])

    def test_groceries_pay_the_2_percent_food_rate(self):
        cart = calculate_cart(self.engine, "28202", "NC", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("2.00"), "water": D("2.00"), "candy": D("8.25"), "hot-meal": D("8.25"),
                          "app": D("0.00"), "download": D("8.25")})

    def test_every_zip_has_a_rate(self):
        resolver = north_carolina.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "NC", zip_code))
            self.assertTrue(D("0.0675") <= row.combined <= D("0.0825"), (zip_code, row.combined))
            self.assertEqual(row.reduced.combined, D("0.02"), zip_code)


if __name__ == "__main__":
    unittest.main()
