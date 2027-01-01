"""Arizona: the 5.6% state rate plus the county's and city's rates on remote retail sales,
food at the city's food rate only, and the product rules. No network."""

import unittest
from datetime import date
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.arizona import SETUP as arizona
from taxengine.states.arizona.update_local_tax import city_name, latest_table, local_rates, rate_rows

D = Decimal


class ArizonaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"AZ"}, resolvers={"AZ": arizona.address_resolver()})

    def address(self, zip_code, city):
        return Address("1 Main St", city, "AZ", zip_code)

    def tax(self, zip_code, city, reduced=False):
        result = self.engine.calculate(zip_code, "100", "AZ", address=self.address(zip_code, city), reduced=reduced)
        return result.total_tax, result.region

    def test_state_county_and_city(self):
        for zip_code, city, tax, region in (
                ("85004", "Phoenix", "9.10", "Phoenix, Maricopa County, Arizona"),       # 5.6 + 0.7 + 2.8
                ("85701", "Tucson", "8.70", "Tucson, Pima County, Arizona"),             # 5.6 + 0.5 + 2.6
                ("86001", "Flagstaff", "9.39", "Flagstaff, Coconino County, Arizona"),   # 5.6 + 1.3 + 2.486
                ("85364", "Yuma", "8.41", "Yuma, Yuma County, Arizona"),                 # a city named like its county
                ("85142", "Queen Creek", "8.55", "Queen Creek, Maricopa County, Arizona"),  # in a mostly Pinal ZIP
                ("84536", "Monument Valley", "6.43", "Navajo County, Arizona")):         # a Utah ZIP reaching in
            with self.subTest(zip_code=zip_code, city=city):
                self.assertEqual(self.tax(zip_code, city), (D(tax), region))

    def test_an_address_outside_the_named_city_pays_the_county_rate(self):
        self.assertEqual(self.tax("85142", "San Tan Valley")[0], D("8.95"))      # 5.6 + 1.1 + 2.25
        self.assertEqual(self.tax("85142", "")[1], "Pinal County, Arizona")       # no city: the ZIP's largest part

    def test_food_pays_only_the_citys_food_rate(self):
        for zip_code, city, tax in (("85281", "Tempe", "1.80"), ("85364", "Yuma", "1.70"),
                                    ("85004", "Phoenix", "0.00"), ("85701", "Tucson", "0.00")):
            with self.subTest(city):
                self.assertEqual(self.tax(zip_code, city, reduced=True)[0], D(tax))

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "85281", "AZ", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=self.address("85281", "Tempe"))
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("1.80"), "soda": D("1.80"), "vitamins": D("8.10"), "prescription": D("0.00"),
                          "aspirin": D("8.10"), "e-book": D("8.10"), "app": D("8.10"), "newspaper": D("8.10")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))     # stated separately

    def test_the_invoice_shows_the_state_and_the_local_tax(self):
        result = self.engine.calculate("85004", "100", "AZ", address=self.address("85004", "Phoenix"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(result)],
                         [(560, "AZ"), (350, "Phoenix and Maricopa County")])


class UpdaterTest(unittest.TestCase):
    TABLE = ("RegionCode,RegionName,BusinessCode,BusinessCodesName,TaxRate,TaxRateType,RateStartDate,RateEndDate\n"
             "MAR,MARICOPA,605,REMOTE,6.3,Percent,10/01/2019 0:00,12/31/9999 0:00\n"
             "MM,MARICOPA,605,REMOTE,2.5,Percent,1/01/2022 0:00,12/31/9999 0:00\n"
             "TE,TEMPE,605,REMOTE,1.8,Percent,10/01/2019 0:00,1/31/2027 0:00\n"
             "TE,TEMPE,605,REMOTE,2.0,Percent,2/01/2027 0:00,12/31/9999 0:00\n"
             "TE,TEMPE,606,REMOTE FOOD,1.8,Percent,1/01/2009 0:00,12/31/9999 0:00\n"
             "TE,TEMPE,017,RETAIL,1.8,Percent,7/01/2014 0:00,12/31/9999 0:00\n"
             "PZ,SPECIAL TAX DISTRICT PHOENIX,605,REMOTE,2.8,Percent,10/01/2025 0:00,12/31/2055 0:00\n")

    def test_the_newest_table_is_used(self):
        page = ('<a href="https://azdor.gov/sites/default/files/document/TPT_RATETABLE_ALL_11012026.csv">'
                '<a href="https://azdor.gov/sites/default/files/document/TPT_RATETABLE_ALL_12012026.csv">')
        self.assertEqual(latest_table(page)[0], date(2026, 12, 1))

    def test_rates_by_place_with_the_changes_ahead(self):
        rows = rate_rows(self.TABLE)
        self.assertNotIn(("city", "SPECIAL TAX DISTRICT PHOENIX", "605"), rows)
        self.assertEqual(local_rates(rows, ["MARICOPA, Maricopa County", "Maricopa County", "TEMPE, Maricopa County"],
                                     date(2026, 12, 1)), [
            ("Maricopa County", D("0.007"), D("0"), "", "Maricopa County"),
            ("Maricopa, Maricopa County", D("0.032"), D("0"), "", "Maricopa and Maricopa County"),
            ("Tempe, Maricopa County", D("0.025"), D("0.018"), "", "Tempe and Maricopa County"),
            ("Tempe, Maricopa County", D("0.027"), D("0.018"), date(2027, 2, 1), "Tempe and Maricopa County")])

    def test_census_names_become_the_tables(self):
        self.assertEqual([city_name(n) for n in ("Phoenix city", "Gilbert town", "St. Johns city",
                                                 "San Tan Valley CDP", "Anthem CDP")],
                         ["PHOENIX", "GILBERT", "ST JOHNS", "SAN TAN VALLEY", None])


if __name__ == "__main__":
    unittest.main()
