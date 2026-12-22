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

    Zip5_<YYYY>Q<n>.csv.gz    every ZIP: the jurisdictions covering most of it, and how much (SHARE)
    Zip4_<YYYY>Q<n>.csv.gz    ZIP+4 ranges, only for ZIPs that cross a tax boundary
    Addr_<YYYY>Q<n>.csv.gz    street ranges, only for ZIPs that cross a tax boundary

plus the rate file itself as Rates_<YYYY>Q<n>.csv. A ZIP that sits in one set of
jurisdictions needs nothing more than its Zip5 row; only ZIPs that cross a line
need the street address.

SstResolver finds an address's jurisdictions (street range, then ZIP+4, then
ZIP), adds up their rates for the day, and returns a RateRow with the breakdown.
Each SST state's folder sets it up with its own code, FIPS number and names
(see taxengine/states/ohio/).
"""

import csv
import logging
import re
import sys
from dataclasses import dataclass, field, replace
from datetime import date
from functools import lru_cache
from decimal import Decimal
from pathlib import Path

from .rate_files import csv_rows, in_effect, open_text, quarter_start
from .tax_calculator import RateRow, split_zip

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
    food_intrastate: Decimal        # the state's reduced rate for food and drugs, where it has one
    food_interstate: Decimal
    begin: str          # YYYYMMDD
    end: str            # YYYYMMDD


def _date8(text):
    """A YYYYMMDD date; empty means open-ended."""
    return (text or "").strip() or OPEN_END


def load_sst_rates(path):
    """Read an SST rate file into {(jtype, fips): [SstRate, ...]}. Header rows are skipped."""
    out = {}
    for row in csv_rows(path):
        row = [c.strip() for c in row]
        if len(row) < 9 or not row[0].isdigit():
            continue
        rate = SstRate(row[1].zfill(2), row[2], Decimal(row[3] or 0), Decimal(row[4] or 0),
                       Decimal(row[5] or 0), Decimal(row[6] or 0), _date8(row[7]), _date8(row[8]))
        out.setdefault((rate.jtype, rate.fips), []).append(rate)
    return out


def levying_jurisdictions(rates, day="00000000"):
    """{(type, code)} of the jurisdictions with a rate above 0 in effect on or after day."""
    return {key for key, rows in rates.items()
            if any(r.end >= day and (r.general_interstate or r.general_intrastate) for r in rows)}


def rate_on(rates, jtype, fips, day, interstate=True, food=False):
    """One jurisdiction's rate on day (YYYYMMDD): the general rate, or with food the
    food/drug (reduced) rate. None if it has no rate then."""
    for r in rates.get((jtype, fips), ()):
        if r.begin <= day <= r.end:
            if food:
                return r.food_interstate if interstate else r.food_intrastate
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

    def taxing(self, levying):
        """Only the parts that levy a tax, so places that differ only in non-taxing ways
        count as one tax area (Ohio's cities levy no sales tax, Wisconsin lists its cities
        at 0%, some districts have ended). levying: from levying_jurisdictions()."""
        if not levying:
            return self
        codes = {c for _, c in levying}
        specials = tuple(sp for sp in self.specials
                         if (tuple(sp) in levying if sp[0] else sp[1] in codes))   # a blank type matches any
        return Jurisdictions(self.state_applies, self.county,
                             self.place if (CITY_TYPE, self.place) in levying else "", specials)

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
    for row in csv_rows(path):
        rec = parse_boundary_row(row, state_fips)
        if rec:
            yield rec


# --------------------------------------------------------- street matching

DIRECTIONS = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W", "NORTHEAST": "NE",
              "NORTHWEST": "NW", "SOUTHEAST": "SE", "SOUTHWEST": "SW"}
# USPS street suffixes (Publication 28, appendix C1): full name -> standard abbreviation.
# The boundary files use the abbreviations; customers type either.
SUFFIXES = {"AVENUE": "AVE", "AV": "AVE", "STREET": "ST", "STR": "ST", "ROAD": "RD", "DRIVE": "DR",
            "BOULEVARD": "BLVD", "LANE": "LN", "COURT": "CT", "PLACE": "PL", "CIRCLE": "CIR",
            "PARKWAY": "PKWY", "HIGHWAY": "HWY", "TERRACE": "TER", "TRAIL": "TRL", "SQUARE": "SQ",
            "PIKE": "PIKE", "WAY": "WAY", "ALLEY": "ALY", "EXPRESSWAY": "EXPY", "FREEWAY": "FWY",
            "CROSSING": "XING", "POINT": "PT", "RUN": "RUN", "PATH": "PATH", "LOOP": "LOOP",
            "COVE": "CV", "TRACE": "TRCE", "RIDGE": "RDG", "HILL": "HL", "GROVE": "GRV",
            "MEADOW": "MDW", "MEADOWS": "MDWS", "COMMONS": "CMNS", "ROW": "ROW", "WALK": "WALK",
            "EXTENSION": "EXT", "PASS": "PASS", "BEND": "BND", "PARK": "PARK", "HEIGHTS": "HTS",
            "VIEW": "VW", "LANDING": "LNDG", "SPUR": "SPUR", "HOLLOW": "HOLW", "GLEN": "GLN",
            "BLUFF": "BLF", "OVAL": "OVAL", "PLAZA": "PLZ", "CREEK": "CRK", "MANOR": "MNR",
            "ISLE": "ISLE", "BYPASS": "BYP", "VALLEY": "VLY", "KNOLL": "KNL", "GREEN": "GRN",
            "CRESCENT": "CRES", "ESTATE": "EST", "ESTATES": "ESTS", "FALLS": "FLS", "HILLS": "HLS",
            "CENTER": "CTR", "VISTA": "VIS", "CREST": "CRST", "VILLAGE": "VLG", "SUMMIT": "SMT",
            "PASSAGE": "PSGE", "LAKE": "LK", "LAKES": "LKS", "GATEWAY": "GTWY", "CORNER": "COR",
            "STATION": "STA", "SPRINGS": "SPGS", "SPRING": "SPG", "MOUNTAIN": "MTN", "BROOK": "BRK",
            "BRANCH": "BR", "PINES": "PNES", "LODGE": "LDG", "JUNCTION": "JCT", "MILL": "ML",
            "FIELD": "FLD", "FIELDS": "FLDS", "HAVEN": "HVN", "FOREST": "FRST", "SHORES": "SHRS",
            "HARBOR": "HBR", "FORK": "FRK", "BRIDGE": "BRG", "GARDENS": "GDNS", "GARDEN": "GDN",
            "INLET": "INLT", "CURVE": "CURV", "SHORE": "SHR", "MOUNT": "MT", "FORD": "FRD",
            "CLIFF": "CLF", "CLIFFS": "CLFS", "CLUB": "CLB", "ORCHARD": "ORCH", "FERRY": "FRY",
            "CANYON": "CYN", "TURNPIKE": "TPKE", "RANCH": "RNCH", "CAUSEWAY": "CSWY",
            "ISLAND": "IS", "ROUTE": "RTE", "MEWS": "MEWS", "MALL": "MALL"}
SUFFIX_ABBREVIATIONS = set(SUFFIXES.values())
UNIT_WORDS = {"APT", "APARTMENT", "UNIT", "STE", "SUITE", "FL", "FLOOR", "RM", "ROOM", "BLDG", "LOT", "#"}


@dataclass(frozen=True)
class Street:
    number: int
    pre_dir: str
    name: str
    suffix: str
    post_dir: str


def _is_direction(word):
    return DIRECTIONS.get(word, word) in DIRECTIONS.values()


def _is_suffix(word):
    return SUFFIXES.get(word, word) in SUFFIX_ABBREVIATIONS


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
        # ...but not a word of the name: "Floor Alley", "School Lot Rd".
        if t in UNIT_WORDS and i > 0 and not (i == len(tokens) - 2 and _is_suffix(tokens[-1])):
            tokens = tokens[:i]
            break
    pre = post = suffix = ""
    # From the end inwards, so "7 North Ave" is North Avenue, not "Ave" with a direction.
    if len(tokens) > 1 and _is_direction(tokens[-1]):
        post, tokens = DIRECTIONS.get(tokens[-1], tokens[-1]), tokens[:-1]
    if len(tokens) > 1 and _is_suffix(tokens[-1]):
        suffix, tokens = SUFFIXES.get(tokens[-1], tokens[-1]), tokens[:-1]
    if len(tokens) > 1 and _is_direction(tokens[0]):
        pre, tokens = DIRECTIONS.get(tokens[0], tokens[0]), tokens[1:]
    if not tokens:
        return None
    return Street(int(number.group(1)), pre, " ".join(tokens), suffix, post)


def _exact(rec, street):
    return (rec["SUFFIX"], rec["PREDIR"], rec["POSTDIR"]) == (street.suffix, street.pre_dir, street.post_dir)


def _number(text):
    found = re.match(r"^\d+", text or "")
    return int(found.group(0)) if found else None


def _covers_number(rec, number):
    low, high = _number(rec["LOW"]), _number(rec["HIGH"])
    if low is None or high is None or not low <= number <= high:
        return False
    if low == high:         # one address: Nebraska's files mark some with the wrong odd/even flag
        return True
    parity = rec["ODDEVEN"]
    return not (parity == "O" and number % 2 == 0 or parity == "E" and number % 2 == 1)


def street_matches(rec, street):
    """Does a street-range record (as a dict from Addr_*.csv) cover this street address?"""
    if rec["STREET"] != street.name:
        return False
    for key, value in (("SUFFIX", street.suffix), ("PREDIR", street.pre_dir), ("POSTDIR", street.post_dir)):
        if rec[key] and value and rec[key] != value:
            return False
    return _covers_number(rec, street.number)


def _spelled_alike(*parts):
    """'W', 'RIDGE' and 'WEST', 'RDG' -> 'W RDG': every word abbreviated the same way."""
    words = (DIRECTIONS.get(w, w) for w in re.sub(r"[.,]", " ", " ".join(parts)).split())
    return " ".join(SUFFIXES.get(w, w) for w in words)


def street_matches_as_spelled(rec, street):
    """street_matches for a street the files split differently from how people write it:
    the suffix kept in the name ("BEAVER TRAIL"), one the parser doesn't know ("WAGGONER"
    + "RADL"), or a street named like a suffix ("W" + "RIDGE"). Compares the whole street."""
    return (_covers_number(rec, street.number)
            and _spelled_alike(rec["PREDIR"], rec["STREET"], rec["SUFFIX"], rec["POSTDIR"])
            == _spelled_alike(street.pre_dir, street.name, street.suffix, street.post_dir))


# ------------------------------------------------------------- derived files

ZIP5_COLUMNS = ["ZIP", "JURIS", "SHARE", "EFF_START", "EFF_END"]
ZIP4_COLUMNS = ["ZIP", "PLUS4_LOW", "PLUS4_HIGH", "JURIS", "EFF_START", "EFF_END"]
ADDR_COLUMNS = ["ZIP", "LOW", "HIGH", "ODDEVEN", "PREDIR", "STREET", "SUFFIX", "POSTDIR", "CITY",
                "JURIS", "EFF_START", "EFF_END"]
QUARTER_FILE = re.compile(r"^(Rates|Zip5|Zip4|Addr)_(\d{4})Q([1-4])\.csv(?:\.gz)?$")


def _dict_rows(path):
    """The rows of a derived file, read by column name (rec["JURIS"]). Each row is a tuple
    with its text shared (interned) across rows: a state like Arkansas has 850,000 rows,
    and dicts of separate strings would take several times the memory."""
    with open_text(path) as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            return
        row_type = _row_type(tuple(header))
        for row in reader:
            yield row_type(sys.intern(v) for v in row)


@lru_cache(maxsize=None)
def _row_type(columns):
    index = {name: i for i, name in enumerate(columns)}

    class Row(tuple):
        __slots__ = ()

        def __getitem__(self, key):
            return tuple.__getitem__(self, index[key] if isinstance(key, str) else key)

    return Row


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

    state: 'OH'; state_fips: '39'; county_names: {'049': 'Franklin County', ...};
    special_names: {code: name} for special districts, and city_names: {place code: name}
    for cities, when known.
    interstate: use the rate file's interstate rate (a seller shipping from another
    state); False for the intrastate rate. In most states they are the same.
    flat: the state has one rate everywhere and no local taxes (e.g. Indiana), so only
    its rate file is kept and every address gets the state rate; state_name names it.
    statewide: for a state whose rate file puts the whole rate in each county's rate and
    gives the state 0% (Nevada), the part of every county rate that is the statewide
    rate; it is shown as the state's layer and the rest as the county's. The total is
    the same either way.
    replaces_state: special district types whose tax is collected in place of the state's
    (South Dakota's Indian country, type 49: its 4.2% tribal tax is the whole state-level
    tax there, so the state's 4.2% is left out).
    """

    def __init__(self, state, state_fips, folder, county_names=None, special_names=None,
                 special_label="District", interstate=True, today=date.today, city_names=None,
                 flat=False, state_name="", single_article=None, statewide=None, replaces_state=()):
        self.state = state
        self.state_fips = state_fips
        self.folder = Path(folder)
        self._quarters = None
        self.county_names = county_names or {}
        self.special_names = special_names or {}
        self.city_names = city_names or {}
        self.special_label = special_label
        self.interstate = interstate
        self.today = today
        self.flat = flat
        self.state_name = state_name or state
        self.single_article = single_article      # SingleArticleCap, for Tennessee
        self.statewide = statewide
        self.replaces_state = set(replaces_state)

    @property
    def quarters(self):
        """The files, read on first use so a server that never taxes this state doesn't load them."""
        if self._quarters is None:
            self._quarters = load_quarters(self.folder)
        return self._quarters

    def has_files(self):
        return any(self.folder.glob("Rates_*.csv" if self.flat else "Zip5_*.csv*"))

    def files(self):
        """The quarter in effect today (the earliest one before any is in effect)."""
        return in_effect(self.quarters, self.today())

    @property
    def strict(self):
        """True once this state's files are present: its rates then come only from them."""
        return self.has_files()

    def find(self, address):
        """(Jurisdictions, source) for an address, or (None, '')."""
        files = self.files()
        if not files:
            return None, ""
        if self.flat:
            split_zip(address.zip_code)         # still a malformed ZIP is an error
            return Jurisdictions(True, ""), "sst-state"
        # Before the first quarter starts (a state added mid-quarter, when the SST site
        # only has next quarter's files) its areas are read as of its first day. Rates
        # still use today's date: the rate file carries each rate's history.
        day = max(self.today().strftime("%Y%m%d"), files.effective)
        zip5, plus4 = split_zip(address.zip_code)

        street = parse_street(address.line1) if address.line1 else None
        if street and zip5 in files.addr:
            rows = [rec for rec in files.addr[zip5] if _in_effect(rec, day)]
            matches = ([rec for rec in rows if street_matches(rec, street)]
                       or [rec for rec in rows if street_matches_as_spelled(rec, street)])
            found = {rec["JURIS"] for rec in matches}
            if len(found) > 1:
                # "GA Highway 112" matches both "GA HIGHWAY 112" and "GA HIGHWAY 112 S":
                # keep the ranges whose suffix and directions match the address exactly.
                found = {rec["JURIS"] for rec in matches if _exact(rec, street)} or found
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

    def rates_for(self, juris, day=None, food=False):
        """[(layer, rate, name), ...] for the jurisdictions on day: state, county, city, special.
        food: the reduced food/drug rates instead of the general ones."""
        files = self.files()
        day = day or self.today().strftime("%Y%m%d")

        def rate(jtype, code):
            return rate_on(files.rates, jtype, code, day, self.interstate, food)

        out = []
        in_place = any(jtype in self.replaces_state and rate(jtype, code) for jtype, code in juris.specials)
        if juris.state_applies and not in_place:
            state_rate = rate(STATE_TYPE, self.state_fips)
            if state_rate is None:
                raise LookupError(f"{self.state}: the rate file has no state rate for {day}")
            out.append(("state", state_rate, self.state))
        if juris.county and rate(COUNTY_TYPE, juris.county):
            out.append(("county", rate(COUNTY_TYPE, juris.county), self.county_name(juris.county)))
        if juris.place and rate(CITY_TYPE, juris.place):
            out.append(("city", rate(CITY_TYPE, juris.place), self.city_names.get(juris.place, f"City {juris.place}")))
        for jtype, code in juris.specials:
            found = rate(jtype, code) if jtype else self._special_rate(files.rates, code, day, food)
            if found:
                out.append(("special", found, self.special_names.get(code, f"{self.special_label} {code}")))
        return self._split_statewide(out)

    def _split_statewide(self, layers):
        """Show the statewide part of a county rate as the state's (see statewide)."""
        if not self.statewide:
            return layers
        rates = dict((layer, rate) for layer, rate, _ in layers)
        if rates.get("state") or rates.get("county", 0) < self.statewide:
            return layers
        others = [(layer, rate - self.statewide if layer == "county" else rate, name)
                  for layer, rate, name in layers if layer != "state"]
        return [("state", self.statewide, self.state)] + others

    def _special_rate(self, rates, code, day, food=False):
        """The boundary file may leave a district's type out: any non-state/county/city row with its code."""
        for t, fips in rates:
            if fips == code and t not in (STATE_TYPE, COUNTY_TYPE, CITY_TYPE):
                found = rate_on(rates, t, code, day, self.interstate, food)
                if found is not None:
                    return found
        return None

    def county_name(self, county):
        return self.county_names.get(county) or f"County {county}"

    def resolve(self, address):
        juris, source = self.find(address)
        if juris is None:
            return None
        general = self._row(address, juris, source, self.rates_for(juris))
        reduced = self._row(address, juris, source, self.rates_for(juris, food=True))
        return replace(general, reduced=reduced)

    def _row(self, address, juris, source, layers):
        totals = {"state": Decimal(0), "county": Decimal(0), "city": Decimal(0), "special": Decimal(0)}
        names = {}
        for layer, rate, name in layers:
            totals[layer] += rate
            names[layer] = f"{names[layer]} + {name}" if layer in names else name
        if juris.county:
            region = f"{self.county_name(juris.county)} ({juris.county})"
        elif juris.place:       # e.g. Tennessee, whose city rates are the whole local tax
            region = self.city_names.get(juris.place, f"City {juris.place}")
        else:
            region = self.state_name if self.flat else f"{self.state} (no county)"
        return RateRow(
            state=self.state,
            zip_code=split_zip(address.zip_code)[0],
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
