"""Helpers every state's rate files use: reading and writing CSVs (plain or zipped) and spreadsheets,
downloading, quarters, and picking the files in effect on a day.

States publish rates quarterly (Washington's DOR, the SST files for Ohio and other
SST states). Each state's own code only knows its file layout; the plumbing is here.
"""

import csv
import gzip
import io
import re
import urllib.request
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

USER_AGENT = "tax-engine-rate-update/1.0"
XLSX = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


# ------------------------------------------------------------------ reading

def csv_rows(source):
    """Rows (lists of strings) from a path to a .csv/.txt file, a .zip holding one
    CSV, raw zip bytes, or CSV text."""
    if isinstance(source, bytes):
        yield from csv.reader(io.StringIO(unzip_csv(source)))
        return
    if isinstance(source, str) and "\n" in source:
        yield from csv.reader(io.StringIO(source))
        return
    path = Path(source)
    if path.suffix.lower() == ".zip":
        yield from csv.reader(io.StringIO(unzip_csv(path.read_bytes())))
        return
    with open(path, newline="", encoding="utf-8-sig") as f:
        yield from csv.reader(f)


def unzip_csv(data):
    """The text of the one CSV/TXT file inside zip bytes."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if n.lower().endswith((".csv", ".txt"))]
        if len(names) != 1:
            raise ValueError(f"expected one CSV in the zip, found {names}")
        return z.read(names[0]).decode("utf-8-sig")


def dict_rows(source, columns, header_marker):
    """Rows as dicts keyed by upper-case column name, with or without a header row.

    A first row containing header_marker (e.g. "CODE") is the header; otherwise
    columns gives the order and the first row is data.
    """
    rows = csv_rows(source)
    first = next(rows, None)
    if first is None:
        return
    header = [c.strip().upper() for c in first]
    keys = header if header_marker in header else columns
    if keys is columns:
        yield dict(zip(keys, (c.strip() for c in first)))
    for row in rows:
        if row:
            yield dict(zip(keys, (c.strip() for c in row)))


def xlsx_rows(path, sheet=None):
    """A sheet's rows as lists of strings (no spreadsheet library needed): the sheet named
    sheet, or the first. Dates come as Excel day numbers (see xlsx_date)."""
    with zipfile.ZipFile(path) as z:
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("x:si", XLSX):
                strings.append("".join(t.text or "" for t in si.iter(f"{{{XLSX['x']}}}t")))
        sheet = ElementTree.fromstring(z.read(_sheet_file(z, sheet)))
    for row in sheet.iter(f"{{{XLSX['x']}}}row"):
        cells = {}
        for c in row.findall("x:c", XLSX):
            col = re.match(r"[A-Z]+", c.get("r")).group()
            index = sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(reversed(col))) - 1
            v = c.find("x:v", XLSX)
            text = c.findtext("x:is/x:t", "", XLSX) if c.get("t") == "inlineStr" else (v.text if v is not None else "")
            cells[index] = strings[int(text)] if c.get("t") == "s" else text or ""
        yield [cells.get(i, "") for i in range(max(cells, default=-1) + 1)]


def _sheet_file(z, name):
    """The file in an open xlsx zip that holds the sheet called name (None: the first sheet)."""
    if name is None:
        return "xl/worksheets/sheet1.xml"
    rel = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    sheets = {s.get("name").strip(): s.get(rel) for s in
              ElementTree.fromstring(z.read("xl/workbook.xml")).iter(f"{{{XLSX['x']}}}sheet")}
    if name not in sheets:
        raise KeyError(f"no sheet {name!r}; the sheets are {', '.join(sheets)}")
    rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = next(r.get("Target") for r in rels if r.get("Id") == sheets[name])
    return "xl/" + target.lstrip("/").removeprefix("xl/")


def xlsx_date(value):
    """A spreadsheet date, as an Excel day number ("46023") or written out ("3/1/2024"), as a
    date; None for an empty cell."""
    value = value.strip()
    if not value:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", value):
        return date.fromordinal(date(1899, 12, 30).toordinal() + int(float(value)))
    month, day, year = (int(n) for n in value.split("/"))
    return date(year, month, day)


def open_text(path, mode="r"):
    """Open a text file for csv, gzip-compressed when its name ends in .gz."""
    path = Path(path)
    if path.suffix == ".gz":
        # mtime=0: the same rows give the same bytes, so an unchanged file isn't a change in git
        raw = gzip.GzipFile(path, mode + "b", mtime=0) if "w" in mode else gzip.open(path, "rb")
        return io.TextIOWrapper(raw, encoding="utf-8", newline="")
    return open(path, mode, newline="", encoding="utf-8")


def write_csv(path, header, rows):
    """Write a CSV with Unix line endings, so files diff cleanly in pull requests;
    gzip-compressed when the name ends in .gz."""
    with open_text(path, "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


# --------------------------------------------------------------- downloading

def fetch(url, timeout=120):
    """The bytes at url."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


# ------------------------------------------------------------------ quarters

def quarter_of(day):
    """date(2026, 12, 1) -> (2026, 4)."""
    return day.year, (day.month - 1) // 3 + 1


def next_quarter(q):
    year, n = q
    return (year + 1, 1) if n == 4 else (year, n + 1)


def quarter_start(year, quarter):
    """(2026, 4) -> '20261001'."""
    return f"{int(year)}{(int(quarter) - 1) * 3 + 1:02d}01"


def in_effect(periods, today=None, start=lambda p: p.effective):
    """The period in effect on today (YYYYMMDD or date): the latest one that has
    started, or the earliest one if none has. periods must be sorted by start."""
    if not periods:
        return None
    if isinstance(today, date) or today is None:
        today = (today or date.today()).strftime("%Y%m%d")
    started = [p for p in periods if start(p) <= today]
    return started[-1] if started else periods[0]


# ----------------------------------------------------------- ZIP summaries

def main_area(counts):
    """(key, share) of the area covering most of a ZIP, from {key: how much of it}.
    Ties go to the lowest key, so the result never depends on file order."""
    total = sum(counts.values())
    key = max(sorted(counts), key=lambda k: counts[k])
    return key, counts[key] / total if total else 0
