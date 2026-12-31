"""Download Missouri's rate and boundary files and make the small files the engine reads.

    python -m taxengine.states.missouri.update_dor_files

The Missouri Department of Revenue posts its files each quarter on
https://dor.mo.gov/taxation/business/tax-types/sales-use/ (Remote Seller section):

    dor-rate-database-q1-2027.xlsx       one row per jurisdiction, like an SST rate file
    dor-boundary-database-q1-2027.csv    address, ZIP+4 and ZIP records, like an SST boundary file

They are the SST layout with two differences, which this script undoes before handing
them to taxengine/shared/sst_update.py: the rate file is a spreadsheet with the
interstate and intrastate columns swapped, and the boundary file lists the special
districts' sources, codes and types in three blocks instead of three fields per district.
Interstate rates are Missouri's use tax rates, which remote sellers collect.

It builds the current quarter and the next one, when posted, into sst-files/, and
removes quarters that have ended.
"""

import re
import sys
import tempfile
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

from ...shared.rate_files import csv_rows, fetch, quarter_of, write_csv
from ...shared.sst_update import build_quarter, remove_ended
from . import SETUP

FILES = "https://dor.mo.gov/taxation/business/tax-types/sales-use/documents"
NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
SST_RATE_HEADER = ["State FIPS", "Jurisdiction Type", "Jurisdiction FIPS", "General Rate Intrastate",
                   "General Rate Interstate", "Food/Drug Rate Intrastate", "Food/Drug Rate Interstate",
                   "Effective Begin Date", "Effective End Date"]


def xlsx_rows(path):
    """The first sheet's rows as lists of strings (no spreadsheet library needed)."""
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("x:si", NS):
                strings.append("".join(t.text or "" for t in si.iter(f"{{{NS['x']}}}t")))
        sheet = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
    for row in sheet.iter(f"{{{NS['x']}}}row"):
        cells = {}
        for c in row.findall("x:c", NS):
            col = re.match(r"[A-Z]+", c.get("r")).group()
            index = sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(reversed(col))) - 1
            v = c.find("x:v", NS)
            text = c.findtext("x:is/x:t", "", NS) if c.get("t") == "inlineStr" else (v.text if v is not None else "")
            cells[index] = strings[int(text)] if c.get("t") == "s" else text or ""
        yield [cells.get(i, "") for i in range(max(cells, default=-1) + 1)]


def _rate(text):
    return f"{Decimal(text or '0').quantize(Decimal('0.000001')).normalize():f}"


def sst_rates(rows):
    """Missouri's rate rows (state, type, fips, interstate, intrastate, interstate food,
    intrastate food, start, end) in the SST order."""
    out = []
    for row in rows:
        if not row or not row[0].isdigit():
            continue        # the header and empty rows
        state, jtype, fips, inter, intra, food_inter, food_intra, start, end = (row + [""] * 9)[:9]
        out.append([state, jtype.zfill(2), fips, _rate(intra), _rate(inter), _rate(food_intra),
                    _rate(food_inter), start, end])
    return out


def sst_boundary_row(row):
    """A Missouri boundary row with its special districts as SST triples (source, code, type).
    The 20th district's code field holds the row's jurisdiction code ("15670-019-007")
    instead, so it is left out."""
    row = row + [""] * (90 - len(row))
    sources, codes, types = [row[29]] + row[32:51], [row[30]] + row[51:69] + [""], [row[31]] + row[70:89]
    return row[:29] + [field for triple in zip(sources, codes, types) for field in triple]


def name(kind, quarter):
    year, q = quarter[:4], quarter[-1]
    return f"dor-{kind}-database-q{q}-{year}.{'xlsx' if kind == 'rate' else 'csv'}"


def build(quarter, rates_xlsx, boundary_csv, out_dir=SETUP.SST_DIR, as_of=None):
    with tempfile.TemporaryDirectory() as tmp:
        rates = Path(tmp) / "rates.csv"
        write_csv(rates, SST_RATE_HEADER, sst_rates(xlsx_rows(rates_xlsx)))
        boundary = Path(tmp) / "boundary.csv"
        write_csv(boundary, [], (sst_boundary_row(r) for r in csv_rows(boundary_csv) if r and r[0] in "A4Z"))
        return build_quarter(rates, boundary, SETUP.STATE_FIPS, out_dir, quarter,
                             [Path(rates_xlsx).name, Path(boundary_csv).name], as_of=as_of,
                             zip_level=SETUP.zip_level)


def main(today=None):
    today = today or date.today()
    year, q = quarter_of(today)
    quarters = [f"{year}Q{q}", f"{year + q // 4}Q{q % 4 + 1}"]      # this quarter and the next
    for quarter in quarters:
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for kind in ("rate", "boundary"):
                try:
                    data = fetch(f"{FILES}/{name(kind, quarter)}", timeout=600)
                except OSError as e:
                    print(f"MO {quarter}: {name(kind, quarter)} not posted ({e})")
                    break
                paths.append(Path(tmp) / name(kind, quarter))
                paths[-1].write_bytes(data)
            else:
                stats = build(quarter, *paths, as_of=max(quarter, quarters[0]))
                print(f"MO {quarter}: {stats['zips']} ZIPs, {stats['split_zips']} cross a tax boundary")
    for q in remove_ended(SETUP.SST_DIR, today):
        print(f"MO {q}: removed (ended)")


if __name__ == "__main__":
    sys.exit(main())
