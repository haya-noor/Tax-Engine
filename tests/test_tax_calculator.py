import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from taxengine import Address, AmbiguousZipError, NoReducedRateError, TaxEngine, UnknownZipError, money, normalize_zip
from taxengine.shared.tax_calculator import RateRow, TaxCap

FIXTURES = Path(__file__).parent / "fixtures" / "rates"


class CoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TaxEngine(FIXTURES)

    def test_layers_and_total(self):
        result = self.engine.calculate("60601", "100")
        self.assertEqual(result.state, "IL")
        self.assertEqual(result.combined_rate, Decimal("0.105"))
        self.assertEqual(result.total_tax, Decimal("10.50"))
        self.assertEqual([l.tax for l in result.layers],
                         [Decimal("6.25"), Decimal("1.75"), Decimal("1.25"), Decimal("1.25")])

    def test_records_rate_version(self):
        self.assertEqual(self.engine.calculate("60601", "1").rate_version, "rates")

    def test_rounds_half_up_to_the_cent(self):
        self.assertEqual(money(Decimal("50") * Decimal("0.0625")), Decimal("3.13"))
        self.assertEqual(self.engine.calculate("02108", "50").total_tax, Decimal("3.13"))

    def test_zip_normalization(self):
        self.assertEqual(normalize_zip(" 2108 "), "02108")
        self.assertEqual(normalize_zip("02108-1234"), "02108")
        with self.assertRaises(ValueError):
            normalize_zip("ABCDE")

    def test_cross_state_zip_needs_state(self):
        with self.assertRaises(AmbiguousZipError):
            self.engine.calculate("88240", "100")
        self.assertEqual(self.engine.calculate("88240", "100", state="TX").total_tax, Decimal("6.25"))
        self.assertEqual(self.engine.calculate("88240", "100", state="nm").total_tax, Decimal("6.56"))

    def test_unknown_zip(self):
        with self.assertRaises(UnknownZipError):
            self.engine.calculate("99999", "10")
        with self.assertRaises(UnknownZipError):
            self.engine.calculate("60601", "10", state="TX")

    def test_reduced_rate_is_an_error_where_the_source_has_none(self):
        # The ZIP tables have no grocery rates; a "reduced" rule there must not fall back to the full rate.
        with self.assertRaises(NoReducedRateError):
            self.engine.calculate("60601", "10", reduced=True)


class OneStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TaxEngine(FIXTURES, collect_in={"il"})

    def test_only_loads_that_state(self):
        self.assertEqual({r.state for rows in self.engine.rates.values() for r in rows}, {"IL"})

    def test_taxes_the_state_we_collect_in(self):
        self.assertEqual(self.engine.calculate("61801", "200", state="IL").total_tax, Decimal("18.00"))

    def test_other_states_get_zero_tax(self):
        result = self.engine.calculate("88240", "100", state="TX")
        self.assertEqual(result.total_tax, Decimal("0.00"))
        self.assertEqual(result.layers, [])



class CappedLayersTest(unittest.TestCase):
    """A place that caps one local layer (RateRow.caps) and has its own rates for a product
    category (RateRow.categories), the way Alaska's resolver builds them."""

    class Resolver:
        strict, single_article = True, None
        row = RateRow(state="AK", zip_code="99999", region="Town, Borough", combined=Decimal("0.07"),
                      state_rate=Decimal(0), county_rate=Decimal("0.03"), city_rate=Decimal("0.04"),
                      special_rate=Decimal(0), source="test", layered=True,
                      jurisdictions=(("county", "Borough"), ("city", "Town")),
                      caps=(TaxCap("city", "Town", item=Decimal("100"), transaction=Decimal("150")),))

        def resolve(self, address):
            return self.row

    def setUp(self):
        resolver = self.Resolver()
        exempt_in_town = replace(resolver.row, combined=Decimal("0.03"), city_rate=Decimal(0), caps=())
        resolver.row = replace(resolver.row, categories=(("food_and_food_ingredients", exempt_in_town),))
        self.engine = TaxEngine(collect_in={"AK"}, resolvers={"AK": resolver})
        self.address = Address("1 Main St", "Town", "AK", "99999")

    def calc(self, amount, **kw):
        return self.engine.calculate("99999", amount, "AK", address=self.address, **kw)

    def test_only_the_capped_layer_is_limited(self):
        result = self.calc("300", articles=2)       # the town taxes 2 x $100, then at most $150
        self.assertEqual([(l.jurisdiction, l.taxable, l.tax) for l in result.layers if l.rate],
                         [("Borough", None, Decimal("9.00")), ("Town", Decimal("150"), Decimal("6.00"))])
        self.assertEqual(result.total_tax, Decimal("15.00"))

    def test_a_cap_per_sale_is_shared_by_its_lines(self):
        allowance = {}
        taxes = [self.calc("100", allowance=allowance).total_tax for _ in range(3)]
        self.assertEqual(taxes, [Decimal("7.00"), Decimal("5.00"), Decimal("3.00")])   # $100, $50, $0 for the town
        self.assertEqual(allowance, {"Town": Decimal(0)})

    def test_a_category_uses_the_place_rates_for_it(self):
        self.assertEqual(self.calc("100", category="food_and_food_ingredients").total_tax, Decimal("3.00"))
        self.assertEqual(self.calc("100", category="clothing").total_tax, Decimal("7.00"))

if __name__ == "__main__":
    unittest.main()
