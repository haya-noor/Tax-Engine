"""West Virginia: rates from its SST files in taxengine/states/west_virginia/sst-files/. No network.

West Virginia's tax is the 6% state rate plus a 1% city tax in about 100 cities; there are
no county sales taxes. Its ZIP-level records leave the city taxes out, so a ZIP-only lookup
uses the tax area covering most of the ZIP."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.west_virginia import SETUP as west_virginia

D = Decimal


class WestVirginiaTest(unittest.TestCase):
    def setUp(self):
        if not west_virginia.rates_ready():
            self.skipTest("no West Virginia files in sst-files/")
        self.engine = TaxEngine(collect_in={"WV"}, resolvers={"WV": west_virginia.address_resolver()})

    def test_cities(self):
        for zip_code, region, rate in [("25301", "City of Charleston", "0.07"),
                                       ("25701", "City of Huntington", "0.07"),
                                       ("26505", "City of Morgantown", "0.07"),
                                       ("24714", "WV (no county)", "0.06")]:     # rural Mercer County
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "WV")
                self.assertEqual((result.region, result.combined_rate), (region, D(rate)))

    def test_invoice_lines(self):
        result = self.engine.calculate("25301", "100", "WV",
                                       address=Address("501 Virginia St E", "Charleston", "WV", "25301"))
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("WV", 600), ("City of Charleston", 100)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "25301", "WV", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("ebook", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "soda": D("7.00"), "ebook": D("0.00"), "app": D("7.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.35"))     # half the goods are taxed: $5 of $10

    def test_every_zip_has_a_rate(self):
        resolver = west_virginia.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "WV", zip_code))
            self.assertIn(row.combined, (D("0.06"), D("0.07")), zip_code)


if __name__ == "__main__":
    unittest.main()
