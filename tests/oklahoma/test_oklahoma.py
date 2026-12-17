"""Oklahoma: rates from its SST files in taxengine/states/oklahoma/sst-files/. No network.

Oklahoma's tax is the 4.5% state rate plus county and city taxes. Food has had no state
tax since August 2024 but pays the local taxes. Its ZIP-level records leave the city taxes
out, so a ZIP-only lookup uses the tax area covering most of the ZIP."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.oklahoma import SETUP as oklahoma

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class OklahomaTest(unittest.TestCase):
    def setUp(self):
        if not oklahoma.rates_ready():
            self.skipTest("no Oklahoma files in sst-files/")
        self.engine = TaxEngine(collect_in={"OK"}, resolvers={"OK": oklahoma.address_resolver()})

    def test_cities(self):
        # Norman's 73069 record is the county tax only; most of the ZIP is in the city.
        for zip_code, region, rate in [("73069", "Cleveland County (027)", "0.0875"),
                                       ("73102", "Oklahoma County (109)", "0.08625")]:
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "OK")
                self.assertEqual((result.region, result.combined_rate), (region, D(rate)))

    def test_street_address(self):
        result = self.engine.calculate("74103", "100", "OK",
                                       address=Address("175 E 2nd St", "Tulsa", "OK", "74103"))
        self.assertEqual(invoice_lines(result), [("OK", 450), ("Tulsa County", 37), ("City of Tulsa", 365)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "74103", "OK", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("app", D("100"), category="software_as_a_service_business"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},      # food: local taxes only
                         {"bread": D("4.02"), "vitamins": D("8.52"), "app": D("0.00"), "download": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping is not taxed


if __name__ == "__main__":
    unittest.main()
