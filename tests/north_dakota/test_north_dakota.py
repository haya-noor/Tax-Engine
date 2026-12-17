"""North Dakota: rates from its SST files in taxengine/states/north_dakota/sst-files/. No network.

North Dakota's tax is the 5% state rate plus city and county taxes. Its ZIP-level records
leave the city taxes out, so a ZIP-only lookup uses the tax area covering most of the ZIP."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.north_dakota import SETUP as north_dakota

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class NorthDakotaTest(unittest.TestCase):
    def setUp(self):
        if not north_dakota.rates_ready():
            self.skipTest("no North Dakota files in sst-files/")
        self.engine = TaxEngine(collect_in={"ND"}, resolvers={"ND": north_dakota.address_resolver()})

    def test_cities(self):
        # Each ZIP's own record says state and county only; most of its ZIP+4s are in the city.
        for zip_code, lines in [("58102", [("ND", 500), ("Cass County", 50), ("City of Fargo", 225)]),
                                ("58501", [("ND", 500), ("Burleigh County", 100), ("City of Bismarck", 200)]),
                                ("58201", [("ND", 500), ("City of Grand Forks", 225)]),
                                ("58040", [("ND", 500)])]:      # Forman: no local tax
            with self.subTest(zip_code):
                self.assertEqual(invoice_lines(self.engine.calculate(zip_code, "100", "ND")), lines)

    def test_zip4_outside_the_city(self):
        # 58078 is mostly West Fargo, but 58078-1063 is outside it: county tax only.
        result = self.engine.calculate("58078-1063", "100", "ND",
                                       address=Address("1 Main Ave", "West Fargo", "ND", "58078-1063"))
        self.assertEqual(invoice_lines(result), [("ND", 500), ("Cass County", 50)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "58102", "ND", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("app", D("100"), category="software_as_a_service_business"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("7.75"), "bread": D("0.00"), "candy": D("7.75"), "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.39"))     # half the goods are taxed: $5 of $10


if __name__ == "__main__":
    unittest.main()
