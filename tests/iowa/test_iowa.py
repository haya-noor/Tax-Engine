"""Iowa: rates from its SST files in taxengine/states/iowa/sst-files/. No network.

Iowa's tax is the 6% state rate plus a 1% local option tax in almost every county and city,
filed as one district per county. Its ZIP-level records cover only a sliver of each ZIP,
so a ZIP-only lookup uses the tax area covering most of the ZIP."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.iowa import SETUP as iowa

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class IowaTest(unittest.TestCase):
    def setUp(self):
        if not iowa.rates_ready():
            self.skipTest("no Iowa files in sst-files/")
        self.engine = TaxEngine(collect_in={"IA"}, resolvers={"IA": iowa.address_resolver()})

    def test_local_option_tax(self):
        # Iowa City's 52240 record covers a sliver outside the local option tax.
        for zip_code, lines in [("52240", [("IA", 600), ("Johnson County local option", 100)]),
                                ("50309", [("IA", 600), ("Polk County local option", 100)]),
                                ("50021", [("IA", 600)])]:      # Ankeny: no local option tax
            with self.subTest(zip_code):
                self.assertEqual(invoice_lines(self.engine.calculate(zip_code, "100", "IA")), lines)

    def test_street_address(self):
        result = self.engine.calculate("52240", "100", "IA",
                                       address=Address("410 E Washington St", "Iowa City", "IA", "52240"))
        self.assertEqual(invoice_lines(result), [("IA", 600), ("Johnson County local option", 100)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "50309", "IA", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("app", D("100"), category="software_as_a_service_personal"),
            CartLine("business_app", D("100"), category="software_as_a_service_business"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("7.00"), "app": D("7.00"), "business_app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping is not taxed


if __name__ == "__main__":
    unittest.main()
