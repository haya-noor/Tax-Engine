"""District of Columbia: 6% rising to 7% on October 1, 2027, meals at 10%, soft drinks at 8%. No network."""

import unittest
from datetime import date
from decimal import Decimal
from unittest import mock

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.district_of_columbia import SETUP as dc

D = Decimal


class DistrictOfColumbiaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"DC"}, resolvers={"DC": dc.address_resolver()})

    def on(self, day):
        return mock.patch.object(dc, "today", lambda: day)

    def test_the_rate_rises_to_7_percent_on_october_1_2027(self):
        for day, rate in ((date(2026, 12, 22), "0.06"), (date(2027, 9, 30), "0.06"), (date(2027, 10, 1), "0.07")):
            for zip_code in ("20001", "20500", "20260", "56901"):       # Shaw, White House, USPS headquarters, a federal mail ZIP
                with self.subTest(day=day, zip_code=zip_code), self.on(day):
                    result = self.engine.calculate(zip_code, "100", "DC")
                    self.assertEqual((result.combined_rate, result.region), (D(rate), "District of Columbia"))

    def test_product_rules(self):
        with self.on(date(2026, 12, 22)):
            cart = calculate_cart(self.engine, "20001", "DC", [
                CartLine("bread", D("100"), category="food_and_food_ingredients"),
                CartLine("candy", D("100"), category="candy"),
                CartLine("soda", D("100"), category="soft_drinks"),
                CartLine("hot-meal", D("100"), category="prepared_food"),
                CartLine("vitamins", D("100"), category="dietary_supplements"),
                CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
                CartLine("e-book", D("100"), category="digital_books"),
                CartLine("app", D("100"), category="software_as_a_service"),
            ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("0.00"), "soda": D("8.00"), "hot-meal": D("10.00"),
                          "vitamins": D("0.00"), "aspirin": D("0.00"), "e-book": D("6.00"), "app": D("6.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.60"))     # a separately charged delivery is taxed


if __name__ == "__main__":
    unittest.main()
