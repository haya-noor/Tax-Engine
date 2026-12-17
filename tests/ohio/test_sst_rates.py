"""Ohio rates from SST rate and boundary files (taxengine/shared/sst_*.py). No network."""

import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from adapters.stripe_invoice_tax import location_code, tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, UnknownZipError, calculate_cart
from taxengine.shared.rate_files import open_text, write_csv
from taxengine.shared.sst_files import Jurisdictions, SstResolver, parse_street, street_matches, street_matches_as_spelled
from taxengine.shared.sst_update import build_quarter, published_files, quarters_to_build, rate_changes, remove_ended
from taxengine.states.ohio import SETUP as ohio

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures"
RATES = FIXTURES / "OHR2026Q4SAMPLE.csv"
BOUNDARY = FIXTURES / "OHB2026Q4SAMPLE.csv"
D = Decimal


class SstFilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        cls.stats = build_quarter(RATES, BOUNDARY, "39", cls.folder, "2026Q4", (RATES.name, BOUNDARY.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def resolver(self, day=date(2026, 12, 4)):
        return SstResolver("OH", "39", self.folder, county_names=ohio.COUNTY_NAMES,
                           special_label="Transit authority", today=lambda: day)

    def engine(self, day=date(2026, 12, 4)):
        return TaxEngine(collect_in={"OH"}, resolvers={"OH": self.resolver(day)})

    def test_build_keeps_only_zips_that_cross_a_line_in_detail(self):
        self.assertEqual(self.stats["zips"], 3)             # 43002, 43017, 44113; WA row ignored
        self.assertEqual(self.stats["split_zips"], 1)       # 43017 only; a city with no tax of its own is no line
        self.assertEqual(self.stats["zip4_rows"], 2)
        self.assertEqual(self.stats["address_rows"], 3)
        with open_text(self.folder / "Zip5_2026Q4.csv.gz") as f:        # derived files are gzipped
            zip5 = f.read().splitlines()
        self.assertIn("43017,Y|049||63:25000,0.7000,20261001,99991231", zip5)
        self.assertEqual((self.folder / "Source_2026Q4.txt").read_text().split(), [RATES.name, BOUNDARY.name])

    def test_gzipped_files_are_the_same_bytes_for_the_same_rows(self):
        # so a monthly update that changes nothing in a file doesn't show it as changed
        paths = [self.folder / "a" / "Zip5_2026Q4.csv.gz", self.folder / "b" / "Zip5_2026Q4.csv.gz"]
        for path in paths:
            path.parent.mkdir()
            write_csv(path, ["ZIP"], [["43017"]])
        self.assertEqual(paths[0].read_bytes(), paths[1].read_bytes())

    def test_zip_only_uses_the_area_covering_most_of_it(self):
        result = self.engine().calculate("43017", "100", "OH")
        self.assertEqual(result.combined_rate, D("0.0750"))      # 5.75 + 1.25 Franklin + 0.5 transit
        self.assertEqual(result.total_tax, D("7.50"))
        self.assertEqual((result.region, result.source, result.rate_version),
                         ("Franklin County (049)", "sst-zip5", "sst-2026Q4"))
        self.assertEqual([(l.layer, l.rate, l.tax, l.jurisdiction) for l in result.layers if l.rate], [
            ("state", D("0.05750"), D("5.75"), ""),
            ("county", D("0.01250"), D("1.25"), "Franklin County"),
            ("special", D("0.00500"), D("0.50"), "Transit authority 25000"),
        ])

    def test_street_address_finds_the_other_county(self):
        engine = self.engine()
        delaware = Address("150 Frantz Road", "Dublin", "OH", "43017")
        result = engine.calculate("43017", "100", "OH", address=delaware)
        self.assertEqual((result.region, result.source, result.total_tax),
                         ("Delaware County (041)", "sst-address", D("7.00")))
        franklin = Address("151 Frantz Rd Apt 4", "Dublin", "OH", "43017")
        self.assertEqual(engine.calculate("43017", "100", "OH", address=franklin).region, "Franklin County (049)")
        both_sides = Address("50 North High Street", "Dublin", "OH", "43017")
        self.assertEqual(engine.calculate("43017", "100", "OH", address=both_sides).source, "sst-address")

    def test_zip_plus_4_when_the_street_is_not_known(self):
        result = self.engine().calculate("43017-7500", "100", "OH", address=Address("", "", "OH", "43017-7500"))
        self.assertEqual((result.region, result.source), ("Delaware County (041)", "sst-zip4"))
        unknown_street = Address("9 Nowhere Ln", "Dublin", "OH", "430177500")
        self.assertEqual(self.engine().calculate("43017", "1", "OH", address=unknown_street).source, "sst-zip4")

    def test_rates_follow_their_dates(self):
        self.assertEqual(self.engine(date(2026, 12, 31)).calculate("44113", "100", "OH").total_tax, D("8.00"))
        self.assertEqual(self.engine(date(2027, 1, 1)).calculate("44113", "100", "OH").total_tax, D("8.25"))

    def test_unknown_zip_is_an_error_not_a_guess(self):
        with self.assertRaises(UnknownZipError):
            self.engine().calculate("45999", "100", "OH")

    def test_stripe_lines_name_each_jurisdiction(self):
        amounts = tax_amounts_for(self.engine().calculate("43002", "19.99", "OH"))
        self.assertEqual([(a["tax_rate_data"]["jurisdiction"], a["tax_rate_data"]["jurisdiction_level"], a["amount"])
                          for a in amounts],
                         [("OH", "state", 115), ("Franklin County", "county", 25), ("Transit authority 25000", "district", 10)])
        self.assertEqual(sum(a["amount"] for a in amounts), 150)      # 19.99 x 7.5% = 1.50
        self.assertEqual(location_code("Franklin County (049)"), "049")

    def test_ohio_product_rules(self):
        cart = calculate_cart(self.engine(), "43002", "OH", [
            CartLine("app-team", "100", category="software_as_a_service_business"),
            CartLine("app-home", "100", category="software_as_a_service_personal"),
            CartLine("bread", "10", category="food_and_food_ingredients"),
            CartLine("cola", "10", category="soft_drinks"),
        ], shipping="22")
        taxes = {l.line_id: l.tax.total_tax for l in cart.lines}
        self.assertEqual(taxes["app-team"], D("7.50"))
        self.assertEqual(taxes["app-home"], D("0.00"))
        self.assertEqual(taxes["bread"], D("0.00"))
        self.assertEqual(taxes["cola"], D("0.75"))


class StreetParsingTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_street("450 N. Main Street Apt 2"), parse_street("450 n main st"))
        s = parse_street("1200 East Broad St #300")
        self.assertEqual((s.number, s.pre_dir, s.name, s.suffix), (1200, "E", "BROAD", "ST"))
        self.assertEqual(parse_street("12 W 5th Avenue SW").post_dir, "SW")
        self.assertIsNone(parse_street("PO Box 12"))
        self.assertEqual(parse_street("7 North Ave").name, "NORTH")     # a street called North
        self.assertEqual(parse_street("9 Salem School Lot Rd").name, "SALEM SCHOOL LOT")   # not a unit
        self.assertEqual(parse_street("12 Main St Lot 4").name, "MAIN")

    def test_streets_the_files_split_differently(self):
        def row(street, suffix="", pre=""):
            return {"STREET": street, "SUFFIX": suffix, "PREDIR": pre, "POSTDIR": "", "LOW": "0", "HIGH": "999",
                    "ODDEVEN": "B"}
        for line, rec in [("12 Beaver Trail", row("BEAVER TRAIL")),           # suffix kept in the name
                          ("12 N Waggoner Radl", row("WAGGONER", "RADL", "N")),  # a suffix the parser doesn't know
                          ("12 West Ridge", row("RIDGE", pre="W")),          # a street named like a suffix
                          ("12 R.L. McGee Dr", row("R.L. MCGEE", "DR"))]:          # punctuation in the name
            with self.subTest(line):
                self.assertFalse(street_matches(rec, parse_street(line)))
                self.assertTrue(street_matches_as_spelled(rec, parse_street(line)))
        for line in ("12 Main Ave", "12 E Main St", "1000 Main St"):        # another street, or out of range
            with self.subTest(line):
                self.assertFalse(street_matches_as_spelled(row("MAIN", "ST", "W"), parse_street(line)))

    def test_jurisdiction_key_round_trip(self):
        j = Jurisdictions(True, "049", "18000", (("63", "25000"), ("", "7")))
        self.assertEqual(Jurisdictions.from_key(j.key()), j)


class UpdateTest(unittest.TestCase):
    def test_listing_keeps_the_latest_post_per_quarter(self):
        html = """<a href="/ratesandboundry/Rates/OHR2026Q4SEP17.csv">x</a>
                  <a href="/ratesandboundry/Rates/OHR2026Q4OCT02.csv">x</a>
                  <a href="https://www.streamlinedsalestax.org/ratesandboundry/Rates/OHR2027Q1DEC1.zip">x</a>
                  <a href="/ratesandboundry/Rates/WAR2027Q1DEC1.zip">x</a>"""
        found = published_files("OH", "R", html)
        self.assertEqual(sorted(found), ["2026Q4", "2027Q1"])
        self.assertEqual(found["2026Q4"][1], "OHR2026Q4OCT02.csv")
        self.assertTrue(found["2027Q1"][0].startswith("https://www.streamlinedsalestax.org/ratesandboundry/Rates/"))

    def test_old_and_mismatched_files_still_build_the_quarter_in_effect(self):
        # States post a file only when it changes: North Carolina's latest rates are from
        # 2026 Q3 and its boundaries from 2027 Q1; Indiana's are from 2008 and 2005.
        nc = {"R": {"2026Q3": ("r", "NCR2026Q3APR23.csv")}, "B": {"2027Q1": ("b", "NCB2027Q1NOV17.zip")}}
        self.assertEqual(quarters_to_build(nc, date(2026, 12, 12)),
                         [("2027Q1", ("r", "NCR2026Q3APR23.csv"), ("b", "NCB2027Q1NOV17.zip"))])
        ind = {"R": {"2008Q4": ("r", "INR2008Q4MAY7.csv")}, "B": {"2005Q1": ("b", "INB2005Q1JAN6.csv")}}
        self.assertEqual([q[0] for q in quarters_to_build(ind, date(2026, 12, 12))], ["2008Q4"])
        oh = {"R": {"2026Q3": ("r1", "R3"), "2026Q4": ("r2", "R4")}, "B": {"2026Q4": ("b", "B4")}}
        self.assertEqual(quarters_to_build(oh, date(2026, 12, 12)), [("2026Q4", ("r2", "R4"), ("b", "B4"))])

    def test_rate_changes_and_removing_ended_quarters(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for q in ("2026Q3", "2026Q4", "2027Q1"):
                (tmp / f"Zip5_{q}.csv").write_text("ZIP\n")
            self.assertEqual(remove_ended(tmp, date(2026, 12, 4)), ["2026Q3"])
            self.assertEqual(sorted(p.name for p in tmp.iterdir()), ["Zip5_2026Q4.csv", "Zip5_2027Q1.csv"])
            new = tmp / "new.csv"
            new.write_text(RATES.read_text().replace(".01250,.01250,.01250,.01250,20191001,99991231\n39,00,041",
                                                     ".01500,.01500,.01500,.01500,20191001,99991231\n39,00,041", 1))
            self.assertEqual(rate_changes(RATES, new, ohio.COUNTY_NAMES),
                             ["Franklin County: 0.01250 -> 0.01500"])


class OhioOfficialFilesTest(unittest.TestCase):
    """The files in taxengine/states/ohio/sst-files/, built from Ohio's posted SST files.
    Expected rates are Ohio's published combined rates for these counties in Q4 2026
    (state 5.75% + county 1.25% + transit authority)."""

    def setUp(self):
        if not ohio.rates_ready():
            self.skipTest("no Ohio files in sst-files/")
        self.engine = TaxEngine(collect_in={"OH"}, resolvers={"OH": ohio.address_resolver()})

    def test_big_cities(self):
        for zip_code, county, rate in [("43215", "Franklin County (049)", "0.08000"),      # Columbus
                                       ("44113", "Cuyahoga County (035)", "0.08000"),      # Cleveland
                                       ("45202", "Hamilton County (061)", "0.07800")]:     # Cincinnati
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "OH")
                self.assertEqual((result.region, result.combined_rate), (county, D(rate)))
                self.assertEqual(result.layers[0].rate, D("0.05750"))


class OhioPackageTest(unittest.TestCase):
    def test_offered_only_once_its_files_are_there(self):
        from taxengine import ready_states
        self.assertIn("WA", ready_states())
        self.assertEqual("OH" in ready_states(), ohio.rates_ready())


if __name__ == "__main__":
    unittest.main()
