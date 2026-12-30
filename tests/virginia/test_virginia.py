"""Virginia: 4.3% state tax, 1% local everywhere, regional taxes by county or city, and
groceries at 1%. No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.virginia import SETUP as virginia

D = Decimal


class VirginiaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"VA"}, resolvers={"VA": virginia.address_resolver()})

    def address(self, zip_code, city):
        return Address("1 Main St", city, "VA", zip_code)

    def test_the_county_or_city_decides(self):
        for zip_code, city, tax, region in (
                ("24060", "Blacksburg", "5.30", "Montgomery County, Virginia"),         # no regional tax
                ("22201", "Arlington", "6.00", "Arlington County, Virginia"),          # Northern Virginia
                ("23451", "Virginia Beach", "6.00", "Virginia Beach city, Virginia"),  # Hampton Roads
                ("23219", "Richmond", "6.00", "Richmond city, Virginia"),              # Central Virginia
                ("23185", "Williamsburg", "7.00", "Williamsburg city, Virginia"),      # Hampton Roads + Historic Triangle
                ("24541", "Danville", "6.30", "Danville city, Virginia"),              # 1% for school construction
                ("22030", "", "6.00", "Fairfax County, Virginia"),       # an independent city inside a county: the ZIP decides
                ("22030", "Fairfax", "6.00", "Fairfax city, Virginia"),  # ... or the city
                ("23218", "Richmond", "6.00", "Richmond city, Virginia"),   # a PO box ZIP: the city decides
                ("22313", "", "6.00", "Virginia"),       # no place found: every 223 ZIP is in Northern Virginia
                ("37642", "", "5.30", "Scott County, Virginia")):        # a Tennessee-prefix ZIP that reaches into Virginia
            with self.subTest(zip_code=zip_code, city=city):
                result = self.engine.calculate(zip_code, "100", "VA", address=self.address(zip_code, city))
                self.assertEqual((result.total_tax, result.region), (D(tax), region))

    def test_groceries_pay_1_percent_everywhere(self):
        for zip_code, city in (("24060", "Blacksburg"), ("23185", "Williamsburg"), ("24541", "Danville")):
            with self.subTest(zip_code):
                cart = calculate_cart(self.engine, zip_code, "VA", [
                    CartLine("bread", D("100"), category="food_and_food_ingredients"),
                    CartLine("candy", D("100"), category="candy"),
                    CartLine("soda", D("100"), category="soft_drinks"),
                    CartLine("water", D("100"), category="bottled_water")], address=self.address(zip_code, city))
                self.assertEqual({l.tax.total_tax for l in cart.lines}, {D("1.00")})

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "23219", "VA", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("cd-software", D("100"), category="prewritten_software"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=self.address("23219", "Richmond"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("6.00"), "vitamins": D("6.00"), "aspirin": D("0.00"), "hot-meal": D("6.00"),
                          "e-book": D("0.00"), "cd-software": D("6.00"), "download": D("0.00"), "app": D("0.00"),
                          "newspaper": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # shipping listed separately: not taxed

    def test_the_invoice_shows_the_state_and_local_tax(self):
        result = self.engine.calculate("23185", "100", "VA", address=self.address("23185", "Williamsburg"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["percentage"], l["tax_rate_data"]["jurisdiction"])
                          for l in tax_amounts_for(result)], [(430, 4.3, "VA"), (270, 2.7, "Williamsburg city")])
        food = self.engine.calculate("23185", "100", "VA", address=self.address("23185", "Williamsburg"), reduced=True)
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(food)],
                         [(100, "Williamsburg city")])


if __name__ == "__main__":
    unittest.main()
