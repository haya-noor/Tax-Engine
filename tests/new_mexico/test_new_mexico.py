"""New Mexico: the state gross receipts tax plus each city's or county area's local rate,
from the rate schedule of July 1, 2026, and the product rules. No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.new_mexico import SETUP as new_mexico
from taxengine.states.new_mexico.update_local_tax import plain, schedule_rates

D = Decimal


class NewMexicoTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"NM"}, resolvers={"NM": new_mexico.address_resolver()})

    def tax(self, zip_code, city):
        return self.engine.calculate(zip_code, "1000", "NM", address=Address("1 Main St", city, "NM", zip_code))

    def test_city_and_county_rates(self):
        for zip_code, city, total in (("87102", "Albuquerque", "76.25"),        # schedule: 7.625%
                                      ("87501", "Santa Fe", "81.88"),           # 8.1875%
                                      ("88001", "Las Cruces", "83.90"),         # 8.39%
                                      ("87532", "Española", "86.88"),           # 8.6875%, Rio Arriba County part
                                      ("87532", "Espanola", "86.88"),           # spelled without the tilde
                                      ("87124", "Rio Rancho", "74.38"),         # 7.4375%, Sandoval County
                                      ("87544", "Los Alamos", "76.88"),         # city and county: 7.6875%
                                      ("88240", "Hobbs", "65.63")):             # 6.5625%
            with self.subTest(city):
                self.assertEqual(self.tax(zip_code, city).total_tax, D(total))

    def test_outside_a_city_the_county_rate(self):
        result = self.tax("87124", "")      # Rio Rancho's ZIP is mostly unincorporated Sandoval County
        self.assertEqual((result.total_tax, result.region), (D("61.25"), "Sandoval County, New Mexico"))

    def test_a_zip_from_a_neighbouring_state(self):
        # An El Paso, Texas ZIP whose New Mexico part is Sunland Park: 8.19%
        self.assertEqual(self.tax("79922", "Sunland Park").total_tax, D("81.90"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "87102", "NM", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=Address("1 Main St", "Albuquerque", "NM", "87102"))
        self.assertEqual({l.line_id for l in cart.lines if l.tax.total_tax}, {"bread", "app"})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.76"))

    def test_the_invoice_shows_the_state_and_the_place(self):
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(self.tax("87102", "Albuquerque"))],
                         [(4875, "NM"), (2750, "Albuquerque and Bernalillo County")])


class ScheduleTest(unittest.TestCase):
    ROWS = [["", "           GROSS RECEIPTS AND COMPENSATING TAX RATE SCHEDULE"],
            ["", "                           Effective July 1,2026 through June 30, 2027"],
            ["", "BERNALILLO", "Location Code", "%"],
            ["", "Remainder of County", "02-002", "0.061875"],
            ["", "Albuquerque", "02-100", "0.07625"],
            ["", "Albuquerque Downtown TIF (MRA)", "02-701", "0.07625"],
            ["", "Isleta Pueblo (1)", "02-221", "0"],
            ["", "Village of Tijeras", "02-318", "0.08075"],
            ["", "DONA ANA", "Location Code", "%"],
            ["", "Anthony  ", "07-507", "0.08127500000000001"]]

    def test_reads_places_and_leaves_out_districts(self):
        import taxengine.states.new_mexico.update_local_tax as update
        counties = update.COUNTIES
        update.COUNTIES = {"001": "Bernalillo County", "013": "Doña Ana County"}
        self.addCleanup(setattr, update, "COUNTIES", counties)
        start, rates = schedule_rates(self.ROWS)
        self.assertEqual(str(start), "2026-07-01")
        self.assertEqual(rates, {("Bernalillo County", ""): D("0.061875"), ("Bernalillo County", "ALBUQUERQUE"): D("0.07625"),
                                 ("Bernalillo County", "TIJERAS"): D("0.08075"), ("Doña Ana County", "ANTHONY"): D("0.081275")})

    def test_names(self):
        self.assertEqual([plain(n) for n in ("Española", "Santa Fe (city)", "Rio Rancho (Bernalillo)", "Elephant Butte*")],
                         ["ESPANOLA", "SANTA FE", "RIO RANCHO", "ELEPHANT BUTTE"])


if __name__ == "__main__":
    unittest.main()
