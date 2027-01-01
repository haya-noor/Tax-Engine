"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.south_carolina.update_local_tax

zip_towns.csv: the counties each ZIP code reaches into, largest land area first, from the
Census Bureau's 2020 ZCTA to county subdivision file, then any city in CITY_TAXES the ZIP
reaches into (2020 ZCTA to place file).
local_tax.csv: every county's and those cities' local rate and unprepared food rate, from
COUNTY_TAXES and CITY_TAXES (__init__.py).
"""

from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_places, census_zip_towns
from ...shared.rate_files import write_csv
from . import CITY_TAXES, COUNTY_TAXES, HERE

COUNTIES = county_names("45")         # 45: South Carolina


def main():
    unknown = set(COUNTY_TAXES).symmetric_difference(name.removesuffix(" County") for name in COUNTIES.values())
    if unknown:
        raise SystemExit(f"COUNTY_TAXES does not match the Census counties: {sorted(unknown)}")
    towns = census_zip_towns("45", lambda name, county: COUNTIES[county])
    for zip5, cities in census_zip_places(set(CITY_TAXES)).items():
        towns[zip5] = towns.get(zip5, []) + cities
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in sorted(towns.items())))
    rates = [(f"{county} County", rate, food) for county, (_, rate, food) in COUNTY_TAXES.items()]
    for name, county, _, rate, food in CITY_TAXES.values():
        _, county_rate, county_food = COUNTY_TAXES[county]
        rates.append((name, Decimal(county_rate) + Decimal(rate), Decimal(county_food) + Decimal(food)))
    write_csv(HERE / "local_tax.csv", ["town", "rate", "reduced"], sorted(rates))
    print(f"{len(towns)} ZIP codes; {len(rates)} counties and cities")


if __name__ == "__main__":
    main()
