"""Edge cases checked the same way in every Streamlined Sales Tax (SST) state, from its own files.

A state is covered as soon as it is registered in taxengine/states/: a state with local
taxes needs its lowest and highest rate in RATE_RANGES, a flat-rate state its rate in
FLAT_RATES. No network. State-specific rules (food rates, named cities) stay in each
state's own tests.
"""

import unittest
from decimal import Decimal

from taxengine import Address, TaxEngine
from taxengine.shared.sst_files import _in_effect, parse_street, street_matches, street_matches_as_spelled
from taxengine.shared.sst_state import SstState
from taxengine.states import STATES

D = Decimal
SST_STATES = {code: s for code, s in STATES.items() if isinstance(s, SstState)}
LOCAL = {code: s for code, s in SST_STATES.items() if not s.flat}
FLAT = {code: s for code, s in SST_STATES.items() if s.flat}

# Lowest and highest combined rate anywhere in the state (state plus local taxes).
RATE_RANGES = {
    "OH": ("0.0575", "0.0825"), "GA": ("0.06", "0.09"), "NC": ("0.0675", "0.0825"),
    "WI": ("0.05", "0.079"), "MN": ("0.06875", "0.09875"), "UT": ("0.061", "0.1005"),
    "AR": ("0.065", "0.125"), "TN": ("0.085", "0.1"), "NV": ("0.0685", "0.08375"),
    "WY": ("0.04", "0.07"), "WV": ("0.06", "0.07"),
    "VT": ("0.06", "0.07"),
    "ND": ("0.05", "0.0875"),
    "SD": ("0.042", "0.072"),
    "KS": ("0.065", "0.1135"),
    "OK": ("0.0485", "0.1185"),
    "NE": ("0.055", "0.075"),
    "IA": ("0.06", "0.07"),
    "MO": ("0.04225", "0.101"),
}
FLAT_RATES = {"IN": "0.07", "MI": "0.06", "NJ": "0.06625", "RI": "0.07", "KY": "0.06"}
SAMPLES = 40        # street ranges and ZIP+4 ranges tried per state


def spread(items, count=SAMPLES):
    """Up to count items, evenly spread through the list, so every run tries the same ones."""
    step = max(len(items) // count, 1)
    return items[::step][:count]


def split_zips(table):
    """{zip: rows} for the ZIPs whose rows in an Addr or Zip4 table cover more than one tax area."""
    return {z: rows for z, rows in table.items() if len({r["JURIS"] for r in rows}) > 1}


def address_line(rec):
    """A street address inside a street-range row: '101 N MAIN ST'."""
    number = int(rec["LOW"])
    if rec["LOW"] != rec["HIGH"] and rec["ODDEVEN"] in "OE" and number % 2 != (rec["ODDEVEN"] == "O"):
        number += 1
    return " ".join(p for p in (str(number), rec["PREDIR"], rec["STREET"], rec["SUFFIX"], rec["POSTDIR"]) if p)


class EveryStateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resolvers = {code: state.address_resolver() for code, state in SST_STATES.items()}    # files load once

    def test_every_state_has_its_expected_rates_listed(self):
        self.assertEqual(set(RATE_RANGES), set(LOCAL), "add the new state's lowest and highest rate")
        self.assertEqual(set(FLAT_RATES), set(FLAT), "add the new state's rate")

    def test_every_zip_has_a_rate_in_the_states_range(self):
        for code in LOCAL:
            low, high = map(D, RATE_RANGES[code])
            resolver = self.resolvers[code]
            for zip_code in resolver.files().zip5:
                with self.subTest(code, zip_code=zip_code):
                    row = resolver.resolve(Address("", "", code, zip_code))
                    self.assertTrue(low <= row.combined <= high, row.combined)

    def test_flat_states_charge_one_rate_for_any_address(self):
        for code in FLAT:
            resolver = self.resolvers[code]
            for address in (Address("", "", code, "00501"), Address("1 Main St", "Anytown", code, "12345-6789")):
                with self.subTest(code, address=address):
                    self.assertEqual(resolver.resolve(address).combined, D(FLAT_RATES[code]))

    def test_street_addresses_on_both_sides_of_a_tax_line(self):
        """In a ZIP that crosses a county or city line, a street address gets its own side's
        rate, or the ZIP's rate only where the state's file itself puts that address on two sides."""
        for code in LOCAL:
            resolver = self.resolvers[code]
            files = resolver.files()
            day = max(resolver.today().strftime("%Y%m%d"), files.effective)
            rows = [rec for z, recs in sorted(split_zips(files.addr).items()) for rec in recs
                    if rec["LOW"].isdigit() and _in_effect(rec, day)]
            if not rows:        # every ZIP lies within one tax area (e.g. Nevada's counties)
                continue
            areas = set()
            for rec in spread(rows):
                line = address_line(rec)
                with self.subTest(code, zip_code=rec["ZIP"], street=line):
                    juris, source = resolver.find(Address(line, "", code, rec["ZIP"]))
                    if source == "sst-address":
                        self.assertEqual(juris.key(), rec["JURIS"])
                        areas.add(juris.key())
                    else:       # only when the file lists the address in more than one area
                        self.assertEqual(source, "sst-zip5")
                        street = parse_street(line)
                        rows_here = [r for r in files.addr[rec["ZIP"]] if _in_effect(r, day)]
                        covering = ({r["JURIS"] for r in rows_here if street_matches(r, street)}
                                    or {r["JURIS"] for r in rows_here if street_matches_as_spelled(r, street)})
                        self.assertGreater(len(covering), 1)
            with self.subTest(code):
                self.assertGreater(len(areas), 1, "the sampled addresses should lie in different tax areas")

    def test_zip_plus_4_on_both_sides_of_a_tax_line(self):
        for code in LOCAL:
            resolver = self.resolvers[code]
            files = resolver.files()
            day = max(resolver.today().strftime("%Y%m%d"), files.effective)
            rows = [rec for z, recs in sorted(split_zips(files.zip4).items()) for rec in recs
                    if _in_effect(rec, day)]
            if not rows:
                continue
            for rec in spread(rows):
                with self.subTest(code, zip_code=f"{rec['ZIP']}-{rec['PLUS4_LOW']}"):
                    covering = {r["JURIS"] for r in files.zip4[rec["ZIP"]]
                                if _in_effect(r, day) and r["PLUS4_LOW"] <= rec["PLUS4_LOW"] <= r["PLUS4_HIGH"]}
                    juris, source = resolver.find(Address("", "", code, f"{rec['ZIP']}-{rec['PLUS4_LOW']}"))
                    self.assertEqual(source, "sst-zip4")
                    self.assertIn(juris.key(), covering)

    def test_a_zip_from_another_state_is_not_guessed(self):
        engine = TaxEngine(collect_in=set(LOCAL), resolvers={code: self.resolvers[code] for code in LOCAL})
        for code in LOCAL:
            other = "10001" if code != "NY" else "60601"        # New York City; Chicago
            with self.subTest(code):
                with self.assertRaises(LookupError):
                    engine.calculate(other, "100", code)

    def test_a_malformed_zip_is_an_error(self):
        for code, resolver in self.resolvers.items():
            for zip_code in ("123456", "ABCDE", ""):
                with self.subTest(code, zip_code=zip_code):
                    with self.assertRaises(ValueError):
                        resolver.resolve(Address("", "", code, zip_code))


if __name__ == "__main__":
    unittest.main()
