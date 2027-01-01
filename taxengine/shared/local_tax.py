"""A local tax set by place, in a state whose rate is otherwise the same everywhere:
Massachusetts towns' 0.75% meals excise, Pennsylvania's 1% in Allegheny County and 2% in
Philadelphia, the county and city taxes of Virginia, South Carolina, Florida, New York,
California, Arizona and New Mexico, and Hawaii's county surcharges.

The state's folder holds two files (the rates file's name is given to LocalTax):

    <rates>.csv     town,rate[,reduced][,effective][,jurisdiction]  the places that charge it
    zip_towns.csv   zip,towns                             the places each ZIP code reaches
                                                          into, largest first
                                                          ("01002,Amherst;Pelham;Shutesbury")

A place is a county subdivision (a city, town, borough or township) or a whole county,
named as the Census Bureau names it, optionally followed by ", <county>" where names repeat
across counties ("Elizabeth township, Allegheny County"). reduced is the place's rate for
the "reduced" categories (groceries), when it differs from rate; effective is the day the
rate starts (always, when left out), and a place may have a row for each change (Florida's
surtaxes start and end on set days); jurisdiction names who levies the tax when it is not
the place itself ("Allegheny County").

The place is the address's city when it names a place the ZIP reaches into (a ZIP can
cover several), else the place that covers most of the ZIP. A ZIP not in zip_towns.csv (a
PO box ZIP) uses the address's city if it names one place in the state. When no place is
found, the rate shared by every ZIP with the same first three digits is charged, or else
the highest rate, so the tax is never under-collected by guessing.
"""

import csv
import io
import re
import unicodedata
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from .county_names import county_names

CENSUS_ZIP_TOWNS = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_cousub20_natl.txt"
CENSUS_ZIP_PLACES = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_place20_natl.txt"
CENSUS_BLOCK_PLACES = "https://www2.census.gov/geo/docs/maps-data/data/baf2020/BlockAssign_ST{fips}_{state}.zip"


def _match_name(place):
    """How an address's city would name the place: "Elizabeth township, Allegheny County" -> "elizabeth",
    "Española" -> "espanola"."""
    name = unicodedata.normalize("NFKD", place.split(",")[0]).encode("ascii", "ignore").decode()
    return re.sub(r" (township|borough|city|town)$", "", name).strip().lower()


class LocalTax:
    """level: the invoice layer the tax goes on ("city" or "county"); label: its name on the
    invoice when the place isn't known."""

    def __init__(self, folder, source, rates="meals_tax.csv", level="city", label="local tax", today=date.today):
        folder = Path(folder)
        self.source = source            # where the rates file comes from
        self.level = level
        self.label = label
        self.today = today
        with open(folder / rates, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.rates = defaultdict(list)      # place -> [(effective, rate, reduced), ...] oldest first
        for r in sorted(rows, key=lambda r: r.get("effective") or ""):
            self.rates[r["town"].lower()].append((date.fromisoformat(r.get("effective") or "0001-01-01"),
                                                  Decimal(r["rate"]), Decimal(r.get("reduced") or r["rate"])))
        self.levied_by = {r["town"].lower(): r.get("jurisdiction") or r["town"] for r in rows}
        with open(folder / "zip_towns.csv", newline="", encoding="utf-8") as f:
            self.zip_towns = {r["zip"]: r["towns"].split(";") for r in csv.DictReader(f)}
        by_name = defaultdict(set)
        for towns in self.zip_towns.values():
            for t in towns:
                by_name[_match_name(t)].add(t)
        self.towns = {name: towns.pop() for name, towns in by_name.items() if len(towns) == 1}

    def town_for(self, zip5, city=""):
        """The place an address is in, or None when neither its ZIP nor its city says."""
        towns = self.zip_towns.get(zip5, [])
        city = _match_name(city or "")
        for town in towns:
            if _match_name(town) == city:
                return town
        if towns:
            return towns[0]
        return self.towns.get(city)

    def rate_for(self, town, zip5="", reduced=False):
        """The place's rate in effect today (its reduced rate with reduced=True): 0 where it
        has none. For an unknown place (None), the rate every ZIP sharing zip5's first three
        digits has, else the highest."""
        if town is not None:
            return self._rate(town, reduced)
        nearby = {self._rate(towns[0], reduced) for z, towns in self.zip_towns.items() if zip5 and z[:3] == zip5[:3]}
        if len(nearby) == 1:
            return nearby.pop()
        return max((self._rate(t, reduced) for t in self.rates), default=Decimal(0))

    def jurisdiction(self, town):
        """Who levies the tax at a place, for the invoice."""
        return self.levied_by.get(town.lower(), town) if town else self.label

    def _rate(self, town, reduced=False):
        today = self.today()
        started = [(rate, reduced_rate) for effective, rate, reduced_rate in self.rates.get(town.lower(), ())
                   if effective <= today]
        if not started:
            return Decimal(0)
        rate, reduced_rate = started[-1]
        return reduced_rate if reduced else rate


def census_zip_land(state_fips, places=False):
    """{ZIP: {(GEOID, NAMELSAD): land area}} for one state's county subdivisions, or with
    places=True its Census places (cities, towns and CDPs), from the Census Bureau's 2020
    ZCTA relationship files. A part that only shares water with the ZIP has land 0."""
    url, kind = (CENSUS_ZIP_PLACES, "PLACE") if places else (CENSUS_ZIP_TOWNS, "COUSUB")
    text = urllib.request.urlopen(url).read().decode("utf-8-sig")
    land = defaultdict(dict)
    for r in csv.DictReader(io.StringIO(text), delimiter="|"):
        geoid, name = r[f"GEOID_{kind}_20"], r[f"NAMELSAD_{kind}_20"]
        if geoid.startswith(state_fips) and r["GEOID_ZCTA5_20"] and name != "County subdivisions not defined":
            land[r["GEOID_ZCTA5_20"]][(geoid, name)] = int(r["AREALAND_PART"])
    return land


def largest_first(parts):
    """The names in {name: land area}, largest first, leaving out those with no land unless
    none has any (a ZIP that is all water)."""
    return [n for n, l in sorted(parts.items(), key=lambda p: (p[1], p[0]), reverse=True)
            if l or not any(parts.values())]


def census_zip_towns(state_fips, name=lambda namelsad, county_fips: namelsad):
    """{ZIP: [place, ...]} for one state, largest land area first, from the Census Bureau's
    2020 ZCTA to county subdivision file. name(NAMELSAD, county FIPS) gives each place's
    name; subdivisions given the same name are one place (a county, in Virginia)."""
    towns = {}
    for zip5, parts in sorted(census_zip_land(state_fips).items()):
        land = defaultdict(int)
        for (geoid, namelsad), area in parts.items():
            land[name(namelsad, geoid[2:5])] += area
        towns[zip5] = largest_first(land)
    return towns


def census_zip_cities(state_fips, city_name, county_of=None, town=lambda city, county: city):
    """{ZIP: [place, ...]}, largest land area first, where a place is a city or a county's
    unincorporated part: a city's part is its land in the ZIP (ZCTA to place file), a
    county's is its land in the ZIP (ZCTA to county subdivision file) less the land of its
    cities there. city_name(NAMELSAD) names a Census place as a city, or gives None for one
    that isn't a city (a CDP is unincorporated). county_of(city) is a city's county, by
    default the ZIP's county with the most land; town(city, county) names a city's part."""
    counties = county_names(state_fips)
    city_land = census_zip_land(state_fips, places=True)
    towns = {}
    for zip5, parts in sorted(census_zip_land(state_fips).items()):
        land = defaultdict(int)
        for (geoid, _), area in parts.items():
            land[counties[geoid[2:5]]] += area
        main_county = max(land, key=lambda c: (land[c], c))
        for (_, namelsad), area in city_land.get(zip5, {}).items():
            city = city_name(namelsad)
            if city is not None and area:
                county = county_of(city) if county_of else main_county
                land[town(city, county)] += area
                land[county] = max(land[county] - area, 0)
        towns[zip5] = largest_first(land)
    return towns


def census_place_counties(state_fips, state):
    """{Census place name: the county most of its blocks are in} for one state ("04", "AZ"),
    from the Census Bureau's 2020 block assignment file: for a city that reaches into two
    counties, the county its part of a ZIP most likely lies in."""
    names = {geoid: name for parts in census_zip_land(state_fips, places=True).values() for geoid, name in parts}
    raw = urllib.request.urlopen(CENSUS_BLOCK_PLACES.format(fips=state_fips, state=state)).read()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        text = z.read(f"BlockAssign_ST{state_fips}_{state}_INCPLACE_CDP.txt").decode("utf-8-sig")
    blocks = defaultdict(lambda: defaultdict(int))
    for r in csv.DictReader(io.StringIO(text), delimiter="|"):
        if r["PLACEFP"]:
            blocks[state_fips + r["PLACEFP"]][r["BLOCKID"][2:5]] += 1
    counties = county_names(state_fips)
    return {names[geoid]: counties[max(by_county, key=lambda c: (by_county[c], c))]
            for geoid, by_county in blocks.items() if geoid in names}


def census_zip_places(geoids):
    """{ZIP: [city, ...]} for the ZIP codes whose land reaches into the given cities, by
    Census place GEOID ("4549075": Myrtle Beach city), from the Census Bureau's 2020 ZCTA to
    place file. For a city tax set inside a county tax: the city follows the counties in
    zip_towns.csv, so an address gets it when its city names it."""
    out = defaultdict(list)
    for state_fips in sorted({g[:2] for g in geoids}):
        for zip5, parts in census_zip_land(state_fips, places=True).items():
            out[zip5] += [name for (geoid, name), area in parts.items() if geoid in geoids and area]
    return {z: cities for z, cities in out.items() if cities}
