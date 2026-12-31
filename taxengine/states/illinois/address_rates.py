"""Illinois rates by street address, from the files update_rates.py makes from the
Illinois Department of Revenue's address rate file (see README.md).

An address gets the rates of its street, or of its run of house numbers on one side of
the street, when streets.csv.gz lists it; otherwise the rates most addresses in its ZIP
and city have (every street left out of streets.csv.gz has them), then those of its
city's largest ZIP, then of its ZIP's largest city.
"""

import csv
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from ...shared.rate_files import open_text
from ...shared.sst_files import parse_street
from ...shared.tax_calculator import RateRow, split_zip

STATE_RATE = Decimal("0.0625")      # 35 ILCS 120/2-10: general merchandise
STATE_DRUG_RATE = Decimal("0.01")   # qualifying drugs and medical appliances
STATE_GROCERY_RATE = Decimal(0)     # groceries since January 1, 2026 (Public Act 103-0781)


def street_name(street):
    """A parsed street as the Department writes it: 'S ARROWOOD CT'."""
    return " ".join(part for part in (street.pre_dir, street.name, street.suffix, street.post_dir) if part)


class AddressRates:
    """The three files, read on first use."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self._loaded = False

    def ready(self):
        return (self.folder / "locations.csv").exists()

    def _load(self):
        if self._loaded:
            return
        with open(self.folder / "locations.csv", newline="", encoding="utf-8") as f:
            self.locations = {r["location"]: r for r in csv.DictReader(f)}
        self.by_place, self.by_city, self.by_zip = {}, defaultdict(list), defaultdict(list)
        with open(self.folder / "zip_cities.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.by_place[(r["zip"], r["city"])] = r["location"]
                self.by_city[r["city"]].append((int(r["addresses"]), r["location"]))
                self.by_zip[r["zip"]].append((int(r["addresses"]), r["location"]))
        # (zip, street) -> [(low, high, odd, city, location), ...]: 600,000 rows, kept as
        # tuples of shared strings so they take little memory
        self.streets = defaultdict(list)
        shared = {}
        with open_text(self.folder / "streets.csv.gz") as f:
            rows = csv.reader(f)
            next(rows)
            for zip5, street, low, high, parity, city, location in rows:
                key = (shared.setdefault(zip5, zip5), street)
                self.streets[key].append((int(low) if low else None, int(high) if high else None, parity == "O",
                                          shared.setdefault(city, city), shared.setdefault(location, location)))
        self._loaded = True

    def location_for(self, address):
        """(location, how it was found) for an address, or (None, '') for a ZIP and city not in the files."""
        self._load()
        zip5 = split_zip(address.zip_code)[0]
        city = (address.city or "").strip().upper()
        street = parse_street(address.line1) if address.line1 else None
        if street:
            rows = [r for r in self.streets.get((zip5, street_name(street)), ()) if _covers(r, street.number)]
            if (zip5, city) in self.by_place:
                # The file lists each address under every city name the post office accepts
                # for it; a name whose rows are left out has the usual rates of its ZIP and city.
                rows = [r for r in rows if r[3] == city]
            if rows:
                return rows[0][4], "il-street"
        if (zip5, city) in self.by_place:
            return self.by_place[(zip5, city)], "il-zip-city"
        for found, source in ((self.by_city.get(city), "il-city"), (self.by_zip.get(zip5), "il-zip")):
            if found:
                return max(found)[1], source
        return None, ""

    def _rates(self, location):
        r = self.locations[location]
        return Decimal(r["rate"]), Decimal(r["drugs"]), Decimal(r["groceries"])

    def row(self, address):
        """The RateRow for an address (groceries as its reduced rate, drugs as its drugs
        rate), or None."""
        location, source = self.location_for(address)
        if location is None:
            return None
        loc = self.locations[location]
        rate, drugs, groceries = self._rates(location)
        general = RateRow(
            state="IL",
            zip_code=split_zip(address.zip_code)[0],
            region=f"{loc['name']}, Illinois",
            combined=rate,
            state_rate=STATE_RATE,
            county_rate=Decimal(0),
            city_rate=Decimal(0),
            special_rate=rate - STATE_RATE,
            source=source,
            version=f"il-idor-{loc['effective'].replace('-', '')}",
            layered=True,
            jurisdictions=(("state", "Illinois"), ("special", f"{loc['name']} local taxes")),
        )

        def kind(total, state_part):
            return replace(general, combined=total, state_rate=state_part, special_rate=total - state_part)

        return replace(general, reduced=kind(groceries, STATE_GROCERY_RATE), drugs=kind(drugs, STATE_DRUG_RATE))


def _covers(row, number):
    low, high, odd = row[:3]
    return low is None or low <= number <= high and number % 2 == odd


class IllinoisResolver:
    strict = True       # Illinois's rates come only from the Department's file

    def __init__(self, rates):
        self.rates = rates

    def resolve(self, address):
        if not split_zip(address.zip_code)[0].startswith(ZIP_PREFIXES):
            return None
        return self.rates.row(address)


# USPS gives Illinois ZIP codes 600 to 629.
ZIP_PREFIXES = tuple(str(p) for p in range(600, 630))
