"""Illinois: rates by street address from the Department of Revenue's address file, with
groceries and drugs at rates of their own and shipping taxed as most of the goods are.
No network."""

import unittest
from collections import Counter
from datetime import date
from decimal import Decimal

from taxengine import Address, CartLine, TaxEngine, UnknownZipError, calculate_cart
from taxengine.states import illinois
from taxengine.states.illinois import update_rates

D = Decimal


CHICAGO, ANTIOCH, ANTIOCH_CBD, LAKE_COUNTY = "01600011R00", "04900022R00", "04900022R02", "04950006R00"


def rates(location, kind="rate"):
    """A location's rate in the files (tests don't pin the rates, which change each January and July)."""
    illinois.RATES._load()
    return Decimal(illinois.RATES.locations[location][kind])


def tax(location, kind="rate", amount="100"):
    return (Decimal(amount) * rates(location, kind)).quantize(Decimal("0.01"))


class IllinoisTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"IL"}, resolvers={"IL": illinois.address_resolver()})

    def tax(self, line1, city, zip_code, **kw):
        return self.engine.calculate(zip_code, "100", "IL", address=Address(line1, city, "IL", zip_code), **kw)

    def test_rates_by_address(self):
        chicago = self.tax("233 S Wacker Dr", "Chicago", "60606")
        self.assertEqual((chicago.total_tax, chicago.region), (tax(CHICAGO), "Chicago (Cook), Illinois"))
        self.assertEqual([(l.layer, l.rate) for l in chicago.layers if l.rate],
                         [("state", D("0.0625")), ("special", rates(CHICAGO) - D("0.0625"))])
        food = self.tax("233 S Wacker Dr", "Chicago", "60606", reduced=True)
        self.assertEqual((food.total_tax, food.layers[0].rate), (tax(CHICAGO, "groceries"), 0))     # no state tax
        drugs = self.tax("233 S Wacker Dr", "Chicago", "60606", kind="drugs")
        self.assertEqual((drugs.total_tax, drugs.layers[0].rate), (tax(CHICAGO, "drugs"), D("0.01")))

    def test_business_district(self):
        # 381 2nd St, Antioch is in the Antioch Central Business District (1% more); its neighbor isn't.
        self.assertEqual(self.tax("381 2nd St", "Antioch", "60002").total_tax, tax(ANTIOCH_CBD))
        self.assertEqual(self.tax("383 2nd Street", "Antioch", "60002").total_tax, tax(ANTIOCH))
        self.assertGreater(rates(ANTIOCH_CBD), rates(ANTIOCH))

    def test_address_not_in_the_file(self):
        # A street the file doesn't list, and a PO box, get what most of the ZIP and city has:
        # most "Antioch" addresses are outside the village, in unincorporated Lake County.
        self.assertEqual(self.tax("99999 Nowhere Rd", "Antioch", "60002").source, "il-zip-city")
        self.assertEqual(self.tax("PO Box 12", "Antioch", "60002").region, "Lake County, Illinois")
        self.assertEqual(self.tax("PO Box 12", "Antioch", "60002").total_tax, tax(LAKE_COUNTY))
        self.assertEqual(self.tax("1 Main St", "Not A Town", "60606").total_tax, tax(CHICAGO))
        with self.assertRaises(UnknownZipError):
            self.tax("1 Main St", "Chicago", "69999")

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "60606", "IL", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
        ], address=Address("233 S Wacker Dr", "Chicago", "IL", "60606"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": tax(CHICAGO, "groceries"), "candy": tax(CHICAGO), "aspirin": tax(CHICAGO, "drugs"),
                          "prescription": tax(CHICAGO, "drugs"), "e-book": D("0.00"), "download": tax(CHICAGO),
                          "app": D("0.00")})

    def test_shipping_follows_most_of_the_goods(self):
        address = Address("233 S Wacker Dr", "Chicago", "IL", "60606")

        def shipping(*lines):
            cart = calculate_cart(self.engine, "60606", "IL", [CartLine(str(i), D(price), category=category)
                                                               for i, (price, category) in enumerate(lines)],
                                  shipping="10", address=address)
            return cart.shipping.tax.total_tax

        self.assertEqual(shipping(("60", "digital_books"), ("40", "general")), D("0.00"))      # mostly exempt
        self.assertEqual(shipping(("40", "digital_books"), ("60", "general")), tax(CHICAGO, amount="10"))
        self.assertEqual(shipping(("60", "food_and_food_ingredients"), ("40", "general")),
                         tax(CHICAGO, "groceries", amount="10"))
        self.assertEqual(shipping(("50", "food_and_food_ingredients"), ("50", "general")), tax(CHICAGO, amount="10"))

    def test_file_conversion(self):
        a, b = ("00100013R00", ("0.08", "0.01", "0.01")), ("00100013R01", ("0.09", "0.01", "0.01"))
        rows = [("1", "MAIN ST", "QUINCY", "62301") + a, ("3", "MAIN ST", "QUINCY", "62301") + b,
                ("5", "MAIN ST", "QUINCY", "62301") + b, ("2", "MAIN ST", "QUINCY", "62301") + a,
                ("1", "ELM ST", "QUINCY", "62301") + a, ("1", "OAK ST", "QUINCY", "62301") + b]
        streets = update_rates.summarize(rows)
        numbers = {("62301", "QUINCY", "MAIN ST"): [(n, loc, rates) for n, _s, _c, _z, loc, rates in rows[:4]]}
        zip_cities, street_rows, rates = update_rates.build(streets, numbers)
        self.assertEqual(zip_cities, [("62301", "QUINCY", "00100013R00", 6)])     # 3 of 6 addresses, lower rate on a tie
        self.assertEqual(street_rows, [("62301", "MAIN ST", 3, 5, "O", "QUINCY", "00100013R01"),
                                       ("62301", "OAK ST", "", "", "", "QUINCY", "00100013R01")])
        self.assertEqual(rates["00100013R01"], ("0.09", "0.01", "0.01"))
        self.assertEqual(Counter(update_rates._percent(x) for x in ("10.25", "6.5", "")),
                         Counter({"0.1025": 1, "0.065": 1, "0": 1}))
        self.assertEqual([p[0] for p in update_rates.half_years(date(2026, 12, 31))], ["Jan2027", "Jul2026", "Jan2026"])
        old = {"X": {"name": "Quincy", "rate": "0.08", "drugs": "0.01", "groceries": "0.01"}}
        new = {"X": {"name": "Quincy", "rate": "0.085", "drugs": "0.01", "groceries": "0.01"}}
        self.assertEqual(update_rates.changes(old, new), ["Quincy (X): 0.08/0.01/0.01 -> 0.085/0.01/0.01"])


if __name__ == "__main__":
    unittest.main()
