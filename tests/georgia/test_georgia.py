"""Georgia: rates from its SST files in taxengine/states/georgia/sst-files/, and
groceries taxed at the local rate only (a "reduced" product rule). No network.

Expected rates are Georgia's posted rates for Q1 2027 (state 4% plus county taxes,
plus Atlanta's 1.9% city tax). Update them when a new quarter's files change them."""

import unittest
from datetime import date
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.shared.sst_files import parse_street
from taxengine.states.georgia import SETUP as georgia

D = Decimal


class GeorgiaRatesTest(unittest.TestCase):
    def setUp(self):
        if not georgia.rates_ready():
            self.skipTest("no Georgia files in sst-files/")
        self.engine = TaxEngine(collect_in={"GA"}, resolvers={"GA": georgia.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("30303", "Fulton County (121)", "0.089"),     # Atlanta
                                       ("31401", "Chatham County (051)", "0.07"),     # Savannah
                                       ("31901", "Muscogee County (215)", "0.09")]:   # Columbus
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "GA")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))
                self.assertEqual(result.layers[0].rate, D("0.04"))

    def test_atlanta_invoice_lines_name_each_jurisdiction(self):
        result = self.engine.calculate("30303", "100", "GA")
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)],
                         [("GA", 400), ("Fulton County", 300), ("City of Atlanta", 190)])

    def test_groceries_pay_local_tax_only(self):
        food = self.engine.calculate("30303", "100", "GA", reduced=True)
        self.assertEqual((food.combined_rate, food.total_tax), (D("0.049"), D("4.90")))
        self.assertNotIn("state", [l.layer for l in food.balanced_layers()])      # no 0% state line on the invoice

        cart = calculate_cart(self.engine, "30303", "GA", [
            CartLine("bread", D("10"), category="food_and_food_ingredients"),
            CartLine("cola", D("10"), category="soft_drinks"),
            CartLine("vitamins", D("10"), category="dietary_supplements"),
            CartLine("hot-meal", D("10"), category="prepared_food"),
            CartLine("e-book", D("10"), category="digital_books"),
            CartLine("app", D("10"), category="software_as_a_service"),
        ], shipping="12")
        taxes = {l.line_id: l.tax.total_tax for l in cart.lines}
        self.assertEqual(taxes, {"bread": D("0.49"), "cola": D("0.49"), "vitamins": D("0.89"),
                                 "hot-meal": D("0.89"), "e-book": D("0.89"), "app": D("0.00")})
        # Delivery is taxed in the share of taxed goods (5 of 6), at the full rate.
        self.assertEqual(cart.shipping.tax.amount, D("10.00"))
        self.assertEqual(cart.shipping.tax.total_tax, D("0.89"))

    def test_every_zip_has_a_rate_and_a_lower_food_rate(self):
        resolver = georgia.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "GA", zip_code))
            self.assertTrue(D("0.06") <= row.combined <= D("0.09"), (zip_code, row.combined))
            self.assertEqual(row.reduced.state_rate, 0, zip_code)
            self.assertLess(row.reduced.combined, row.combined, zip_code)

    def test_street_address_on_a_road_with_and_without_a_direction(self):
        # GA Highway 112 is in Mitchell County; GA Highway 112 S, in the same ZIP, is in Worth County.
        resolver = georgia.address_resolver()
        juris, source = resolver.find(Address("11400 GA Highway 112", "", "GA", "31705"))
        self.assertEqual((juris.county, source), ("205", "sst-address"))
        juris, source = resolver.find(Address("11400 GA Highway 112 S", "", "GA", "31705"))
        self.assertEqual((juris.county, source), ("321", "sst-address"))

    def test_files_for_next_quarter_are_used_before_it_starts(self):
        # The SST site posts only the latest files, so a state added mid-quarter may only
        # have next quarter's areas; they still give a rate, with today's rates.
        resolver = georgia.address_resolver()
        resolver.today = lambda: date(2020, 1, 1)
        self.assertIsNotNone(resolver.resolve(Address("", "", "GA", "30303")))


class GeorgiaRulesTest(unittest.TestCase):
    def test_rules(self):
        rules = TaxEngine(collect_in={"GA"}).taxability["GA"]
        expect = {"food_and_food_ingredients": "reduced", "candy": "reduced", "soft_drinks": "reduced",
                  "prepared_food": "yes", "dietary_supplements": "yes", "prescription_drugs": "no",
                  "prewritten_software": "yes", "prewritten_software_electronic": "no",
                  "software_as_a_service": "no", "digital_books": "yes", "printed_newspapers": "yes",
                  "delivery_charges": "proportional"}
        self.assertEqual({c: rules[c].taxable for c in expect}, expect)

    def test_more_street_suffixes(self):
        self.assertEqual(parse_street("6 Sleepy Hollow").suffix, "HOLW")
        self.assertEqual(parse_street("301 Heritage Heights").suffix, "HTS")
        self.assertEqual(parse_street("216 Riverwood Glen"), parse_street("216 RIVERWOOD GLN"))


if __name__ == "__main__":
    unittest.main()
