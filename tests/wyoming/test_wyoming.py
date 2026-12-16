"""Wyoming: rates from its SST files in taxengine/states/wyoming/sst-files/. No network.

Wyoming's tax is the 4% state rate plus county taxes of 0% to 3%; there are no city
sales taxes. Laramie County (Cheyenne) changes from 5% to 6% on January 1, 2027, so the
tests use counties whose rate doesn't change this quarter."""

import unittest
from datetime import date
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.wyoming import SETUP as wyoming

D = Decimal


class WyomingTest(unittest.TestCase):
    def setUp(self):
        if not wyoming.rates_ready():
            self.skipTest("no Wyoming files in sst-files/")
        self.engine = TaxEngine(collect_in={"WY"}, resolvers={"WY": wyoming.address_resolver()})

    def test_counties(self):
        for zip_code, county, rate in [("82601", "Natrona County (025)", "0.05"),      # Casper
                                       ("82801", "Sheridan County (033)", "0.06"),     # Sheridan
                                       ("83001", "Teton County (039)", "0.07")]:       # Jackson
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "WY")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))

    def test_cheyenne_goes_to_6_percent_in_2027(self):
        for day, rate in [(date(2026, 12, 15), "0.05"), (date(2027, 1, 1), "0.06")]:
            with self.subTest(day):
                resolver = wyoming.address_resolver()
                resolver.today = lambda day=day: day
                engine = TaxEngine(collect_in={"WY"}, resolvers={"WY": resolver})
                self.assertEqual(engine.calculate("82001", "100", "WY").combined_rate, D(rate))

    def test_invoice_lines(self):
        result = self.engine.calculate("82601", "100", "WY",
                                       address=Address("200 N David St", "Casper", "WY", "82601"))
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("WY", 400), ("Natrona County", 100)])

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "82601", "WY", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("0.00"), "aspirin": D("5.00"), "download": D("5.00"),
                          "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed

    def test_every_zip_has_a_rate(self):
        resolver = wyoming.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "WY", zip_code))
            self.assertTrue(D("0.04") <= row.combined <= D("0.07"), (zip_code, row.combined))


if __name__ == "__main__":
    unittest.main()
