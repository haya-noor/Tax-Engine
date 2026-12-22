"""Nebraska: rates from its SST files in taxengine/states/nebraska/sst-files/. No network.

Nebraska's tax is the 5.5% state rate plus city taxes of up to 2% (and a county tax in a few
counties). Its ZIP-level records often name the wrong city, so a ZIP-only lookup uses the
tax area covering most of the ZIP."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.nebraska import SETUP as nebraska

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class NebraskaTest(unittest.TestCase):
    def setUp(self):
        if not nebraska.rates_ready():
            self.skipTest("no Nebraska files in sst-files/")
        self.engine = TaxEngine(collect_in={"NE"}, resolvers={"NE": nebraska.address_resolver()})

    def test_cities(self):
        # Papillion's 68046 record names Grand Island; most of the ZIP is in Papillion.
        for zip_code, lines in [("68102", [("NE", 550), ("City of Omaha", 150)]),
                                ("68046", [("NE", 550), ("City of Papillion", 200)])]:
            with self.subTest(zip_code):
                self.assertEqual(invoice_lines(self.engine.calculate(zip_code, "100", "NE")), lines)

    def test_street_address(self):
        result = self.engine.calculate("68508", "100", "NE",
                                       address=Address("555 S 10th St", "Lincoln", "NE", "68508"))
        self.assertEqual(invoice_lines(result), [("NE", 550), ("City of Lincoln", 175)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "68102", "NE", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("ebook", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service_business"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("0.00"), "ebook": D("7.00"), "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.18"))     # a quarter of the goods are taxed: $2.50 of $10


if __name__ == "__main__":
    unittest.main()
