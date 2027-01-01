"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.new_mexico.update_local_tax

local_tax.csv: the local gross receipts tax of every city ("Albuquerque, Bernalillo
County") and of each county's area outside its cities ("Bernalillo County"): the rate in
the Taxation and Revenue Department's current rate schedule less the state's 4.875%, from
the day the schedule starts. The schedule runs July 1 to June 30.
zip_towns.csv: the cities and county areas each ZIP code reaches into, largest land area
first, from the Census Bureau's 2020 ZCTA files; a city's part of a ZIP counts as being in
the county most of the city is in (2020 block assignment file), so the few cities that
reach into two counties (Rio Rancho, Edgewood, Española, Mosquero) have that county's rate.

The schedule also lists tribal lands, tax increment districts, airports and industrial
parks, which no ZIP code outlines; an address there gets its city's or county's rate.
"""

import io
import json
import re
import unicodedata
import urllib.parse
from datetime import datetime
from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_place_counties, census_zip_cities
from ...shared.rate_files import fetch, write_csv, xlsx_rows
from . import HERE, STATE_RATE

COUNTIES = county_names("35")         # 35: New Mexico
# The schedules' file list (the search the rate schedule page runs) and where its files are served
SEARCH = ("https://rf-sb-prod.rtsclients.com/SearchFiles?folderGUID=dd990096-e105-4bcf-a30e-4446794ed886"
          "&widgetId=1a68c96f-e5aa-4679-8026-1e9ce17cbdd6&accountGUID=34821a9573ca43e7b06dfad20f5183fd"
          "&searchText=Rate%20Schedule")
FILES = "https://realfile.tax.newmexico.gov/"
# A county that is one city: its area is named as the city, the way addresses name it
CITY_COUNTIES = {"Los Alamos County": "Los Alamos"}
CURRENT = "/Gross Receipts Tax Rate Schedules/Current Year Gross Receipts Tax Rate Schedules"
# Rows that are not a city or a county's remaining area
NOT_PLACES = re.compile(r"Pueblo|Nation|Grant\b|School|Remainder|TIF|TIDD?\b|TID |Airport|Industrial|Water|"
                        r"Fairgrounds|Bonito Lake|Landd|Canyon|Petroglyphs|Santolina|Mesa Del Sol|Winrock")


def plain(name):
    """"Española" -> "ESPANOLA"; "Santa Fe (city)" -> "SANTA FE"; "Village of Tijeras" -> "TIJERAS"."""
    name = re.sub(r"\s*\([^)]*\)|\*|^Village of ", "", name).strip()
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()


def county_of(header):
    """"DONA ANA" -> "Doña Ana County"."""
    return next(c for c in COUNTIES.values() if plain(c.removesuffix(" County")) == plain(header))


def current_schedule():
    """The URL of the current year's rate schedule spreadsheet."""
    found = [f["name"] for f in json.loads(fetch(SEARCH))
             if f.get("type") == "xlsx" and f"Path: {CURRENT}\n" in f.get("tooltip", "")]
    if len(found) != 1:
        raise SystemExit(f"Expected one current rate schedule, found {found}")
    return FILES + urllib.parse.quote(found[0])


def schedule_rates(rows):
    """(first day, {(county, city or ""): combined rate}) from the schedule's rows."""
    start, county, rates = None, None, {}
    for row in rows:
        row = (row + ["", "", "", ""])[:4]
        name, code, rate = row[1].strip(), row[2].strip(), row[3].strip()
        m = re.search(r"Effective (\w+ \d+), ?(\d{4})", name)
        if m:
            start = datetime.strptime(f"{m.group(1)} {m.group(2)}", "%B %d %Y").date()
        elif code == "Location Code":
            county = county_of(name)
        elif county and re.fullmatch(r"\d\d-\d\d\d", code):
            key = (county, "" if name.startswith(("Remainder of County", "City and County")) else plain(name))
            if key[1] == "" or not NOT_PLACES.search(name):
                rates[key] = Decimal(rate).quantize(Decimal("0.000001"))
    if start is None or len(COUNTIES) != len({c for c, _ in rates}):
        raise SystemExit("The rate schedule's layout has changed")
    return start, rates


def city_name(namelsad):
    """The schedule's name for a Census place ("ALBUQUERQUE"), None for a CDP (unincorporated)."""
    m = re.fullmatch(r"(.+) (city|town|village)", namelsad)
    return plain(m.group(1)) if m else None


def main():
    start, rates = schedule_rates(xlsx_rows(io.BytesIO(fetch(current_schedule()))))
    counties = census_place_counties("35", "NM")
    home = {city_name(place): county for place, county in counties.items()}
    shown = {city_name(place): re.sub(r" (city|town|village)$", "", place) for place in counties}   # "Española"
    towns = census_zip_cities("35", city_name, county_of=home.get, town=lambda city, county: f"{shown[city]}, {county}")
    towns = {z: [f"{CITY_COUNTIES[t]}, {t}" if t in CITY_COUNTIES else t for t in ts] for z, ts in towns.items()}
    places = sorted({t for ts in towns.values() for t in ts})
    key = {}                                # place -> (county, the schedule's city or "")
    for t in places:
        city, _, county = t.rpartition(", ")
        key[t] = (county, "" if county in CITY_COUNTIES else plain(city))
    unmatched = (set(key.values()) - set(rates)) | ({city for _, city in rates} - {city for _, city in key.values()})
    if unmatched:
        raise SystemExit(f"Cities not matched between the rate schedule and the Census: {sorted(unmatched)}")
    state = Decimal(STATE_RATE)
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(ts)) for z, ts in sorted(towns.items())))
    write_csv(HERE / "local_tax.csv", ["town", "rate", "effective", "jurisdiction"],
              ((t, (rates[key[t]] - state).normalize(), start, key[t][0] if not key[t][1] else t.replace(", ", " and "))
               for t in places))
    print(f"{len(towns)} ZIP codes; {len(places)} cities and counties; rate schedule from {start}")


if __name__ == "__main__":
    main()
