"""New York: 4% plus the county's or city's tax; clothing under $110 an item at the
place's clothing rate. No network."""

import unittest
from decimal import Decimal

from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.new_york import COUNTY_RATES, CITY_RATES, SETUP as new_york

D = Decimal


class NewYorkTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"NY"}, resolvers={"NY": new_york.address_resolver()})

    def tax(self, zip_code, city, amount="100", **kw):
        return self.engine.calculate(zip_code, amount, "NY", address=Address("1 Main St", city, "NY", zip_code), **kw)

    def test_rates_by_place(self):
        for zip_code, city, total, region in (
                ("10001", "New York", "8.88", "New York City, New York"),
                ("11201", "Brooklyn", "8.88", "New York City, New York"),
                ("10701", "Yonkers", "8.88", "Yonkers city, New York"),       # Yonkers: 1/2% more than Westchester
                ("10701", "", "8.88", "Yonkers city, New York"),               # the city covering most of the ZIP
                ("10601", "White Plains", "8.38", "White Plains city, New York"),
                ("14201", "Buffalo", "8.75", "Erie County, New York"),
                ("12866", "Saratoga Springs", "7.00", "Saratoga Springs city, New York"),
                ("06390", "Fishers Island", "8.75", "Suffolk County, New York")):
            with self.subTest(zip_code=zip_code, city=city):
                result = self.tax(zip_code, city)
                self.assertEqual((result.total_tax, result.region), (D(total), region))
        layers = {l.layer: l for l in self.tax("10001", "New York").layers if l.rate}
        self.assertEqual((layers["state"].rate, layers["county"].rate), (D("0.04"), D("0.04875")))
        self.assertEqual(layers["county"].jurisdiction, "New York City (reporting code 8081)")

    def test_clothing_under_110(self):
        def clothing(zip_code, city, price):
            cart = calculate_cart(self.engine, zip_code, "NY", [CartLine("shirt", D(price), category="clothing")],
                                  address=Address("1 Main St", city, "NY", zip_code))
            return cart.lines[0].tax.total_tax

        self.assertEqual(clothing("10001", "New York", "100"), D("0.00"))       # exempt in New York City
        self.assertEqual(clothing("10001", "New York", "110"), D("9.76"))       # $110 or more: the full rate
        self.assertEqual(clothing("14201", "Buffalo", "100"), D("4.75"))        # Erie's local tax only
        self.assertEqual(clothing("13815", "Norwich", "100"), D("1.50"))        # Norwich, not Chenango County (0)
        self.assertEqual(clothing("13815", "Oxford", "100"), D("0.00"))
        cart = calculate_cart(self.engine, "14201", "NY", [CartLine("socks", D("20"), quantity=6, category="clothing")],
                              address=Address("1 Main St", "Buffalo", "NY", "14201"))
        self.assertEqual(cart.lines[0].tax.total_tax, D("5.70"))     # $120 for six pairs at $20 each: $20 a pair

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "10001", "NY", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], address=Address("1 Main St", "New York", "NY", "10001"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("8.88"), "water": D("8.88"), "vitamins": D("0.00"),
                          "aspirin": D("0.00"), "e-book": D("0.00"), "app": D("8.88"), "newspaper": D("0.00")})

    def test_shipping_taxed_in_full_with_any_taxed_goods(self):
        def shipping(*lines):
            cart = calculate_cart(self.engine, "10001", "NY",
                                  [CartLine(str(i), D(p), category=c) for i, (p, c) in enumerate(lines)],
                                  shipping="10", address=Address("1 Main St", "New York", "NY", "10001"))
            return cart.shipping.tax.total_tax

        self.assertEqual(shipping(("90", "food_and_food_ingredients"), ("10", "candy")), D("0.89"))
        self.assertEqual(shipping(("90", "food_and_food_ingredients")), D("0.00"))
        self.assertEqual(shipping(("50", "clothing")), D("0.00"))      # clothing exempt in New York City

    def test_rates_match_the_publications(self):
        # Publication 718's rates run from 7% to 8 7/8%; a city's clothing rate is never above its general local rate.
        for name, (rate, clothing, code) in list(COUNTY_RATES.items()) + [(c, r[1:]) for c, r in CITY_RATES.items()]:
            with self.subTest(name):
                self.assertTrue(D("0.07") <= D(rate) <= D("0.08875"))
                self.assertLessEqual(D(clothing), D(rate) - D("0.04"))
                self.assertRegex(code, r"^\d{4}$")


if __name__ == "__main__":
    unittest.main()
