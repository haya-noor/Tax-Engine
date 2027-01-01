"""California: the 7.25% base rate plus each city's or unincorporated county area's
district taxes, and its product rules. No network."""

import csv
import io
import unittest
import zipfile
from datetime import date
from decimal import Decimal
from unittest import mock

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.california import HERE, SETUP as california
from taxengine.states.california.update_local_tax import city_name, rates, tables

D = Decimal


class CaliforniaTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"CA"}, resolvers={"CA": california.address_resolver()})
        self.on(date(2027, 2, 1))

    def on(self, day):
        patch = mock.patch.object(california.local_tax, "today", lambda: day)
        patch.start()
        self.addCleanup(patch.stop)

    def address(self, zip_code, city):
        return Address("1 Main St", city, "CA", zip_code)

    def tax(self, zip_code, city):
        result = self.engine.calculate(zip_code, "100", "CA", address=self.address(zip_code, city))
        return result.total_tax, result.region

    def test_the_city_or_the_unincorporated_county_decides(self):
        for zip_code, city, tax, region in (
                ("90012", "Los Angeles", "10.25", "Los Angeles, California"),
                ("94103", "San Francisco", "8.63", "San Francisco, California"),    # 8.625%
                ("91801", "Alhambra", "11.00", "Alhambra, California"),
                ("93505", "California City", "8.25", "California City, California"),
                ("93501", "Mojave", "8.25", "Kern County, California"),            # unincorporated Kern County
                ("96161", "Truckee", "9.00", "Truckee, California"),
                ("97635", "New Pine Creek", "7.25", "Modoc County, California")):  # an Oregon ZIP reaching into CA
            with self.subTest(zip_code=zip_code, city=city):
                self.assertEqual(self.tax(zip_code, city), (D(tax), region))

    def test_a_zip_shared_by_a_city_and_the_county_uses_the_named_city_else_the_larger_part(self):
        self.assertEqual(self.tax("90001", "Huntington Park")[1], "Huntington Park, California")
        self.assertEqual(self.tax("90001", "Florence")[1], "Los Angeles County, California")

    def test_a_rate_change_starts_on_its_day(self):
        self.on(date(2026, 12, 31))
        self.assertEqual(self.tax("90201", "Bell")[0], D("10.25"))
        self.on(date(2027, 1, 1))
        self.assertEqual(self.tax("90201", "Bell")[0], D("11.25"))

    def test_every_rate_is_the_base_rate_plus_a_district_tax(self):
        with open(HERE / "local_tax.csv", newline="", encoding="utf-8") as f:
            district = [D(r["rate"]) for r in csv.DictReader(f)]
        self.assertTrue(district)
        self.assertTrue(all(D(0) <= r <= D("0.045") for r in district))  # up to 11.75% (Lancaster, Palmdale)

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "92101", "CA", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("soda", D("100"), category="soft_drinks"),
            CartLine("water", D("100"), category="bottled_water"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("meal", D("100"), category="prepared_food"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("disc", D("100"), category="prewritten_software"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("news", D("100"), category="digital_newspapers"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=self.address("92101", "San Diego"))     # San Diego: 7.75%
        taxed = {l.line_id for l in cart.lines if l.tax.total_tax}
        self.assertEqual(taxed, {"soda", "vitamins", "meal", "aspirin", "shirt", "disc", "newspaper"})
        self.assertEqual({l.tax.total_tax for l in cart.lines if l.line_id in taxed}, {D("7.75")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))    # shipping by carrier, stated separately

    def test_the_invoice_shows_the_base_rate_and_the_district_taxes(self):
        result = self.engine.calculate("90012", "100", "CA", address=self.address("90012", "Los Angeles"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(result)],
                         [(725, "CA"), (300, "Los Angeles district taxes")])


class UpdaterTest(unittest.TestCase):
    def test_rate_tables_are_read_from_the_page(self):
        page = ('<a href="/taxes-and-fees/SalesTaxRates1-1-27.xlsx">x</a>'
                '<a href="/taxes-and-fees/SalesTaxRates10-1-26.xlsx">y</a>')
        self.assertEqual(tables(page), [
            (date(2026, 10, 1), "https://www.cdtfa.ca.gov/taxes-and-fees/SalesTaxRates10-1-26.xlsx"),
            (date(2027, 1, 1), "https://www.cdtfa.ca.gov/taxes-and-fees/SalesTaxRates1-1-27.xlsx")])

    def test_census_names_become_the_cdtfas(self):
        self.assertEqual([city_name(n) for n in ("Adelanto city", "Apple Valley town", "Angels city",
                                                 "San Buenaventura (Ventura) city", "Mountain House CDP",
                                                 "Florence-Graham CDP")],
                         ["Adelanto", "Apple Valley", "Angels Camp", "Ventura", "Mountain House", None])

    def test_the_cdtfa_table_rows(self):
        def cell(ref, text):
            return f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>'
        rows = [("Location", "Rate", "County", "Type"), ("Adelanto", "7.7499999999999999E-2", "San Bernardino", "City"),
                ("City of Industry", "0.10249999999999999", "Los Angeles", "City"),
                ("Kern County", "", "Kern", "County"),
                ("Kern County Unincorporated Area", "8.2500000000000004E-2", "Kern", "County")]
        sheet = "".join(f'<row>{"".join(cell(f"{c}{i}", v) for c, v in zip("ABCD", r))}</row>'
                        for i, r in enumerate(rows, 1))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/'
                       f'spreadsheetml/2006/main"><sheetData>{sheet}</sheetData></worksheet>')
        self.assertEqual(rates(buf.getvalue()), {"Adelanto": (D("0.0775"), "San Bernardino"),
                                                  "Industry": (D("0.1025"), "Los Angeles"),
                                                  "Kern County": (D("0.0825"), "Kern")})


if __name__ == "__main__":
    unittest.main()
