"""Vermont: rates from its SST files in taxengine/states/vermont/sst-files/. No network.

Vermont's tax is the 6% state rate plus a 1% local option tax in about 40 towns and cities.
Its ZIP+4 records leave those local taxes out, so a ZIP-only lookup uses the tax area that
covers most of the ZIP's streets."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.vermont import SETUP as vermont

D = Decimal


class VermontTest(unittest.TestCase):
    def setUp(self):
        if not vermont.rates_ready():
            self.skipTest("no Vermont files in sst-files/")
        self.engine = TaxEngine(collect_in={"VT"}, resolvers={"VT": vermont.address_resolver()})

    def test_towns(self):
        # Burlington's and Montpelier's ZIP+4 records say state-only; their streets are in the city.
        for zip_code, region, rate in [("05401", "City of Burlington", "0.07"),
                                       ("05602", "City of Montpelier", "0.07"),
                                       ("05661", "Town of Morristown", "0.07"),
                                       ("05819", "VT (no county)", "0.06")]:     # St. Johnsbury: no local tax
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "VT")
                self.assertEqual((result.region, result.combined_rate), (region, D(rate)))

    def test_invoice_lines(self):
        result = self.engine.calculate("05401", "100", "VT",
                                       address=Address("149 Church St", "Burlington", "VT", "05401"))
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("VT", 600), ("City of Burlington", 100)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "05401", "VT", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("app", D("100"), category="software_as_a_service_business"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("0.00"), "soda": D("7.00"), "candy": D("0.00"), "app": D("7.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.35"))     # half the goods are taxed: $5 of $10


if __name__ == "__main__":
    unittest.main()
