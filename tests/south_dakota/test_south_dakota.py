"""South Dakota: rates from its SST files in taxengine/states/south_dakota/sst-files/. No network.

South Dakota's tax is the 4.2% state rate plus city taxes of up to 2% (3% in a few towns);
there are no county sales taxes. On the five reservations with tax collection agreements a
4.2% tribal tax is collected in place of the state's."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.south_dakota import SETUP as south_dakota

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class SouthDakotaTest(unittest.TestCase):
    def setUp(self):
        if not south_dakota.rates_ready():
            self.skipTest("no South Dakota files in sst-files/")
        self.engine = TaxEngine(collect_in={"SD"}, resolvers={"SD": south_dakota.address_resolver()})

    def test_cities(self):
        for zip_code, lines in [("57701", [("SD", 420), ("City of Rapid City", 200)]),
                                ("57401", [("SD", 420), ("City of Aberdeen", 200)])]:
            with self.subTest(zip_code):
                self.assertEqual(invoice_lines(self.engine.calculate(zip_code, "100", "SD")), lines)

    def test_street_address(self):
        result = self.engine.calculate("57104", "100", "SD",
                                       address=Address("224 W 9th St", "Sioux Falls", "SD", "57104"))
        self.assertEqual(invoice_lines(result), [("SD", 420), ("City of Sioux Falls", 200)])

    def test_tribal_tax_in_place_of_the_state_tax(self):
        for zip_code, lines in [("57752", [("Oglala Sioux Tribe", 420)]),                # Kyle, Pine Ridge
                                ("57622", [("Cheyenne River Sioux Tribe", 420)]),        # Cherry Creek
                                ("57625", [("City 17620", 200), ("Cheyenne River Sioux Tribe", 420)])]:  # Eagle Butte
            with self.subTest(zip_code):
                self.assertEqual(invoice_lines(self.engine.calculate(zip_code, "100", "SD")), lines)

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "57701", "SD", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("app", D("100"), category="software_as_a_service_business"),
            CartLine("rx", D("100"), category="prescription_drugs"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("6.20"), "shirt": D("6.20"), "app": D("6.20"), "rx": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.47"))     # three quarters taxed: $7.50 of $10


if __name__ == "__main__":
    unittest.main()
