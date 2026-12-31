"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.california.update_local_tax

local_tax.csv: the district tax rate of every city and of each county's unincorporated
area (its combined rate less the 7.25% base rate), from each of the CDTFA's rate tables
on RATES_SOURCE (the current quarter's and, once published, the next's), with the day
each rate starts.
zip_towns.csv: the cities and unincorporated county areas each ZIP code reaches into,
largest land area first, from the Census Bureau's 2020 ZCTA files: a city's part is its
land in the ZIP (ZCTA to place), a county's is its land in the ZIP (ZCTA to county
subdivision) less the land of its cities there.
"""

import io
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_land, largest_first
from ...shared.rate_files import fetch, write_csv, xlsx_rows
from . import HERE, RATES_SOURCE, STATE_RATE

COUNTIES = county_names("06")       # 06: California
TABLE = re.compile(r'href="(/taxes-and-fees/SalesTaxRates(\d+)-(\d+)-(\d+)\.xlsx)"')
UNINCORPORATED = " Unincorporated Area"
# Census place names that differ from the name the CDTFA and addresses use; Mountain House
# became a city in 2024, after the 2020 Census.
CENSUS_NAMES = {"Angels city": "Angels Camp", "El Paso de Robles (Paso Robles) city": "Paso Robles",
                "San Buenaventura (Ventura) city": "Ventura", "Mountain House CDP": "Mountain House"}


def tables(page):
    """[(effective date, URL)] of the rate tables the CDTFA's page links to."""
    found = {(date(2000 + int(y), int(m), int(d)), "https://www.cdtfa.ca.gov" + path)
             for path, m, d, y in TABLE.findall(page)}
    if not found:
        raise SystemExit(f"No rate tables found on {RATES_SOURCE}")
    return sorted(found)


def rates(xlsx):
    """{place: (combined rate, county)}: "Adelanto" for a city, "Kern County" for a county's
    unincorporated area (the CDTFA's own row for it when the county has one)."""
    out = {}
    for row in xlsx_rows(io.BytesIO(xlsx)):
        if len(row) < 4 or row[3] not in ("City", "County") or not row[1]:
            continue
        name = row[0].removesuffix(UNINCORPORATED).removeprefix("City of ")     # "City of Industry"
        out[name] = (Decimal(row[1]).quantize(Decimal("0.00001")).normalize(), row[2])
    return out


def city_name(namelsad):
    """The CDTFA's name for a Census place, None for a CDP (unincorporated)."""
    if namelsad in CENSUS_NAMES:
        return CENSUS_NAMES[namelsad]
    for suffix in (" city", " town"):
        if namelsad.endswith(suffix):
            return namelsad.removesuffix(suffix)
    return None


def zip_towns(places):
    """{ZIP: [place, ...]}, largest land area first; places maps each city to its county."""
    city_land = census_zip_land("06", places=True)
    towns = {}
    for zip5, parts in sorted(census_zip_land("06").items()):
        land = defaultdict(int)
        for (geoid, _), area in parts.items():
            land[COUNTIES[geoid[2:5]]] += area
        for (_, namelsad), area in city_land.get(zip5, {}).items():
            city = city_name(namelsad)
            if city is not None and area:
                land[city] += area
                county = f"{places[city]} County"
                land[county] = max(land[county] - area, 0)
        towns[zip5] = largest_first(land)
    return towns


def main():
    page = fetch(RATES_SOURCE).decode("utf-8", "replace")
    by_table = [(effective, rates(fetch(url))) for effective, url in tables(page)]
    latest = by_table[-1][1]
    counties = {name for name in latest if name.endswith(" County")}
    if counties != set(COUNTIES.values()):
        raise SystemExit(f"The CDTFA's counties do not match the Census's: {sorted(counties ^ set(COUNTIES.values()))}")
    places = {name: county for name, (_, county) in latest.items() if name not in counties}
    towns = zip_towns(places)
    found = {t for ts in towns.values() for t in ts} - counties
    if found != set(places):
        raise SystemExit(f"Cities not matched between the CDTFA and the Census: {sorted(found ^ set(places))}")
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in sorted(towns.items())))
    base = Decimal(STATE_RATE)
    rows, last = [], {}
    for effective, table in by_table:      # a row where a place's rate starts or changes
        for name, (rate, _) in table.items():
            if last.get(name) != rate:
                rows.append((name, (rate - base).normalize(), effective, f"{name} district taxes"))
                last[name] = rate
    write_csv(HERE / "local_tax.csv", ["town", "rate", "effective", "jurisdiction"], sorted(rows))
    print(f"{len(towns)} ZIP codes; {len(latest)} cities and counties; "
          f"tables from {', '.join(str(e) for e, _ in by_table)}")


if __name__ == "__main__":
    main()
