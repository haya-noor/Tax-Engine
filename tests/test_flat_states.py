"""Checks every state with one rate set in statute (taxengine/shared/flat_state.py), so
adding one is covered without new tests. No network."""

import unittest
from decimal import Decimal

from taxengine import TaxEngine
from taxengine.shared.flat_state import FlatState
from taxengine.shared.tax_calculator import Address, LocalTaxError, UnknownZipError, money
from taxengine.states import STATES

FLAT = {code: s for code, s in STATES.items() if isinstance(s, FlatState)}
NO_LOCAL = {code: s for code, s in FLAT.items() if s.local_tax is None and s.statewide_local is None}


class EveryFlatStateTest(unittest.TestCase):
    def test_its_zips_get_the_state_rate_and_no_local_tax(self):
        for code, setup in NO_LOCAL.items():
            engine = TaxEngine(collect_in={code}, resolvers={code: setup.address_resolver()})
            zips = [p.ljust(5, "1") for p in setup.zip_prefixes] + sorted(setup.extra_zips)
            for zip_code in zips:
                with self.subTest(code=code, zip_code=zip_code):
                    result = engine.calculate(zip_code, "100", code)
                    self.assertEqual((result.combined_rate, result.region, result.source),
                                     (setup.rate, setup.NAME, "state-rate"))
                    self.assertEqual([(l.layer, l.tax) for l in result.balanced_layers()],
                                     [("state", setup.rate * 100)])

    def test_zips_outside_the_state_are_refused(self):
        for code, setup in FLAT.items():
            engine = TaxEngine(collect_in={code}, resolvers={code: setup.address_resolver()})
            for zip_code in sorted(setup.other_zips) + ["99501"]:     # 99501: Anchorage, Alaska
                with self.subTest(code=code, zip_code=zip_code), self.assertRaises(UnknownZipError):
                    engine.calculate(zip_code, "100", code)

    def test_its_zips_get_the_state_rate_plus_the_local_tax_of_their_place(self):
        for code, setup in FLAT.items():
            if setup.local_tax is None:
                continue
            engine = TaxEngine(collect_in={code}, resolvers={code: setup.address_resolver()})
            for zip_code, towns in setup.local_tax.zip_towns.items():
                with self.subTest(code=code, zip_code=zip_code):
                    local = setup.local_tax.rate_for(towns[0])
                    result = engine.calculate(zip_code, "100", code)
                    self.assertEqual((result.combined_rate, result.region), (setup.rate + local, f"{towns[0]}, {setup.NAME}"))
                    # the layers add up to the tax, rounded to the cent (New York's 8 7/8% is $8.88 on $100)
                    self.assertEqual(sum(l.tax for l in result.balanced_layers()), money((setup.rate + local) * 100))

    def test_a_rate_of_its_own_replaces_the_state_rate(self):
        for code, setup in NO_LOCAL.items():
            resolver = setup.address_resolver()
            zip_code = setup.zip_prefixes[0].ljust(5, "1")
            engine = TaxEngine(collect_in={code}, resolvers={code: resolver})
            with self.subTest(code):
                result = engine.calculate(zip_code, "100", code, rate=Decimal("0.01"))
                self.assertEqual((result.combined_rate, result.total_tax), (Decimal("0.01"), Decimal("1.00")))
                self.assertIsNotNone(resolver.resolve(Address("", "", code, zip_code)))


class RateOfItsOwnTest(unittest.TestCase):
    def test_refused_where_there_are_local_taxes(self):
        from taxengine.states.washington import address_resolver
        engine = TaxEngine(collect_in={"WA"}, resolvers={"WA": address_resolver()})
        if not engine.resolvers["WA"].resolve(Address("", "", "WA", "98101")):
            self.skipTest("no Washington rate files")
        with self.assertRaises(LocalTaxError):
            engine.calculate("98101", "100", "WA", rate=Decimal("0.01"))


if __name__ == "__main__":
    unittest.main()
