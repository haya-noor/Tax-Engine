"""Rates by address from the Streamlined Sales Tax (SST) rate and boundary files.

About 24 SST member states publish their rates in one shared layout, posted each
quarter on https://www.streamlinedsalestax.org/for-states/rate-and-boundary-files:

- The rate file (e.g. OHR2026Q4SEP17.csv): one row per taxing jurisdiction.
      State FIPS, Jurisdiction type, Jurisdiction FIPS, General rate intrastate,
      General rate interstate, Food/drug rate intrastate, Food/drug rate interstate,
      Begin date, End date
  Jurisdiction types: 45 state, 00 county, 01 city; anything else is a special
  district (Ohio uses 63 for transit authorities).

- The boundary file (e.g. OHB2026Q4SEP17.zip): which jurisdictions cover each
  address range (record type A), ZIP+4 range (4) or 5-digit ZIP (Z). Fields 23-27
  are the state FIPS, whether state tax applies, the county, place and place class;
  from field 30 on come up to 20 special districts, three fields each (source,
  district code, type of taxing authority).

The full boundary file is too big to ship (every street range in the state), so
sst_update.py turns it into three small files per quarter that this module reads:

    Zip5_<YYYY>Q<n>.csv    every ZIP: the jurisdictions covering most of it, and how much (SHARE)
    Zip4_<YYYY>Q<n>.csv    ZIP+4 ranges, only for ZIPs that cross a tax boundary
    Addr_<YYYY>Q<n>.csv    street ranges, only for ZIPs that cross a tax boundary

plus the rate file itself as Rates_<YYYY>Q<n>.csv. A ZIP that sits in one set of
jurisdictions needs nothing more than its Zip5 row; only ZIPs that cross a line
need the street address.

SstResolver finds an address's jurisdictions (street range, then ZIP+4, then
ZIP), adds up their rates for the day, and returns a RateRow with the breakdown.
Each SST state's folder sets it up with its own code, FIPS number and names
(see taxengine/states/ohio/).
"""

import csv
import io
import logging
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path

from .tax_calculator import RateRow, normalize_zip

log = logging.getLogger(__name__)

STATE_TYPE, COUNTY_TYPE, CITY_TYPE = "45", "00", "01"
OPEN_END = "99991231"


# ---------------------------------------------------------------- rate file

@dataclass(frozen=True)
class SstRate:
    jtype: str          # 45 state, 00 county, 01 city, other: special district
    fips: str
    general_intrastate: Decimal
    general_interstate: Decimal
    begin: str          # YYYYMMDD
    end: str            # YYYYMMDD


def _date8(text):
    """A YYYYMMDD date; empty means open-ended."""
    return (text or "").strip() or OPEN_END


def read_text_rows(path):
    """CSV rows from a .csv/.txt file, or from the one CSV inside a .zip."""
    path = Path(path)
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.lower().endswith((".csv", ".txt"))]
            if not names:
                raise ValueError(f"{path}: no CSV inside")
            with z.open(names[0]) as f:
                yield from csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))
        return
    with open(path, newline="", encoding="utf-8-sig") as f:
        yield from csv.reader(f)


def load_sst_rates(path):
    """Read an SST rate file into {(jtype, fips): [SstRate, ...]}. Header rows are skipped."""
    out = {}
    for row in read_text_rows(path):
        row = [c.strip() for c in row]
        if len(row) < 9 or not row[0].isdigit():
            continue
        rate = SstRate(row[1].zfill(2), row[2], Decimal(row[3] or 0), Decimal(row[4] or 0),
                       _date8(row[7]), _date8(row[8]))
        out.setdefault((rate.jtype, rate.fips), []).append(rate)
    return out


def rate_on(rates, jtype, fips, day, interstate=True):
    """The general rate of one jurisdiction on day (YYYYMMDD), or None if it has none then."""
    for r in rates.get((jtype, fips), ()):
        if r.begin <= day <= r.end:
            return r.general_interstate if interstate else r.general_intrastate
    return None


# ------------------------------------------------------------ jurisdictions

@dataclass(frozen=True)
class Jurisdictions:
    """The taxing jurisdictions that cover one place."""
    state_applies: bool
    county: str
    place: str = ""
    specials: tuple = ()        # ((type, code), ...)

    def taxing(self, rates):
        """Only the parts that levy a rate in this rate file (e.g. Ohio's cities levy no
        sales tax), so places that differ only in non-taxing ways count as one tax area."""
        types = {t for t, _ in rates}
        specials = tuple(sp for sp in self.specials
                         if any(code == sp[1] and (not sp[0] or t == sp[0]) for t, code in rates))
        return Jurisdictions(self.state_applies, self.county,
                             self.place if (CITY_TYPE, self.place) in rates else "",
                             specials) if types else self

    def key(self):
        """A compact text form for the derived files: 'Y|049||63:25000'."""
        specials = ";".join(f"{t}:{c}" for t, c in self.specials)
        return f"{'Y' if self.state_applies else 'N'}|{self.county}|{self.place}|{specials}"

    @classmethod
    def from_key(cls, key):
        state, county, place, specials = key.split("|")
        pairs = tuple(tuple(s.split(":", 1)) for s in specials.split(";") if s)
        return cls(state == "Y", county, place, pairs)


# ------------------------------------------------------------ boundary file

@dataclass(frozen=True)
class BoundaryRecord:
    kind: str           # A (street range), 4 (ZIP+4 range) or Z (ZIP)
    begin: str
    end: str
    low: str = ""       # street number range (A)
    high: str = ""
    odd_even: str = ""  # O, E or B (both)
    pre_dir: str = ""
    street: str = ""
    suffix: str = ""
    post_dir: str = ""
    city: str = ""
    zip_code: str = ""      # A: the address's ZIP; 4 and Z: the low ZIP of the range
    zip_high: str = ""
    plus4_low: str = ""
    plus4_high: str = ""
    juris: Jurisdictions = None


def _field(row, number):
    """Field by its 1-based number in the SST layout, '' when the row is shorter."""
    return row[number - 1].strip() if len(row) >= number else ""


def parse_boundary_row(row, state_fips):
    """One boundary file row -> BoundaryRecord, or None for headers and other states."""
    kind = _field(row, 1).upper()
    if kind not in ("A", "4", "Z") or _field(row, 23) != state_fips:
        return None
    specials = []
    for start in range(30, 90, 3):          # 20 special districts: source, code, type
        code = _field(row, start + 1)
        if code:
            specials.append((_field(row, start + 2) or "", code))
    juris = Jurisdictions(
        state_applies=_field(row, 24) not in ("", "00"),
        county=_field(row, 25).zfill(3) if _field(row, 25) else "",
        place=_field(row, 26),
        specials=tuple(specials),
    )
    # Fields 18-21 on ZIP+4 and ZIP rows: ZIP low, extension low, ZIP high, extension high
    # (the order in Ohio's files; its instructions page lists them as 18, 20, 19, 21).
    zip_low = _field(row, 16) if kind == "A" else _field(row, 18)
    return BoundaryRecord(
        kind=kind, begin=_date8(_field(row, 2)), end=_date8(_field(row, 3)),
        low=_field(row, 4), high=_field(row, 5), odd_even=_field(row, 6).upper(),
        pre_dir=_field(row, 7).upper(), street=_field(row, 8).upper(), suffix=_field(row, 9).upper(),
        post_dir=_field(row, 10).upper(), city=_field(row, 15).upper(),
        zip_code=zip_low.zfill(5) if zip_low else "",
        zip_high=(_field(row, 20) or zip_low).zfill(5) if kind != "A" and zip_low else "",
        plus4_low=_field(row, 19) if kind == "4" else _field(row, 17),
        plus4_high=_field(row, 21) if kind == "4" else _field(row, 17),
        juris=juris,
    )


def read_boundary(path, state_fips):
    for row in read_text_rows(path):
        rec = parse_boundary_row(row, state_fips)
        if rec:
            yield rec


# --------------------------------------------------------- street matching

DIRECTIONS = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W", "NORTHEAST": "NE",
              "NORTHWEST": "NW", "SOUTHEAST": "SE", "SOUTHWEST": "SW"}
SUFFIXES = {"AVENUE": "AVE", "AV": "AVE", "STREET": "ST", "STR": "ST", "ROAD": "RD", "DRIVE": "DR",
            "BOULEVARD": "BLVD", "LANE": "LN", "COURT": "CT", "PLACE": "PL", "CIRCLE": "CIR",
            "PARKWAY": "PKWY", "HIGHWAY": "HWY", "TERRACE": "TER", "TRAIL": "TRL", "SQUARE": "SQ",
            "PIKE": "PIKE", "WAY": "WAY", "ALLEY": "ALY", "EXPRESSWAY": "EXPY", "FREEWAY": "FWY",
            "CROSSING": "XING", "POINT": "PT", "RUN": "RUN", "PATH": "PATH", "LOOP": "LOOP",
            "COVE": "CV", "TRACE": "TRCE", "RIDGE": "RDG", "HILL": "HL", "GROVE": "GRV",
            "MEADOW": "MDW", "MEADOWS": "MDWS", "COMMONS": "CMNS", "ROW": "ROW", "WALK": "WALK"}
SUFFIX_ABBREVIATIONS = set(SUFFIXES.values())
UNIT_WORDS = {"APT", "APARTMENT", "UNIT", "STE", "SUITE", "FL", "FLOOR", "RM", "ROOM", "BLDG", "LOT", "#"}


@dataclass(frozen=True)
class Street:
    number: int
    pre_dir: str
    name: str
    suffix: str
    post_dir: str


def parse_street(line1):
    """'450 N. Main Street Apt 2' -> Street(450, 'N', 'MAIN', 'ST', ''); None without a house number."""
    text = re.sub(r"[.,]", " ", (line1 or "").upper()).replace("#", " # ")
    tokens = text.split()
    if not tokens:
        return None
    number = re.match(r"^(\d+)", tokens[0])
    if not number:
        return None
    tokens = tokens[1:]
    for i, t in enumerate(tokens):         # drop the unit: "APT 2", "# 5"
        if t in UNIT_WORDS:
            tokens = tokens[:i]
            break
    pre = post = suffix = ""
    # From the end inwards, so "7 North Ave" is North Avenue, not "Ave" with a direction.
    if len(tokens) > 1 and DIRECTIONS.get(tokens[-1], tokens[-1]) in DIRECTIONS.values():
        post, tokens = DIRECTIONS.get(tokens[-1], tokens[-1]), tokens[:-1]
    if len(tokens) > 1 and SUFFIXES.get(tokens[-1], tokens[-1]) in SUFFIX_ABBREVIATIONS:
        suffix, tokens = SUFFIXES.get(tokens[-1], tokens[-1]), tokens[:-1]
    if len(tokens) > 1 and DIRECTIONS.get(tokens[0], tokens[0]) in DIRECTIONS.values():
        pre, tokens = DIRECTIONS.get(tokens[0], tokens[0]), tokens[1:]
    if not tokens:
        return None
    return Street(int(number.group(1)), pre, " ".join(tokens), suffix, post)


def zip5_of(zip_code):
    """'43017-1234', '430171234' or '43017' -> '43017'."""
    digits = "".join(c for c in str(zip_code) if c.isdigit())
    return digits[:5] if len(digits) == 9 else normalize_zip(zip_code)


def _number(text):
    found = re.match(r"^\d+", text or "")
    return int(found.group(0)) if found else None


def street_matches(rec, street):
    """Does a street-range record (as a dict from Addr_*.csv) cover this street address?"""
    if rec["STREET"] != street.name:
        return False
    for key, value in (("SUFFIX", street.suffix), ("PREDIR", street.pre_dir), ("POSTDIR", street.post_dir)):
        if rec[key] and value and rec[key] != value:
            return False
    low, high = _number(rec["LOW"]), _number(rec["HIGH"])
    if low is None or high is None or not low <= street.number <= high:
        return False
    parity = rec["ODDEVEN"]
    return not (parity == "O" and street.number % 2 == 0 or parity == "E" and street.number % 2 == 1)


# ------------------------------------------------------------- derived files

ZIP5_COLUMNS = ["ZIP", "JURIS", "SHARE", "EFF_START", "EFF_END"]
ZIP4_COLUMNS = ["ZIP", "PLUS4_LOW", "PLUS4_HIGH", "JURIS", "EFF_START", "EFF_END"]
ADDR_COLUMNS = ["ZIP", "LOW", "HIGH", "ODDEVEN", "PREDIR", "STREET", "SUFFIX", "POSTDIR", "CITY",
                "JURIS", "EFF_START", "EFF_END"]
QUARTER_FILE = re.compile(r"^(Rates|Zip5|Zip4|Addr)_(\d{4})Q([1-4])\.csv$")


def _dict_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def _in_effect(rec, day):
    return rec["EFF_START"] <= day <= rec["EFF_END"]


@dataclass
class SstQuarter:
    """One quarter's files for one state."""
    name: str                   # e.g. '2026Q4'
    effective: str              # first day of the quarter, YYYYMMDD
    rates: dict = field(default_factory=dict)
    zip5: dict = field(default_factory=dict)        # {zip: [row, ...]}
    zip4: dict = field(default_factory=dict)        # {zip: [row, ...]}
    addr: dict = field(default_factory=dict)        # {zip: [row, ...]}


def quarter_start(year, quarter):
    return f"{year}{(int(quarter) - 1) * 3 + 1:02d}01"


def load_quarters(folder):
    """Read the derived files in folder, grouped by quarter."""
    quarters = {}
    folder = Path(folder)
    if not folder.is_dir():
        return []
    for path in sorted(folder.iterdir()):
        found = QUARTER_FILE.match(path.name)
        if not found:
            continue
        kind, year, q = found.groups()
        quarter = quarters.setdefault(f"{year}Q{q}", SstQuarter(f"{year}Q{q}", quarter_start(year, q)))
        if kind == "Rates":
            quarter.rates = load_sst_rates(path)
        else:
            table = {"Zip5": quarter.zip5, "Zip4": quarter.zip4, "Addr": quarter.addr}[kind]
            for rec in _dict_rows(path):
                table.setdefault(rec["ZIP"], []).append(rec)
    return sorted(quarters.values(), key=lambda q: q.effective)


class SstResolver:
    """Rates by address for one SST state, from the derived files in its folder.

    state: 'OH'; state_fips: '39'; county_names: {'049': 'Franklin', ...};
    special_names: {code: name} for special districts, when known.
    interstate: use the rate file's interstate rate (a seller shipping from another
    state); False for the intrastate rate. In most states they are the same.
    """

    def __init__(self, state, state_fips, folder, county_names=None, special_names=None,
                 special_label="District", interstate=True, today=date.today):
        self.state = state
        self.state_fips = state_fips
        self.folder = Path(folder)
        self._quarters = None
        self.county_names = county_names or {}
        self.special_names = special_names or {}
        self.special_label = special_label
        self.interstate = interstate
        self.today = today

    @property
    def quarters(self):
        """The files, read on first use so a server that never taxes this state doesn't load them."""
        if self._quarters is None:
            self._quarters = load_quarters(self.folder)
        return self._quarters

    def has_files(self):
        return any(self.folder.glob("Zip5_*.csv"))

    def files(self):
        """The quarter in effect today (the earliest one before any is in effect)."""
        if not self.quarters:
            return None
        day = self.today().strftime("%Y%m%d")
        current = [q for q in self.quarters if q.effective <= day]
        return current[-1] if current else self.quarters[0]

    @property
    def strict(self):
        """True once this state's files are present: its rates then come only from them."""
        return self.has_files()

    def find(self, address):
        """(Jurisdictions, source) for an address, or (None, '')."""
        files = self.files()
        if not files:
            return None, ""
        day = self.today().strftime("%Y%m%d")
        digits = "".join(c for c in str(address.zip_code) if c.isdigit())
        zip5 = zip5_of(address.zip_code)
        plus4 = digits[5:9] if len(digits) == 9 else ""

        street = parse_street(address.line1) if address.line1 else None
        if street and zip5 in files.addr:
            found = {rec["JURIS"] for rec in files.addr[zip5]
                     if _in_effect(rec, day) and street_matches(rec, street)}
            if len(found) == 1:
                return Jurisdictions.from_key(found.pop()), "sst-address"
            if len(found) > 1:
                log.warning("%s: %r in %s matches more than one tax area; using the ZIP", self.state,
                            address.line1, zip5)
        if plus4 and zip5 in files.zip4:
            for rec in files.zip4[zip5]:
                if _in_effect(rec, day) and rec["PLUS4_LOW"] <= plus4 <= rec["PLUS4_HIGH"]:
                    return Jurisdictions.from_key(rec["JURIS"]), "sst-zip4"
        rows = [r for r in files.zip5.get(zip5, ()) if _in_effect(r, day)]
        if rows:
            return Jurisdictions.from_key(rows[0]["JURIS"]), "sst-zip5"
        return None, ""

    def rates_for(self, juris, day=None):
        """[(layer, rate, name), ...] for the jurisdictions on day: state, county, city, special."""
        files = self.files()
        day = day or self.today().strftime("%Y%m%d")
        out = []
        if juris.state_applies:
            rate = rate_on(files.rates, STATE_TYPE, self.state_fips, day, self.interstate)
            if rate is None:
                raise LookupError(f"{self.state}: the rate file has no state rate for {day}")
            out.append(("state", rate, self.state))
        if juris.county:
            rate = rate_on(files.rates, COUNTY_TYPE, juris.county, day, self.interstate)
            if rate:
                out.append(("county", rate, self.county_name(juris.county)))
        if juris.place:
            rate = rate_on(files.rates, CITY_TYPE, juris.place, day, self.interstate)
            if rate:
                out.append(("city", rate, f"City {juris.place}"))
        for jtype, code in juris.specials:
            rate = self._special_rate(files.rates, jtype, code, day)
            if rate:
                out.append(("special", rate, self.special_names.get(code, f"{self.special_label} {code}")))
        return out

    def _special_rate(self, rates, jtype, code, day):
        if jtype:
            return rate_on(rates, jtype, code, day, self.interstate)
        # The boundary file may leave the type out; any non-state/county/city row with this code.
        for t, fips in rates:
            if fips == code and t not in (STATE_TYPE, COUNTY_TYPE, CITY_TYPE):
                found = rate_on(rates, t, code, day, self.interstate)
                if found is not None:
                    return found
        return None

    def county_name(self, county):
        name = self.county_names.get(county)
        return f"{name} County" if name else f"County {county}"

    def resolve(self, address):
        juris, source = self.find(address)
        if juris is None:
            return None
        layers = self.rates_for(juris)
        totals = {"state": Decimal(0), "county": Decimal(0), "city": Decimal(0), "special": Decimal(0)}
        names = {}
        for layer, rate, name in layers:
            totals[layer] += rate
            names[layer] = f"{names[layer]} + {name}" if layer in names else name
        region = (f"{self.county_name(juris.county)} ({juris.county})" if juris.county
                  else f"{self.state} (no county)")
        return RateRow(
            state=self.state,
            zip_code=zip5_of(address.zip_code),
            region=region,
            combined=sum(totals.values()),
            state_rate=totals["state"],
            county_rate=totals["county"],
            city_rate=totals["city"],
            special_rate=totals["special"],
            source=source,
            version=f"sst-{self.files().name}",
            layered=True,
            jurisdictions=tuple((k, v) for k, v in names.items() if k != "state"),
        )
