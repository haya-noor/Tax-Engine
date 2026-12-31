"""Massachusetts: one 6.25% rate set in statute, clothing exempt up to $175 an item, and a
0.75% local meals tax in the towns that adopt it. No network."""

import unittest
from datetime import date
from decimal import Decimal
from unittest import mock

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.massachusetts import SETUP as massachusetts

D = Decimal


class MassachusettsTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"MA"}, resolvers={"MA": massachusetts.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("02108", "01103", "01608", "02740", "05501", "02861"):   # Boston, Springfield, Worcester, New Bedford, Andover IRS, near Pawtucket RI
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "MA")
                self.assertEqual((result.combined_rate, result.total_tax, result.region), (D("0.0625"), D("6.25"), "Massachusetts"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "02108", "MA", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("coat", D("275"), category="clothing"),             # $100 over $175
            CartLine("candy", D("100"), category="candy"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),   # Boston adds 0.75%
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10")
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("0.00"), "coat": D("6.25"), "candy": D("0.00"), "vitamins": D("6.25"),
                          "aspirin": D("6.25"), "hot-meal": D("7.00"), "e-book": D("0.00"), "app": D("6.25"), "newspaper": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed


class LocalMealsTaxTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"MA"}, resolvers={"MA": massachusetts.address_resolver()})

    def meal(self, zip_code, city=""):
        cart = calculate_cart(self.engine, zip_code, "MA", [CartLine("hot-meal", D("100"), category="prepared_food")],
                              address=Address("1 Main St", city, "MA", zip_code))
        return cart.lines[0].tax

    def test_the_town_decides(self):
        for zip_code, city, tax, region in (
                ("02108", "Boston", "7.00", "Boston, Massachusetts"),
                ("01012", "Chesterfield", "6.25", "Chesterfield, Massachusetts"),   # no meals excise
                ("01002", "", "7.00", "Amherst, Massachusetts"),         # ZIP mostly Amherst, which has one
                ("01002", "Pelham", "6.25", "Pelham, Massachusetts"),    # the city picks the town in a shared ZIP
                ("01027", "", "6.25", "Westhampton, Massachusetts"),
                ("01027", "Northampton", "7.00", "Northampton, Massachusetts"),
                ("01027", "Florence", "6.25", "Westhampton, Massachusetts"),   # a village, not a town: the ZIP decides
                ("02101", "Boston", "7.00", "Boston, Massachusetts"),    # a PO box ZIP: the city decides
                ("02101", "", "7.00", "Massachusetts")):                 # no town found: the highest rate
            with self.subTest(zip_code=zip_code, city=city):
                result = self.meal(zip_code, city)
                self.assertEqual((result.total_tax, result.region), (D(tax), region))

    def test_only_meals_pay_it(self):
        cart = calculate_cart(self.engine, "02108", "MA", [CartLine("lamp", D("100"))])
        self.assertEqual(cart.lines[0].tax.total_tax, D("6.25"))

    def test_a_town_that_adopts_it_later_charges_it_from_that_day(self):
        meals = massachusetts.meals_tax
        with mock.patch.dict(meals.rates, {"chesterfield": [(date(2027, 1, 1), D("0.0075"), D("0.0075"))]}):
            with mock.patch.object(meals, "today", lambda: date(2026, 12, 31)):
                self.assertEqual(self.meal("01012").total_tax, D("6.25"))
            with mock.patch.object(meals, "today", lambda: date(2027, 1, 1)):
                self.assertEqual(self.meal("01012").total_tax, D("7.00"))

    def test_the_invoice_shows_the_town_tax_as_its_own_line(self):
        state, town = tax_amounts_for(self.meal("02108", "Boston"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["percentage"], l["tax_rate_data"]["jurisdiction"])
                          for l in (state, town)], [(625, 6.25, "MA"), (75, 0.75, "Boston")])


if __name__ == "__main__":
    unittest.main()
