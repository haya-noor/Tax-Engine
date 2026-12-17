"""Kansas: rates from its SST files in taxengine/states/kansas/sst-files/. No network.

Kansas's tax is the 6.5% state rate plus county and city taxes, and districts in some
places. Food has had no state tax since 2025 but pays the full local taxes. Its ZIP-level
records leave the city taxes out, so a ZIP-only lookup uses the tax area covering most of
the ZIP."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.kansas import SETUP as kansas

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class KansasTest(unittest.TestCase):
    def setUp(self):
        if not kansas.rates_ready():
            self.skipTest("no Kansas files in sst-files/")
        self.engine = TaxEngine(collect_in={"KS"}, resolvers={"KS": kansas.address_resolver()})

    def test_cities(self):
        # Lawrence's 66044 record says state and county only; most of the ZIP is in the city.
        for zip_code, lines in [("66044", [("KS", 650), ("Douglas County", 125), ("City of Lawrence", 160)]),
                                ("67202", [("KS", 650), ("Sedgwick County", 100)])]:     # Wichita: no city tax
            with self.subTest(zip_code):
                self.assertEqual(invoice_lines(self.engine.calculate(zip_code, "100", "KS")), lines)

    def test_street_address(self):
        result = self.engine.calculate("66603", "100", "KS",
                                       address=Address("215 SE 7th St", "Topeka", "KS", "66603"))
        self.assertEqual(invoice_lines(result), [("KS", 650), ("Shawnee County", 135), ("City of Topeka", 150)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "66044", "KS", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("app", D("100"), category="software_as_a_service_business"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},       # food: local taxes only
                         {"bread": D("2.85"), "soda": D("2.85"), "shirt": D("9.35"), "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping is not taxed


if __name__ == "__main__":
    unittest.main()
