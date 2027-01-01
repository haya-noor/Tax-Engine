"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.new_york.update_local_tax

zip_towns.csv: the counties, New York City and the cities in CITY_RATES that each ZIP
code reaches into, largest land area first, from the Census Bureau's 2020 ZCTA to county
subdivision file (New York's cities are county subdivisions).
local_tax.csv: each one's local rate (its combined rate less the state's 4%), its rate on
clothing under $110 an item, and the jurisdiction with its reporting code, from
COUNTY_RATES and CITY_RATES (__init__.py).
"""

from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_towns
from ...shared.rate_files import write_csv
from . import CITY_RATES, COUNTY_RATES, HERE, NEW_YORK_CITY

COUNTIES = {fips: name.removesuffix(" County") for fips, name in county_names("36").items()}   # 36: New York
STATE_RATE = Decimal("0.04")


def place(namelsad, county):
    """The taxing place of a county subdivision: its city when the city has a rate of its own."""
    if county in NEW_YORK_CITY:
        return "New York City"
    city = namelsad.removesuffix(" city")
    if namelsad.endswith(" city") and CITY_RATES.get(city, ("",))[0] == COUNTIES[county]:
        return f"{city} city"
    return f"{COUNTIES[county]} County"


def main():
    counties = {COUNTIES[f] for f in COUNTIES if f not in NEW_YORK_CITY} | {"New York City"}
    if counties != set(COUNTY_RATES):
        raise SystemExit(f"COUNTY_RATES does not match the Census counties: {sorted(counties ^ set(COUNTY_RATES))}")
    towns = census_zip_towns("36", place)
    found = {t.removesuffix(" city") for ts in towns.values() for t in ts if t.endswith(" city")}
    if found != set(CITY_RATES):
        raise SystemExit(f"Cities in CITY_RATES not found in the Census file: {sorted(set(CITY_RATES) - found)}")
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in sorted(towns.items())))
    rates = [(name if name == "New York City" else f"{name} County", rate, clothing, code)
             for name, (rate, clothing, code) in COUNTY_RATES.items()]
    rates += [(f"{city} city", rate, clothing, code) for city, (_county, rate, clothing, code) in CITY_RATES.items()]
    write_csv(HERE / "local_tax.csv", ["town", "rate", "reduced", "jurisdiction"],
              sorted((town, Decimal(rate) - STATE_RATE, clothing, f"{town} (reporting code {code})")
                     for town, rate, clothing, code in rates))
    print(f"{len(towns)} ZIP codes; {len(rates)} counties and cities")


if __name__ == "__main__":
    main()
