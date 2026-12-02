"""The quarterly DOR download (dor_update.py) and the files it writes. No network: DOR is faked."""

import io
import tempfile
import unittest
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from taxengine import Address, TaxEngine, UnknownZipError, WashingtonResolver
from taxengine.states.washington import dor_update

RATES = Path(__file__).resolve().parent.parent / "fixtures" / "rates"

PAGE = """
<a href="/sites/default/files/2026-11/Rates_27Q1.zip">Rates</a>
<a href="/sites/default/files/2026-11/Zip4Q127C.zip">ZIP+4 short</a>
<a href="/sites/default/files/2026-11/Zip4Q127E.zip">ZIP+4 long</a>
<a href="https://dor.wa.gov/sites/default/files/2026-08/Rates_26Q4.zip">Rates</a>
<a href="/sites/default/files/2026-08/Zip4Q426C.zip">ZIP+4 short</a>
<a href="/sites/default/files/2026-05/Rates_26Q3.zip">old</a>
"""

RATES_26Q4 = """﻿Name,Code,State,Local,RTA,Rate,Effective Date,Expiration Date\r
BELLEVUE,1704,0.065,0.038,0,0.103,20261001,20261231\r
CLYDE HILL,1708,0.065,0.038,0,0.103,20261001,20261231\r
SEATTLE,1726,0.065,0.0405,0,0.1055,20261001,20261231\r
"""
# DOR's 27Q1 rates file has different names for the date columns.
RATES_27Q1 = RATES_26Q4.replace("Effective Date,Expiration Date", "LOCRTSMR_EFCTV_SQLDTS,LOCRTSMR_EXPR_SQLDTS").replace(
    "20261001,20261231", "20270101,20270331").replace(
    "SEATTLE,1726,0.065,0.0405,0,0.1055", "SEATTLE,1726,0.065,0.0425,0,0.1075")

# DOR's short ZIP+4 file has no header row.
ZIP4_26Q4 = """98004,0001,4999,1704,0.065,0.038,0.103,20261001,20261231
98004,5000,5999,1708,0.065,0.038,0.103,20261001,20261231
98101,0001,9999,1726,0.065,0.0405,0.1055,20261001,20261231
"""
ZIP4_27Q1 = ZIP4_26Q4.replace("20261001,20261231", "20270101,20270331").replace(
    "1726,0.065,0.0405,0.1055", "1726,0.065,0.0425,0.1075")


def zipped(name, text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, text.encode("utf-8"))
    return buf.getvalue()


def fake_dor(page=PAGE):
    files = {
        "Rates_26Q4.zip": zipped("Rates_26Q4.csv", RATES_26Q4),
        "Zip4Q426C.zip": zipped("Zip4Q426C.txt", ZIP4_26Q4),
        "Rates_27Q1.zip": zipped("Rates_27Q1.csv", RATES_27Q1),
        "Zip4Q127C.zip": zipped("Zip4Q127C.txt", ZIP4_27Q1),
    }

    def get(url):
        get.urls.append(url)
        if url == dor_update.PAGE:
            return page.encode()
        return files[url.rsplit("/", 1)[-1]]
    get.urls = []
    return get


class LinksTest(unittest.TestCase):
    def test_links_are_read_from_the_page(self):
        links = dor_update.find_links(PAGE)
        self.assertEqual(links[(27, 1)], {
            "rates": "https://dor.wa.gov/sites/default/files/2026-11/Rates_27Q1.zip",
            "zip4": "https://dor.wa.gov/sites/default/files/2026-11/Zip4Q127C.zip",   # not the long (E) file
        })
        self.assertEqual(links[(26, 4)]["rates"], "https://dor.wa.gov/sites/default/files/2026-08/Rates_26Q4.zip")
        self.assertEqual(links[(26, 3)], {"rates": "https://dor.wa.gov/sites/default/files/2026-05/Rates_26Q3.zip"})

    def test_quarters(self):
        self.assertEqual(dor_update.quarter_of(date(2026, 12, 1)), (26, 4))
        self.assertEqual(dor_update.quarter_of(date(2027, 1, 1)), (27, 1))
        self.assertEqual(dor_update.next_quarter((26, 4)), (27, 1))


class Zip5Test(unittest.TestCase):
    def test_a_split_zip_gets_the_location_covering_most_of_it(self):
        rows = {r[0]: r for r in dor_update.zip5_rows(ZIP4_26Q4)}
        self.assertEqual(rows["98004"][:2], ["98004", "1704"])
        self.assertEqual(rows["98004"][5], "0.8333")         # 4999 of 5999 ZIP+4 codes
        self.assertEqual(rows["98101"][1:6], ["1726", "0.065", "0.0405", "0.1055", "1.0000"])


class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        (self.folder / "Rates_26Q3.csv").write_text("old")       # an ended quarter
        (self.folder / "Rates_26Q4.csv").write_text(RATES_26Q4)

    def test_writes_this_and_next_quarter_and_reports_rate_changes(self):
        lines = dor_update.update(self.folder, today=date(2026, 12, 1), get=fake_dor(), log=lambda _: None)
        names = sorted(p.name for p in self.folder.iterdir())
        self.assertEqual(names, ["Rates_26Q4.csv", "Rates_27Q1.csv", "Zip5_26Q4.csv", "Zip5_27Q1.csv"])
        self.assertIn("  Seattle (1726): 10.55% -> 10.75%", lines)
        self.assertIn("removed Rates_26Q3.csv (quarter ended)", lines)
        self.assertNotIn("\r", (self.folder / "Rates_27Q1.csv").read_text())

    def test_next_quarter_not_posted_yet(self):
        page = "\n".join(l for l in PAGE.splitlines() if "27" not in l)
        lines = dor_update.update(self.folder, today=date(2026, 12, 1), get=fake_dor(page), log=lambda _: None)
        self.assertIn("27Q1: not posted yet", lines)

    def test_missing_current_quarter_is_an_error(self):
        with self.assertRaises(RuntimeError):
            dor_update.update(self.folder, today=date(2027, 4, 2), get=fake_dor(), log=lambda _: None)

    def test_dry_run_writes_nothing(self):
        dor_update.update(self.folder, today=date(2026, 12, 1), get=fake_dor(), dry_run=True, log=lambda _: None)
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ["Rates_26Q3.csv", "Rates_26Q4.csv"])


class ResolverWithDorFilesTest(unittest.TestCase):
    """The engine with the files dor_update.py writes: always DOR's rate, for the day."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        dor_update.update(self.tmp.name, today=date(2026, 12, 1), get=fake_dor(), log=lambda _: None)

    def engine(self, day):
        wa = WashingtonResolver.from_files(self.tmp.name, today=lambda: day)
        return TaxEngine(RATES, resolvers={"WA": wa})

    def test_the_quarter_in_effect_is_used(self):
        seattle = Address("", "", "WA", "98101")
        dec = self.engine(date(2026, 12, 31)).calculate("98101", "100", "WA", address=seattle)
        jan = self.engine(date(2027, 1, 1)).calculate("98101", "100", "WA", address=seattle)
        self.assertEqual((dec.total_tax, dec.source, dec.rate_version), (Decimal("10.55"), "dor-zip5", "dor-20261001"))
        self.assertEqual((jan.total_tax, jan.rate_version), (Decimal("10.75"), "dor-20270101"))
        self.assertEqual(jan.region, "SEATTLE (1726)")

    def test_zip_only_uses_dor_not_the_zip5_tables(self):
        # The shared ZIP5 table says 10.55% for 98004; DOR's main location there is Bellevue, 10.3%.
        result = self.engine(date(2026, 12, 1)).calculate("98004", "100", "WA")
        self.assertEqual((result.total_tax, result.source), (Decimal("10.30"), "dor-zip5"))

    def test_a_zip_dor_does_not_know_is_an_error(self):
        with self.assertRaises(UnknownZipError):
            self.engine(date(2026, 12, 1)).calculate("98999", "100", "WA")


if __name__ == "__main__":
    unittest.main()
