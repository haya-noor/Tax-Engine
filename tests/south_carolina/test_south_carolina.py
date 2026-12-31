"""South Carolina: 6% state tax plus each county's local taxes, Myrtle Beach's tourism tax,
and unprepared food at the county's food rate only. No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.south_carolina import SETUP as south_carolina

D = Decimal


class SouthCarolinaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"SC"}, resolvers={"SC": south_carolina.address_resolver()})

    def address(self, zip_code, city):
        return Address("1 Main St", city, "SC", zip_code)

    def tax(self, zip_code, city, reduced=False):
        result = self.engine.calculate(zip_code, "100", "SC", address=self.address(zip_code, city), reduced=reduced)
        return result.total_tax, result.region

    def test_the_county_decides(self):
        for zip_code, city, tax, region in (
                ("29601", "Greenville", "6.00", "Greenville County, South Carolina"),     # no local tax
                ("29730", "Rock Hill", "7.00", "York County, South Carolina"),            # CP
                ("29201", "Columbia", "8.00", "Richland County, South Carolina"),         # TT, LO
                ("29401", "Charleston", "9.00", "Charleston County, South Carolina"),     # ECI, TT, LO
                ("29582", "North Myrtle Beach", "8.00", "Horry County, South Carolina"),  # ECI, TT
                ("29587", "", "9.00", "South Carolina")):   # a PO box ZIP and no city: the highest rate nearby
            with self.subTest(zip_code=zip_code, city=city):
                self.assertEqual(self.tax(zip_code, city), (D(tax), region))

    def test_myrtle_beach_adds_its_tourism_tax_when_the_city_says_so(self):
        self.assertEqual(self.tax("29577", "Myrtle Beach"), (D("9.00"), "Myrtle Beach city, South Carolina"))
        self.assertEqual(self.tax("29587", "Myrtle Beach"), (D("9.00"), "Myrtle Beach city, South Carolina"))
        self.assertEqual(self.tax("29577", ""), (D("8.00"), "Horry County, South Carolina"))

    def test_unprepared_food_pays_only_the_county_food_rate(self):
        for zip_code, city, tax in (("29401", "Charleston", "2.00"), ("29201", "Columbia", "2.00"),
                                    ("29631", "Clemson", "1.00"), ("29577", "Myrtle Beach", "0.00"),
                                    ("29601", "Greenville", "0.00")):
            with self.subTest(zip_code):
                cart = calculate_cart(self.engine, zip_code, "SC", [
                    CartLine("bread", D("100"), category="food_and_food_ingredients"),
                    CartLine("candy", D("100"), category="candy"),
                    CartLine("soda", D("100"), category="soft_drinks"),
                    CartLine("water", D("100"), category="bottled_water")], address=self.address(zip_code, city))
                self.assertEqual({l.tax.total_tax for l in cart.lines}, {D(tax)})

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "29730", "SC", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=self.address("29730", "Rock Hill"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("7.00"), "vitamins": D("7.00"), "aspirin": D("7.00"), "prescription": D("0.00"),
                          "e-book": D("0.00"), "download": D("0.00"), "app": D("7.00"), "newspaper": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.35"))    # shipping: taxed in the share of taxed goods

    def test_the_invoice_shows_the_state_and_county_tax(self):
        result = self.engine.calculate("29401", "100", "SC", address=self.address("29401", "Charleston"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["percentage"], l["tax_rate_data"]["jurisdiction"])
                          for l in tax_amounts_for(result)], [(600, 6.0, "SC"), (300, 3.0, "Charleston County")])
        food = self.engine.calculate("29401", "100", "SC", address=self.address("29401", "Charleston"), reduced=True)
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(food)],
                         [(200, "Charleston County")])


if __name__ == "__main__":
    unittest.main()
