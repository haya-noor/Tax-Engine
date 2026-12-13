"""Wisconsin: rates from its SST files in taxengine/states/wisconsin/sst-files/. No network.

Expected rates are Wisconsin's posted rates for Q1 2027 (state 5% plus a 0.5% county tax
in most counties; Milwaukee County 0.9% and the City of Milwaukee 2%)."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.wisconsin import SETUP as wisconsin

D = Decimal


class WisconsinTest(unittest.TestCase):
    def setUp(self):
        if not wisconsin.rates_ready():
            self.skipTest("no Wisconsin files in sst-files/")
        self.engine = TaxEngine(collect_in={"WI"}, resolvers={"WI": wisconsin.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("53202", "Milwaukee County (079)", "0.079"),    # Milwaukee
                                       ("53703", "Dane County (025)", "0.055"),         # Madison
                                       ("53186", "Waukesha County (133)", "0.05"),      # Waukesha: no county tax
                                       ("54701", "Eau Claire County (035)", "0.055")]:  # Eau Claire
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "WI")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))

    def test_milwaukee_invoice_lines(self):
        result = self.engine.calculate("53202", "100", "WI",
                                       address=Address("200 E Wells St", "Milwaukee", "WI", "53202"))
        self.assertEqual(result.source, "sst-address")
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("WI", 500), ("Milwaukee County", 90), ("City of Milwaukee", 200)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "53703", "WI", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("news", D("100"), category="digital_newspapers"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("5.50"), "movie": D("5.50"), "news": D("0.00"),
                          "app": D("0.00")})

    def test_every_zip_has_a_rate(self):
        resolver = wisconsin.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "WI", zip_code))
            self.assertTrue(D("0.05") <= row.combined <= D("0.079"), (zip_code, row.combined))


if __name__ == "__main__":
    unittest.main()
