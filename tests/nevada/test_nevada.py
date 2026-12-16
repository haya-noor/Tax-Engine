"""Nevada: rates from its SST files in taxengine/states/nevada/sst-files/. No network.

Nevada's rate file puts each county's whole rate (6.85% to 8.375%) on the county; the
engine shows the statewide 6.85% as Nevada's and the rest as the county's."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.nevada import SETUP as nevada

D = Decimal


class NevadaTest(unittest.TestCase):
    def setUp(self):
        if not nevada.rates_ready():
            self.skipTest("no Nevada files in sst-files/")
        self.engine = TaxEngine(collect_in={"NV"}, resolvers={"NV": nevada.address_resolver()})

    def test_counties(self):
        for zip_code, county, rate in [("89101", "Clark County (003)", "0.08375"),     # Las Vegas
                                       ("89501", "Washoe County (031)", "0.08265"),    # Reno
                                       ("89701", "Carson City (510)", "0.076"),
                                       ("89801", "Elko County (007)", "0.071")]:
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "NV")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))

    def test_invoice_shows_the_statewide_rate_as_nevadas(self):
        result = self.engine.calculate("89101", "100", "NV",
                                       address=Address("495 S Main St", "Las Vegas", "NV", "89101"))
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("NV", 685), ("Clark County", 153)])
        self.assertEqual(result.total_tax, D("8.38"))
        lowest = self.engine.calculate("89010", "100", "NV")        # Esmeralda County: the statewide rate only
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(lowest)],
                         [("NV", 685)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "89101", "NV", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("disk", D("100"), category="prewritten_software"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("e-book", D("100"), category="digital_books"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("0.00"), "vitamins": D("8.38"), "disk": D("8.38"),
                          "download": D("0.00"), "e-book": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed

    def test_every_zip_has_a_rate(self):
        resolver = nevada.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "NV", zip_code))
            self.assertTrue(D("0.0685") <= row.combined <= D("0.08375"), (zip_code, row.combined))
            self.assertEqual(row.state_rate, D("0.0685"), zip_code)


if __name__ == "__main__":
    unittest.main()
