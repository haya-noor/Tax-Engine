"""Minnesota: rates from its SST files in taxengine/states/minnesota/sst-files/. No network.

Expected rates are Minnesota's posted rates for Q1 2027 (state 6.875% plus county, city
and metro-area taxes)."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.minnesota import SETUP as minnesota

D = Decimal


class MinnesotaTest(unittest.TestCase):
    def setUp(self):
        if not minnesota.rates_ready():
            self.skipTest("no Minnesota files in sst-files/")
        self.engine = TaxEngine(collect_in={"MN"}, resolvers={"MN": minnesota.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("55401", "Hennepin County (053)", "0.09025"),   # Minneapolis
                                       ("55101", "Ramsey County (123)", "0.09875"),     # St. Paul
                                       ("55901", "Olmsted County (109)", "0.08125"),    # Rochester
                                       ("55802", "St. Louis County (137)", "0.08875")]: # Duluth
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "MN")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))

    def test_rochester_invoice_names_the_city(self):
        result = self.engine.calculate("55901", "100", "MN")
        self.assertEqual([a["tax_rate_data"]["jurisdiction"] for a in tax_amounts_for(result)],
                         ["MN", "Olmsted County", "City of Rochester"])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "55901", "MN", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("0.00"), "aspirin": D("0.00"), "candy": D("8.13"), "movie": D("8.13"),
                          "app": D("0.00")})

    def test_every_zip_has_a_rate(self):
        resolver = minnesota.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "MN", zip_code))
            self.assertTrue(D("0.06875") <= row.combined <= D("0.09875"), (zip_code, row.combined))


if __name__ == "__main__":
    unittest.main()
