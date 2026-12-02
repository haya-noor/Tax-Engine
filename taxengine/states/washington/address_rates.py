"""Washington rates by street address, from the Department of Revenue (DOR).

A ZIP code can cross city lines, so a rate picked by the ZIP alone is sometimes
the wrong city's. For example, 98004 is Bellevue (10.3%) but the ZIP5 table
gives Seattle's 10.55%. DOR assigns every address a location code with its own
rate, and offers two ways to find it:

- The address lookup web service: send the street, city and ZIP, get back the
  location code and rate. Always current, but needs the network.
  https://dor.wa.gov/wa-sales-tax-rate-lookup-url-interface

- The quarterly ZIP+4 file: maps each ZIP+4 range to a location code. Works
  offline, but only when the address has a 9-digit ZIP.
  https://dor.wa.gov/taxes-rates/sales-use-tax-rates/downloadable-database

- Zip5_YYQn.csv, made from that ZIP+4 file by dor_update.py: one location per
  5-digit ZIP (the one covering most of it). The backup when neither of the
  above can place the address.

WashingtonResolver tries those in order. Once the Zip5 file is there, every
Washington rate comes from DOR: an address it can't place at all is an error,
never a rate from another source. Without it, the engine falls back to the
shared ZIP5 tables in data/ as before.

dor-files/ can hold more than one quarter (dor_update.py adds the next quarter
as soon as DOR posts it); the resolver uses the files in effect on the day.
"""

import csv
import logging
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from ...shared.tax_calculator import Address, RateRow, normalize_zip  # noqa: F401  (Address re-exported)

# Drop DOR's quarterly files here, unzipped (.csv or .txt, any names).
DEFAULT_DOR_DIR = Path(__file__).resolve().parent / "dor-files"

log = logging.getLogger(__name__)

LOOKUP_URL = "https://webgis.dor.wa.gov/webapi/AddressRates.aspx"

# DOR result codes that point at one location: 0-4 mean the address or its
# ZIP+4 was found. 5 means only the 5-digit ZIP matched, which is the case
# we are trying to avoid, so it falls through to the next source.
FOUND_CODES = {"0", "1", "2", "3", "4"}


@dataclass(frozen=True)
class Location:
    code: str
    name: str
    state_rate: Decimal
    local_rate: Decimal
    rate: Decimal


RATES_COLUMNS = ["NAME", "CODE", "STATE", "LOCAL", "RTA", "RATE", "EFFECTIVE DATE", "EXPIRATION DATE"]
ZIP4_COLUMNS = ["ZIP", "PLUS4_LOW", "PLUS4_HIGH", "CODE", "STATE", "LOCAL", "TOT_RATE", "EFF_START", "EFF_END"]
ZIP5_COLUMNS = ["ZIP", "CODE", "STATE", "LOCAL", "RATE", "SHARE", "EFF_START", "EFF_END"]


def _rows(path, columns):
    """Rows of a DOR file as dicts keyed by upper-case column name.

    Works with or without a header row; without one, columns gives the order.
    """
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        first = next(reader, None)
        if first is None:
            return
        header = [c.strip().upper() for c in first]
        if "CODE" in header:
            keys = header
        else:
            keys = columns
            yield dict(zip(keys, (c.strip() for c in first)))
        for row in reader:
            if row:
                yield dict(zip(keys, (c.strip() for c in row)))


def _kind(path):
    """'rates', 'zip4', 'zip5' or None, from the header or the number of columns."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            first = next(csv.reader(f), [])
    except (OSError, UnicodeDecodeError):
        return None
    header = [c.strip().upper() for c in first]
    if "SHARE" in header:
        return "zip5"
    if "PLUS4_LOW" in header or (len(first) == len(ZIP4_COLUMNS) and "CODE" not in header):
        return "zip4"
    if "RTA" in header or (len(first) == len(RATES_COLUMNS) and "CODE" not in header):
        return "rates"
    return None


def load_location_rates(path):
    """Read DOR's Rates file (from Rates_YYQn.zip) into {code: Location}.

    Columns: NAME, CODE, STATE, LOCAL, RTA, RATE, EFFECTIVE DATE, EXPIRATION DATE.
    LOCAL already includes any RTA rate, so RATE = STATE + LOCAL.
    """
    out = {}
    for rec in _rows(path, RATES_COLUMNS):
        code = rec["CODE"].zfill(4)
        out[code] = Location(code, rec["NAME"], Decimal(rec["STATE"]), Decimal(rec["LOCAL"]), Decimal(rec["RATE"]))
    return out


def split_zip(zip_code):
    """'98004-1234' or '980041234' -> ('98004', '1234'); '98004' -> ('98004', None)."""
    digits = "".join(c for c in str(zip_code) if c.isdigit())
    if len(digits) == 9:
        return digits[:5], digits[5:]
    return normalize_zip(zip_code), None


class Zip4Table:
    """DOR's ZIP+4 short file (from Zip4QnYYC.zip).

    Columns: ZIP, PLUS4_LOW, PLUS4_HIGH, CODE, STATE, LOCAL, TOT_RATE, EFF_START, EFF_END.
    """

    def __init__(self, ranges):
        self.ranges = ranges    # {zip5: [(low, high, Location), ...]}

    @classmethod
    def load(cls, path):
        ranges = {}
        for rec in _rows(path, ZIP4_COLUMNS):
            loc = Location(rec["CODE"].zfill(4), "", Decimal(rec["STATE"]),
                           Decimal(rec["LOCAL"]), Decimal(rec["TOT_RATE"]))
            ranges.setdefault(rec["ZIP"].zfill(5), []).append(
                (rec["PLUS4_LOW"].zfill(4), rec["PLUS4_HIGH"].zfill(4), loc))
        return cls(ranges)

    def find(self, zip_code):
        """The Location for a 9-digit ZIP, or for a 5-digit ZIP that sits in one location only."""
        zip5, plus4 = split_zip(zip_code)
        ranges = self.ranges.get(zip5, [])
        if plus4:
            for low, high, loc in ranges:
                if low <= plus4 <= high:
                    return loc
            return None
        codes = {loc.code for _, _, loc in ranges}
        return ranges[0][2] if len(codes) == 1 else None


class Zip5Table:
    """Zip5_YYQn.csv (made by dor_update.py): the main DOR location of each 5-digit ZIP."""

    def __init__(self, rows):
        self.rows = rows        # {zip5: (Location, share)}

    @classmethod
    def load(cls, path):
        rows = {}
        for rec in _rows(path, ZIP5_COLUMNS):
            loc = Location(rec["CODE"].zfill(4), "", Decimal(rec["STATE"]),
                           Decimal(rec["LOCAL"]), Decimal(rec["RATE"]))
            rows[rec["ZIP"].zfill(5)] = (loc, Decimal(rec["SHARE"]))
        return cls(rows)

    def find(self, zip_code):
        found = self.rows.get(split_zip(zip_code)[0])
        return found[0] if found else None


def _effective(path, kind):
    """The first day a DOR file applies, as 'YYYYMMDD' ('' if the file doesn't say)."""
    columns = {"rates": RATES_COLUMNS, "zip4": ZIP4_COLUMNS, "zip5": ZIP5_COLUMNS}[kind]
    key = "EFFECTIVE DATE" if kind == "rates" else "EFF_START"
    # By position, not name: DOR renames headers between quarters (the 27Q1 rates
    # file calls this column LOCRTSMR_EFCTV_SQLDTS), but the order stays the same.
    for rec in _rows(path, columns):
        values = list(rec.values())
        position = columns.index(key)
        return values[position].strip() if len(values) > position else ""
    return ""


@dataclass
class RateFiles:
    """The DOR files for one quarter."""
    effective: str = ""             # 'YYYYMMDD'
    names: dict = field(default_factory=dict)
    zip4: "Zip4Table" = None
    zip5: "Zip5Table" = None
    version: str = ""               # e.g. 'dor-20270101'


def _fetch(url, timeout):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


class DorAddressLookup:
    """Calls DOR's address rate lookup. Answers are cached per address.

    fetch(url, timeout) -> response text; replace it in tests to avoid the network.
    """

    def __init__(self, fetch=_fetch, timeout=5):
        self.fetch = fetch
        self.timeout = timeout
        self.cache = {}

    def find(self, address):
        key = (address.line1.strip().upper(), address.city.strip().upper(), address.zip_code.strip())
        if key not in self.cache:
            self.cache[key] = self._ask(address)
        return self.cache[key]

    def _ask(self, address):
        query = urllib.parse.urlencode({
            "output": "text", "addr": address.line1, "city": address.city, "zip": address.zip_code,
        })
        try:
            text = self.fetch(f"{LOOKUP_URL}?{query}", self.timeout)
        except OSError as e:
            log.warning("WA DOR address lookup failed (%s); using the next rate source", e)
            return None     # network trouble: fall back to the next source
        # The answer looks like: LocationCode=3406 Rate=0.084 ResultCode=0
        fields = dict(part.split("=", 1) for part in text.split() if "=" in part)
        if fields.get("ResultCode") not in FOUND_CODES or not fields.get("LocationCode"):
            log.warning("WA DOR could not place %r, %r %r (result code %s); using the next rate source",
                        address.line1, address.city, address.zip_code, fields.get("ResultCode"))
            return None
        rate = Decimal(fields["Rate"])
        state_rate = Decimal("0.065")
        return Location(fields["LocationCode"].zfill(4), "", state_rate, rate - state_rate, rate)


class WashingtonResolver:
    """Finds the DOR location for a Washington address.

    Order: ZIP+4 file (when the ZIP has 9 digits), then the DOR web lookup (when
    there is a street), then the ZIP+4 file for a ZIP5 that sits in one
    location only, then the Zip5 file. Returns a RateRow, or None when nothing
    places it.

    strict: True once a Zip5 file is loaded. The engine then never uses another
    source for Washington: an address DOR can't place is an error.

    names: optional {code: Location} from load_location_rates(), for readable
    location names such as "Bellevue (1704)" instead of "Location 1704".
    quarters: [RateFiles], one per quarter in dor-files/; the one in effect
    today is used. zip4/names/zip5 given directly apply to every day.
    """

    def __init__(self, zip4=None, lookup=None, names=None, zip5=None, quarters=None, today=date.today):
        self.lookup = lookup
        self.quarters = sorted(quarters or [], key=lambda q: q.effective)
        if zip4 or names or zip5 or not self.quarters:
            self.quarters.insert(0, RateFiles("", names or {}, zip4, zip5))
        self.today = today

    @property
    def strict(self):
        return self.files().zip5 is not None

    # The files in effect today. Kept as attributes for older callers and tests.
    def files(self):
        today = self.today().strftime("%Y%m%d")
        current = [q for q in self.quarters if q.effective <= today]
        return current[-1] if current else self.quarters[0]

    @property
    def zip4(self):
        return self.files().zip4

    @property
    def names(self):
        return self.files().names

    @classmethod
    def from_files(cls, folder=DEFAULT_DOR_DIR, use_web_lookup=False, today=date.today):
        """Load the DOR files in folder: rates files, ZIP+4 short files and Zip5 files,
        recognised by their columns, not their names, and grouped by the day they apply."""
        folder = Path(folder)
        # rglob: unzipping often puts each file in its own subfolder (Rates_26Q4/, Zip4Q426C/).
        files = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in (".csv", ".txt"))
        quarters = {}
        for path in files:
            kind = _kind(path)
            if not kind:
                continue
            start = _effective(path, kind)
            q = quarters.setdefault(start, RateFiles(start, version=f"dor-{start}" if start else "dor"))
            if kind == "rates":
                q.names = load_location_rates(path)
            elif kind == "zip4":
                q.zip4 = Zip4Table.load(path)
            else:
                q.zip5 = Zip5Table.load(path)
        lookup = DorAddressLookup() if use_web_lookup else None
        return cls(lookup=lookup, quarters=list(quarters.values()), today=today)

    def resolve(self, address):
        files = self.files()
        zip5, plus4 = split_zip(address.zip_code)
        loc, source = None, ""
        if files.zip4 and plus4:
            loc, source = files.zip4.find(address.zip_code), "dor-zip4"
        if not loc and self.lookup and address.line1.strip():
            loc, source = self.lookup.find(address), "dor-address"
        if not loc and files.zip4 and not plus4:
            loc, source = files.zip4.find(zip5), "dor-zip4"
        if not loc and files.zip5:
            loc, source = files.zip5.find(zip5), "dor-zip5"
        if not loc:
            return None
        known = files.names.get(loc.code)
        region = f"{known.name} ({loc.code})" if known and known.name else f"Location {loc.code}"
        return RateRow(
            state="WA",
            zip_code=zip5,
            region=region,
            combined=loc.rate,
            state_rate=loc.state_rate,
            county_rate=Decimal(0),
            city_rate=loc.rate - loc.state_rate,   # DOR gives one local rate for city + county + transit
            special_rate=Decimal(0),
            source=source,
            version=files.version,
        )
