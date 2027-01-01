"""Hawaii: the general excise tax at its pass-on rates, 4.712% with a county surcharge and
4.166% without, the surcharges' end in 2031, and the product rules. No network."""

import unittest
from datetime import date
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.hawaii import SETUP as hawaii

D = Decimal


class HawaiiTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"HI"}, resolvers={"HI": hawaii.address_resolver()})
        self.addCleanup(setattr, hawaii.local_tax, "today", hawaii.local_tax.today)

    def tax(self, zip_code, city):
        return self.engine.calculate(zip_code, "1000", "HI", address=Address("1 Main St", city, "HI", zip_code))

    def test_each_county(self):
        for zip_code, city, county, total in (("96813", "Honolulu", "Honolulu County", "47.12"),
                                               ("96720", "Hilo", "Hawaii County", "47.12"),
                                               ("96766", "Lihue", "Kauai County", "47.12"),
                                               ("96793", "Wailuku", "Maui County", "47.12"),
                                               ("96742", "Kalaupapa", "Kalawao County", "41.66")):
            with self.subTest(county):
                result = self.tax(zip_code, city)
                self.assertEqual((result.total_tax, result.region), (D(total), f"{county}, Hawaii"))
                self.assertEqual(result.combined_rate, D(total) / 1000)

    def test_the_surcharge_covers_the_tax_on_the_tax(self):
        # $1,000 plus $47.12 passed on: 4.5% of $1,047.12 is $47.12, all of the tax owed.
        self.assertEqual((D("1047.12") * D("0.045")).quantize(D("0.01")), self.tax("96813", "Honolulu").total_tax)

    def test_the_surcharges_end_in_2031(self):
        hawaii.local_tax.today = lambda: date(2031, 1, 1)
        self.assertEqual(self.tax("96813", "Honolulu").total_tax, D("41.66"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "96813", "HI", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=Address("1 Main St", "Honolulu", "HI", "96813"))
        self.assertEqual({l.line_id for l in cart.lines if l.tax.total_tax}, {"bread", "aspirin", "app", "newspaper"})
        self.assertEqual({l.tax.total_tax for l in cart.lines if l.tax.total_tax}, {D("4.71")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.47"))

    def test_the_invoice_shows_the_state_and_the_county(self):
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(self.tax("96793", "Wailuku"))],
                         [(4166, "HI"), (546, "Maui County")])


if __name__ == "__main__":
    unittest.main()
