"""The helpers every state's rate files share (taxengine/shared/rate_files.py)."""

import io
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from taxengine import parse_states, split_zip
from taxengine.shared.rate_files import (csv_rows, dict_rows, in_effect, main_area, next_quarter, quarter_of,
                                         quarter_start, write_csv)


class QuarterTest(unittest.TestCase):
    def test_quarters(self):
        self.assertEqual(quarter_of(date(2026, 12, 1)), (2026, 4))
        self.assertEqual(quarter_of(date(2027, 1, 1)), (2027, 1))
        self.assertEqual(next_quarter((2026, 4)), (2027, 1))
        self.assertEqual(quarter_start(2027, 2), "20270401")

    def test_the_period_in_effect(self):
        periods = [SimpleNamespace(effective="20261001"), SimpleNamespace(effective="20270101")]
        self.assertIs(in_effect(periods, date(2026, 12, 31)), periods[0])
        self.assertIs(in_effect(periods, "20270101"), periods[1])
        self.assertIs(in_effect(periods, date(2026, 1, 1)), periods[0])     # none started yet: the earliest
        self.assertIsNone(in_effect([], date(2026, 1, 1)))


class FilesTest(unittest.TestCase):
    def test_csv_from_a_file_a_zip_bytes_or_text(self):
        text = "CODE,RATE\n1704,0.103\n"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("Rates_26Q4.csv", text)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rates.csv"
            write_csv(path, ["CODE", "RATE"], [["1704", "0.103"]])
            self.assertEqual(path.read_text(), text)        # Unix line endings
            zipped = Path(tmp) / "rates.zip"
            zipped.write_bytes(buf.getvalue())
            for source in (path, zipped, buf.getvalue(), text):
                self.assertEqual(list(csv_rows(source)), [["CODE", "RATE"], ["1704", "0.103"]])

    def test_dict_rows_with_or_without_a_header(self):
        self.assertEqual(list(dict_rows("code,rate\n1704,0.103\n", ["CODE", "RATE"], "CODE")),
                         [{"CODE": "1704", "RATE": "0.103"}])
        self.assertEqual(list(dict_rows("1704,0.103\n", ["CODE", "RATE"], "CODE")),
                         [{"CODE": "1704", "RATE": "0.103"}])

    def test_main_area(self):
        self.assertEqual(main_area({"b": 3, "a": 1}), ("b", 0.75))
        self.assertEqual(main_area({"b": 2, "a": 2})[0], "a")      # ties: the lowest key


class AddressTextTest(unittest.TestCase):
    def test_split_zip(self):
        self.assertEqual(split_zip("98004-1234"), ("98004", "1234"))
        self.assertEqual(split_zip("980041234"), ("98004", "1234"))
        self.assertEqual(split_zip("2108"), ("02108", None))

    def test_parse_states(self):
        self.assertEqual(parse_states("wa, OH"), ["WA", "OH"])
        self.assertIsNone(parse_states(""))


if __name__ == "__main__":
    unittest.main()
