"""Missouri: rates from the Department of Revenue's files in taxengine/states/missouri/sst-files/.
No network.

Missouri's tax is the 4.225% state rate plus county, city and district taxes. A remote
seller collects the use tax, which many places charge at a lower rate or not at all, so
the engine uses the rate file's interstate (use tax) rates. Food pays a 1.225% state rate
plus the full local taxes."""

import unittest
from datetime import date
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.missouri import SETUP as missouri
from taxengine.states.missouri.update_dor_files import sst_boundary_row, sst_rates

D = Decimal


def invoice_lines(result):
    return [(a["tax_rate_data"]["jurisdiction"], a["amount"]) for a in tax_amounts_for(result)]


class MissouriTest(unittest.TestCase):
    def setUp(self):
        if not missouri.rates_ready():
            self.skipTest("no Missouri files in sst-files/")
        resolver = missouri.address_resolver()
        resolver.today = lambda: date(2027, 2, 1)
        self.engine = TaxEngine(collect_in={"MO"}, resolvers={"MO": resolver})

    def tax(self, line1, city, zip_code, reduced=False):
        return self.engine.calculate(zip_code, "100", "MO", address=Address(line1, city, "MO", zip_code),
                                     reduced=reduced)

    def test_the_use_tax_rates(self):
        for line1, city, zip_code, lines in (
                # Jackson County has no use tax; Kansas City's is 3.25%
                ("414 E 12th St", "Kansas City", "64106", [("MO", 423), ("City of Kansas City", 325)]),
                # St. Louis's use tax (4.788%) is lower than its sales tax (5.454%)
                ("1200 Market St", "St. Louis", "63103", [("MO", 423), ("City of St. Louis", 478)]),
                ("303 E Third St", "Joplin", "64801", [("MO", 422), ("Jasper County", 138), ("City of Joplin", 313)])):
            with self.subTest(city):
                self.assertEqual(invoice_lines(self.tax(line1, city, zip_code)), lines)

    def test_a_district_on_the_street(self):
        # 1000 E Broadway, Columbia, is in a community improvement district with a use tax.
        result = self.tax("1000 E Broadway", "Columbia", "65201")
        self.assertEqual(result.total_tax, D("9.48"))
        self.assertIn("City of Columbia", [j for j, _ in invoice_lines(result)])

    def test_food_pays_the_lower_state_rate(self):
        self.assertEqual(self.tax("414 E 12th St", "Kansas City", "64106", reduced=True).total_tax, D("4.48"))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "64106", "MO", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("e-book", D("100"), category="digital_books"),
        ], shipping="10", address=Address("414 E 12th St", "Kansas City", "MO", "64106"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("4.48"), "candy": D("4.48"), "vitamins": D("7.48"), "aspirin": D("7.48"),
                          "prescription": D("0.00"), "newspaper": D("7.48"), "app": D("0.00"), "e-book": D("0.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.47"))     # shipping: in the share of taxed goods


class FileLayoutTest(unittest.TestCase):
    """The Department's files are the SST layout with columns in another order."""

    def test_rate_rows(self):
        rows = [["state", "type"], ["29", "1", "65000", "4.788E-2", "5.454E-2", "0.045", "0.05166", "20200301",
                                    "20291231"], ["", "", ""]]
        self.assertEqual(sst_rates(rows), [["29", "01", "65000", "0.05454", "0.04788", "0.05166", "0.045",
                                            "20200301", "20291231"]])

    def test_boundary_districts_become_triples(self):
        row = [""] * 90
        row[29:32] = ["ST", "EMG00001", "63"]       # district 1
        row[32], row[51], row[70] = "ST", "AMB00041", "63"      # district 2: source, code, type blocks
        row[69] = "00000-099-010"       # the row's jurisdiction code, in district 20's code field
        out = sst_boundary_row(row)
        self.assertEqual(out[29:35], ["ST", "EMG00001", "63", "ST", "AMB00041", "63"])
        self.assertNotIn("00000-099-010", out)


if __name__ == "__main__":
    unittest.main()
