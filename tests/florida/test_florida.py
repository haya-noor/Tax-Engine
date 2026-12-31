"""Florida: 6% state tax plus the county's surtax on the first $5,000 of each item, with
surtaxes that start and end on set days. No network."""

import unittest
from datetime import date
from decimal import Decimal
from unittest import mock

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.florida import SETUP as florida

D = Decimal


class FloridaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"FL"}, resolvers={"FL": florida.address_resolver()})

    def address(self, zip_code, city=""):
        return Address("1 Main St", city, "FL", zip_code)

    def on(self, day):
        return mock.patch.object(florida.local_tax, "today", lambda: day)

    def tax(self, zip_code, city=""):
        result = self.engine.calculate(zip_code, "100", "FL", address=self.address(zip_code, city))
        return result.total_tax, result.region

    def test_the_county_decides(self):
        with self.on(date(2027, 3, 1)):
            for zip_code, city, tax, region in (
                    ("34102", "Naples", "6.00", "Collier County, Florida"),           # no surtax
                    ("32801", "Orlando", "6.50", "Orange County, Florida"),
                    ("33101", "Miami", "7.00", "Miami-Dade County, Florida"),
                    ("33301", "Fort Lauderdale", "7.25", "Broward County, Florida"),
                    ("33602", "Tampa", "7.50", "Hillsborough County, Florida"),
                    ("32351", "Quincy", "8.00", "Gadsden County, Florida")):          # the highest, 2%
                with self.subTest(zip_code):
                    self.assertEqual(self.tax(zip_code, city), (D(tax), region))

    def test_a_surtax_counts_from_its_first_day_to_its_last(self):
        for day, tax in ((date(2026, 12, 31), "7.00"), (date(2027, 1, 1), "7.25"),       # Broward's new 0.25%
                         (date(2031, 12, 31), "7.25"), (date(2032, 1, 1), "7.00")):     # ... until 2031
            with self.subTest(day), self.on(day):
                self.assertEqual(self.tax("33301")[0], D(tax))

    def test_the_surtax_stops_at_5000_an_item(self):
        with self.on(date(2027, 3, 1)):
            cart = calculate_cart(self.engine, "33101", "FL", [
                CartLine("tv", D("8000")),                      # surtax on $5,000 only
                CartLine("chairs", D("3000"), quantity=2),      # each chair is under $5,000
            ], address=self.address("33101", "Miami"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines}, {"tv": D("530.00"), "chairs": D("420.00")})
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(cart.lines[0].tax)],
                         [(48000, "FL"), (5000, "Miami-Dade County")])

    def test_product_rules(self):
        with self.on(date(2027, 3, 1)):
            cart = calculate_cart(self.engine, "33101", "FL", [
                CartLine("bread", D("100"), category="food_and_food_ingredients"),
                CartLine("candy", D("100"), category="candy"),
                CartLine("soda", D("100"), category="soft_drinks"),
                CartLine("water", D("100"), category="bottled_water"),
                CartLine("vitamins", D("100"), category="dietary_supplements"),
                CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
                CartLine("shirt", D("100"), category="clothing"),
                CartLine("e-book", D("100"), category="digital_books"),
                CartLine("app", D("100"), category="software_as_a_service"),
            ], shipping="9", address=self.address("33101", "Miami"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("7.00"), "soda": D("7.00"), "water": D("0.00"),
                          "vitamins": D("0.00"), "aspirin": D("0.00"), "shirt": D("7.00"), "e-book": D("0.00"),
                          "app": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.21"))    # shipping: taxed in the share of taxed goods


if __name__ == "__main__":
    unittest.main()
