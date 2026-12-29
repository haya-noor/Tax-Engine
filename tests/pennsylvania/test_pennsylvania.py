"""Pennsylvania: 6% set in statute, plus 1% in Allegheny County and 2% in Philadelphia by
where the sale is delivered. No network."""

import unittest
from datetime import date
from decimal import Decimal
from unittest import mock

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.shared.tax_calculator import LocalTaxError
from taxengine.states.pennsylvania import SETUP as pennsylvania

D = Decimal


class PennsylvaniaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"PA"}, resolvers={"PA": pennsylvania.address_resolver()})

    def tax(self, zip_code, city=""):
        return self.engine.calculate(zip_code, "100", "PA", address=Address("1 Main St", city, "PA", zip_code))

    def test_the_county_decides(self):
        for zip_code, city, tax, region in (
                ("15222", "Pittsburgh", "7.00", "Pittsburgh city, Allegheny County, Pennsylvania"),
                ("19103", "Philadelphia", "8.00", "Philadelphia city, Philadelphia County, Pennsylvania"),
                ("17101", "Harrisburg", "6.00", "Harrisburg city, Dauphin County, Pennsylvania"),
                ("15237", "Pittsburgh", "7.00", "Ross township, Allegheny County, Pennsylvania"),    # a postal city, not a place: the ZIP decides
                ("15003", "Ambridge", "6.00", "Ambridge borough, Beaver County, Pennsylvania"),     # a ZIP in two counties: the city picks
                ("15003", "Leetsdale", "7.00", "Leetsdale borough, Allegheny County, Pennsylvania"),
                ("19118", "", "8.00", "Philadelphia city, Philadelphia County, Pennsylvania"),     # mostly Philadelphia
                ("17105", "Harrisburg", "6.00", "Harrisburg city, Dauphin County, Pennsylvania"),   # a PO box ZIP: the city decides
                ("15230", "", "7.00", "Pennsylvania"),       # no place found: every 152 ZIP is in Allegheny County
                ("19101", "", "8.00", "Pennsylvania")):      # no place found and mixed neighbours: the highest rate
            with self.subTest(zip_code=zip_code, city=city):
                result = self.tax(zip_code, city)
                self.assertEqual((result.total_tax, result.region), (D(tax), region))

    def test_the_local_tax_applies_from_2026(self):
        local = pennsylvania.local_tax
        with mock.patch.object(local, "today", lambda: date(2025, 12, 31)):
            self.assertEqual(self.tax("19103", "Philadelphia").total_tax, D("6.00"))
        with mock.patch.object(local, "today", lambda: date(2026, 1, 1)):
            self.assertEqual(self.tax("19103", "Philadelphia").total_tax, D("8.00"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "19103", "PA", [
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("handbag", D("100"), category="clothing_accessories"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], address=Address("1 Main St", "Philadelphia", "PA", "19103"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"shirt": D("0.00"), "handbag": D("8.00"), "candy": D("0.00"), "soda": D("8.00"),
                          "water": D("0.00"), "vitamins": D("0.00"), "aspirin": D("0.00"), "hot-meal": D("8.00"),
                          "e-book": D("8.00"), "app": D("8.00"), "newspaper": D("0.00")})

    def test_shipping_is_taxed_in_the_share_of_taxable_goods(self):
        cart = calculate_cart(self.engine, "15222", "PA", [
            CartLine("lamp", D("100")), CartLine("shirt", D("100"), category="clothing")], shipping="10",
            address=Address("1 Main St", "Pittsburgh", "PA", "15222"))
        self.assertEqual(cart.shipping.tax.total_tax, D("0.35"))     # $5 of the $10 at 7%

    def test_the_invoice_shows_the_county_tax_as_its_own_line(self):
        state, county = tax_amounts_for(self.tax("19103", "Philadelphia"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["percentage"], l["tax_rate_data"]["jurisdiction"])
                          for l in (state, county)], [(600, 6.0, "PA"), (200, 2.0, "Philadelphia County")])

    def test_a_rate_of_its_own_is_refused_where_there_is_a_local_tax(self):
        with self.assertRaises(LocalTaxError):
            self.engine.calculate("19103", "100", "PA", rate=D("0.01"))


if __name__ == "__main__":
    unittest.main()
