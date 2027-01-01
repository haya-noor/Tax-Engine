"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.arizona.update_local_tax

local_tax.csv: the county and city tax on remote retail sales of every city ("Phoenix,
Maricopa County") and of each county's unincorporated area ("Maricopa County"): the
county's rate less the state's 5.6%, plus the city's; reduced is the city's rate on food
for home consumption (0 where the city doesn't tax food), from the newest of the
Department of Revenue's monthly rate tables on RATES_SOURCE (business codes 605 and 606),
with a row for each change the table shows ahead.
zip_towns.csv: the cities and unincorporated county areas each ZIP code reaches into,
largest land area first, from the Census Bureau's 2020 ZCTA files; a city's part of a ZIP
counts as being in the county most of the city is in (2020 block assignment file).
"""

import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_place_counties, census_zip_cities
from ...shared.rate_files import fetch, write_csv
from . import HERE, RATES_SOURCE, STATE_RATE

COUNTIES = {name.removesuffix(" County").upper(): name for name in county_names("04").values()}   # 04: Arizona
TABLE = re.compile(r'href="(https://azdor\.gov/sites/default/files/document/TPT_RATETABLE_ALL_(\d\d)(\d\d)(\d{4})\.csv)"')
REMOTE, REMOTE_FOOD = "605", "606"     # marketplace facilitated or remote retail sales (of food for home consumption)
# Regions in the table that are not a city's or a county's own area: districts charging
# their city's rates, and Pima County's unincorporated area, which has no remote retail rate
NOT_PLACES = {"SPECIAL TAX DISTRICT PHOENIX", "SPECIAL TAXING DISTRICT QUEEN CREEK",
              "UNINCORPORATED AREAS OF PIMA COUNTY"}
# Census place names that differ from the table's; San Tan Valley became a town in 2024,
# after the 2020 Census.
CENSUS_NAMES = {"St. Johns city": "ST JOHNS", "San Tan Valley CDP": "SAN TAN VALLEY"}


def latest_table(page):
    """(day, URL) of the newest rate table the page links to."""
    found = [(date(int(y), int(m), int(d)), url) for url, m, d, y in TABLE.findall(page)]
    if not found:
        raise SystemExit(f"No rate tables found on {RATES_SOURCE}")
    return max(found)


def rate_rows(text):
    """{(kind, region name, business code): [(start, end, rate), ...]} for codes 605 and 606
    of the cities (kind "city": two-letter region codes) and counties (kind "county"; a city
    can share its county's name, as Yuma does)."""
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        code, name = r["RegionCode"], r["RegionName"].strip()
        if r["BusinessCode"] not in (REMOTE, REMOTE_FOOD) or name in NOT_PLACES:
            continue
        kind = "city" if len(code) == 2 else "county" if name in COUNTIES else None
        if kind:
            start, end = (datetime.strptime(r[k].split()[0], "%m/%d/%Y").date() for k in ("RateStartDate", "RateEndDate"))
            out.setdefault((kind, name, r["BusinessCode"]), []).append((start, end, Decimal(r["TaxRate"]) / 100))
    return out


def rate_on(rows, key, day):
    """The rate in effect on day, 0 where there is none."""
    return next((rate for start, end, rate in rows.get(key, ()) if start <= day <= end), Decimal(0))


def city_name(namelsad):
    """The table's name for a Census place ("PHOENIX"), None for a CDP (unincorporated)."""
    if namelsad in CENSUS_NAMES:
        return CENSUS_NAMES[namelsad]
    m = re.fullmatch(r"(.+) (city|town)", namelsad)
    return m.group(1).upper() if m else None


def local_rates(rows, towns, table_day):
    """local_tax.csv rows: each place's local rate and food rate on the table's day, and
    again on each later day the table shows a change."""
    days = sorted({table_day} | {start for rs in rows.values() for start, _, _ in rs if start > table_day})
    state = Decimal(STATE_RATE)
    out, last = [], {}
    for day in days:
        for town in towns:
            city, _, county = town.rpartition(", ")
            county_rate = rate_on(rows, ("county", county.removesuffix(" County").upper(), REMOTE), day) - state
            rate = county_rate + (rate_on(rows, ("city", city, REMOTE), day) if city else 0)
            food = rate_on(rows, ("city", city, REMOTE_FOOD), day) if city else Decimal(0)
            if last.get(town) != (rate, food):
                last[town] = (rate, food)
                out.append((title(town), rate.normalize(), food.normalize(), "" if day == table_day else day,
                            f"{city.title()} and {county}" if city else county))
    return sorted(out)


def title(name):
    """"BULLHEAD CITY, Mohave County" -> "Bullhead City, Mohave County"."""
    city, sep, county = name.rpartition(", ")
    return f"{city.title()}{sep}{county}" if sep else name


def main():
    table_day, url = latest_table(fetch(RATES_SOURCE).decode("utf-8", "replace"))
    rows = rate_rows(fetch(url).decode("utf-8-sig"))
    cities = {name for kind, name, code in rows if kind == "city" and code == REMOTE}
    missing = set(COUNTIES) - {name for kind, name, _ in rows if kind == "county"}
    if missing:
        raise SystemExit(f"Counties missing from the rate table: {sorted(missing)}")
    home = {city_name(place): county for place, county in census_place_counties("04", "AZ").items()}
    towns = census_zip_cities("04", city_name, county_of=home.get, town=lambda city, county: f"{city}, {county}")
    found = {t.rpartition(", ")[0] for ts in towns.values() for t in ts} - {""}
    if found != cities:
        raise SystemExit(f"Cities not matched between the rate table and the Census: {sorted(found ^ cities)}")
    places = sorted({t for ts in towns.values() for t in ts})
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(title(t) for t in ts)) for z, ts in sorted(towns.items())))
    write_csv(HERE / "local_tax.csv", ["town", "rate", "reduced", "effective", "jurisdiction"],
              local_rates(rows, places, table_day))
    print(f"{len(towns)} ZIP codes; {len(places)} cities and counties; rate table of {table_day}")


if __name__ == "__main__":
    main()
