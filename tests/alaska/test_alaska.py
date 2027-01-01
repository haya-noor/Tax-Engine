"""Alaska: the member cities and boroughs of the Alaska Remote Seller Sales Tax Commission,
from its rate sheets of January 1, 2027, with their exemptions and tax caps. No network:
the commission lookup is replaced by a fake."""

import unittest
from datetime import date
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart, load_taxability
from taxengine.shared.product_taxability import BY_PLACE
from taxengine.states import alaska
from taxengine.states.alaska.address_rates import AlaskaResolver, CommissionLookup, PlaceRates

D = Decimal
WINTER, SUMMER = date(2027, 1, 15), date(2027, 7, 15)


def engine(day=WINTER, lookup=None):
    rates = PlaceRates(alaska.HERE, today=lambda: day)
    return TaxEngine(collect_in={"AK"}, resolvers={"AK": AlaskaResolver(rates, lookup, alaska.SERVICES)})


def address(zip_code, city, street=""):
    return Address(street, city, "AK", zip_code)


class AlaskaTest(unittest.TestCase):
    def setUp(self):
        self.engine = engine()

    def tax(self, zip_code, city, amount="100", **kw):
        return self.engine.calculate(zip_code, amount, "AK", address=address(zip_code, city), **kw)

    def test_member_rates(self):
        for zip_code, city, total in (("99801", "Juneau", "5.00"),        # 5%
                                      ("99559", "Bethel", "6.00"),        # 6%
                                      ("99762", "Nome", "6.00"),          # 6%
                                      ("99623", "Houston", "2.00")):      # 2%
            with self.subTest(city):
                self.assertEqual(self.tax(zip_code, city).total_tax, D(total))

    def test_a_city_inside_a_borough_pays_both(self):
        result = self.tax("99603", "Homer")
        self.assertEqual((result.combined_rate, result.total_tax), (D("0.0755"), D("7.55")))
        self.assertEqual([(l.layer, l.jurisdiction, l.rate) for l in result.layers if l.rate],
                         [("county", "Kenai Peninsula Borough", D("0.03")), ("city", "Homer", D("0.0455"))])
        self.assertEqual(result.region, "Homer, Kenai Peninsula Borough")

    def test_outside_city_limits_only_the_borough(self):
        self.assertEqual(self.tax("99603", "Fritz Creek").combined_rate, D("0.03"))

    def test_places_that_do_not_tax_remote_sales(self):
        for zip_code, city in (("99501", "Anchorage"), ("99701", "Fairbanks")):
            with self.subTest(city):
                result = self.tax(zip_code, city)
                self.assertEqual((result.total_tax, result.region), (D("0.00"), "Alaska: no local tax"))

    def test_a_zip_outside_alaska_is_not_resolved(self):
        resolver = AlaskaResolver(PlaceRates(alaska.HERE))
        self.assertIsNone(resolver.resolve(Address("1 Main St", "Seattle", "AK", "98101")))

    def test_a_city_the_sheet_does_not_list_gets_the_highest_rate(self):
        self.assertEqual(self.tax("99603", "").combined_rate, D("0.0755"))

    def test_seasonal_rates(self):
        summer = engine(SUMMER)
        for zip_code, city, winter, high in (("99835", "Sitka", "5.00", "6.00"), ("99564", "Chignik", "0.00", "2.00")):
            with self.subTest(city):
                self.assertEqual(self.tax(zip_code, city).total_tax, D(winter))
                self.assertEqual(summer.calculate(zip_code, "100", "AK", address=address(zip_code, city)).total_tax,
                                 D(high))

    def test_a_member_taxes_from_the_day_it_starts(self):
        self.assertEqual(engine(date(2026, 12, 31)).calculate(
            "99783", "100", "AK", address=address("99783", "Wales")).total_tax, D("0.00"))
        self.assertEqual(self.tax("99783", "Wales").total_tax, D("3.00"))

    def test_caps_per_item_and_per_sale(self):
        # Homer and the Kenai Peninsula Borough tax only the first $500 of an item and of a sale
        result = self.tax("99603", "Homer", "1000")
        self.assertEqual(result.total_tax, D("37.75"))
        self.assertEqual({l.taxable for l in result.layers if l.rate}, {D("500")})
        self.assertEqual(self.tax("99603", "Homer", "1000", articles=4).total_tax, D("37.75"))
        # Bethel caps each item at $10,000 and each service at $12,000, and has no cap per sale
        self.assertEqual(self.tax("99559", "Bethel", "30000", articles=2).total_tax, D("1200.00"))
        self.assertEqual(self.tax("99559", "Bethel", "30000", articles=2, service=True).total_tax, D("1440.00"))
        self.assertEqual(self.tax("99559", "Bethel", "30000", articles=3).total_tax, D("1800.00"))

    def test_a_cap_per_sale_is_used_up_by_the_lines_then_shipping(self):
        cart = calculate_cart(self.engine, "99603", "AK", [
            CartLine("tv", D("400"), quantity=2, category="general"),
            CartLine("shirt", D("100"), category="clothing"),
        ], shipping="20", address=address("99603", "Homer"))
        self.assertEqual([l.tax.total_tax for l in cart.lines], [D("37.75"), D("0.00")])
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))
        self.assertEqual(cart.total_tax, D("37.75"))

    def test_exemptions_by_place(self):
        def taxed(zip_code, city):
            cart = calculate_cart(self.engine, zip_code, "AK", [
                CartLine("bread", D("100"), category="food_and_food_ingredients"),
                CartLine("rx", D("100"), category="prescription_drugs"),
                CartLine("app", D("100"), category="software_as_a_service"),
                CartLine("paper", D("100"), category="printed_newspapers"),
                CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            ], address=address(zip_code, city))
            return {l.line_id for l in cart.lines if l.tax.total_tax}
        self.assertEqual(taxed("99801", "Juneau"), {"app", "paper", "aspirin"}) # groceries and Rx exempt
        self.assertEqual(taxed("99603", "Homer"), {"bread", "app", "aspirin"})  # seller-based grocery exemption taxed
        self.assertEqual(taxed("99623", "Houston"), {"bread", "app"})           # OTC drugs exempt too
        self.assertEqual(taxed("99760", "Nenana"), {"bread", "rx", "app", "paper", "aspirin"})

    def test_an_exemption_of_one_member_keeps_the_others_tax(self):
        cart = calculate_cart(engine(), "99603", "AK", [CartLine("bread", D("100"), category="food_and_food_ingredients")],
                              address=address("99603", "Homer"))
        self.assertEqual(cart.lines[0].tax.total_tax, D("7.55"))
        rx = self.tax("99639", "Ninilchik", category="prescription_drugs")
        self.assertEqual(rx.total_tax, D("0.00"))

    def test_the_invoice_shows_each_member(self):
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(self.tax("99603", "Homer"))],
                         [(300, "Kenai Peninsula Borough"), (455, "Homer")])


class CommissionLookupTest(unittest.TestCase):
    def place(self, ids, valid=True, partial=False):
        return {"places": [{"pinpoint": {"valid": valid}, "googleInfo": {"valid": True, "partialMatch": partial},
                            "results": [{"placeId": i} for i in ids]}]}

    def calculate(self, post, zip_code="99603", city="Homer"):
        lookup = CommissionLookup(alaska.LOOKUP_API, post=post, today=lambda: WINTER)
        return engine(lookup=lookup).calculate(zip_code, "100", "AK", address=address(zip_code, city, "1 Main St")), lookup

    def test_the_places_of_the_street_address(self):
        asked = []
        result, lookup = self.calculate(lambda url, body, timeout: asked.append((url, body)) or self.place([687]))
        self.assertEqual((result.total_tax, result.source), (D("3.00"), "arsstc-address"))   # outside Homer's limits
        self.assertEqual(asked, [(f"{alaska.LOOKUP_API}/places.pinpoints",
                                  {"queries": ["1 Main St, Homer, AK 99603"], "snapshot": "2027-01-15"})])
        lookup.find(address("99603", "Homer", "1 Main St"))
        self.assertEqual(len(asked), 1)         # cached

    def test_the_zip_code_when_the_lookup_fails_or_is_unsure(self):
        def down(url, body, timeout):
            raise OSError("down")
        for post in (down, lambda *a: self.place([687], valid=False), lambda *a: self.place([687], partial=True),
                     lambda *a: {"places": []}):
            with self.subTest(post), self.assertLogs("taxengine.states.alaska.address_rates", "WARNING"):
                result, _ = self.calculate(post)
                self.assertEqual((result.total_tax, result.source), (D("7.55"), "arsstc-zip"))

    def test_no_lookup_without_a_street(self):
        lookup = CommissionLookup(alaska.LOOKUP_API, post=lambda *a: self.fail("asked"))
        result = engine(lookup=lookup).calculate("99801", "100", "AK", address=address("99801", "Juneau"))
        self.assertEqual(result.source, "arsstc-zip")


class FilesTest(unittest.TestCase):
    def test_every_member_in_the_other_files_has_a_rate(self):
        rates = PlaceRates(alaska.HERE)
        names = set(rates.places)
        self.assertGreaterEqual(len(names), 50)
        self.assertLessEqual(set(rates.caps) | set(rates.exemptions) | set(rates.ids.values()), names)
        self.assertLessEqual({p for rows in rates.zips.values() for _, places in rows for p in places}, names)
        self.assertEqual(set(rates.ids.values()), names)        # the lookup can name every member

    def test_exempt_categories_have_a_by_place_rule(self):
        rules = load_taxability({"AK": alaska.TAXABILITY_FILE})["AK"]
        rates = PlaceRates(alaska.HERE)
        for place, exempt in rates.exemptions.items():
            for category, _ in exempt:
                with self.subTest(place=place, category=category):
                    self.assertEqual(rules[category].taxable, BY_PLACE)
        self.assertEqual(set(alaska.CATEGORY_ITEMS) | {"nontaxable"}, set(rules))


if __name__ == "__main__":
    unittest.main()
