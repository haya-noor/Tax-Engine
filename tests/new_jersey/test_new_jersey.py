"""New Jersey: one 6.625% rate everywhere, from its SST rate file (a flat-rate SST state). No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.new_jersey import SETUP as new_jersey

D = Decimal


class NewJerseyTest(unittest.TestCase):
    def setUp(self):
        if not new_jersey.rates_ready():
            self.skipTest("no New Jersey rate file in sst-files/")
        self.engine = TaxEngine(collect_in={"NJ"}, resolvers={"NJ": new_jersey.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("07102", "07302", "08608"):      # Newark, Jersey City, Trenton
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "200", "NJ")
                self.assertEqual((result.combined_rate, result.total_tax, result.region),
                                 (D("0.06625"), D("13.25"), "New Jersey"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "07102", "NJ", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("0.00"), "aspirin": D("0.00"), "candy": D("6.63"), "download": D("6.63"),
                          "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.27"))      # 2 of 5 taxed: $4 of $10 shipping


if __name__ == "__main__":
    unittest.main()
