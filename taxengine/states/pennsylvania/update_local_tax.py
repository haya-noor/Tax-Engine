"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.pennsylvania.update_local_tax

zip_towns.csv: the cities, boroughs and townships each ZIP code reaches into, largest land
area first, from the Census Bureau's 2020 ZCTA to county subdivision file. Names repeat
across counties, so each carries its county ("Elizabeth township, Allegheny County").
local_tax.csv: every one of those places in a county with a local sales tax
(COUNTY_RATES in __init__.py, set by the Department of Revenue).
"""

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_towns
from ...shared.rate_files import write_csv
from . import COUNTY_RATES, HERE

COUNTIES = county_names("42")       # 42: Pennsylvania


def main():
    towns = census_zip_towns("42", lambda name, county: (f"{name}, {COUNTIES[county]}", county))
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"],
              ((z, ";".join(name for name, _ in places)) for z, places in towns.items()))
    taxed = sorted({(name, county) for places in towns.values() for name, county in places if county in COUNTY_RATES})
    write_csv(HERE / "local_tax.csv", ["town", "rate", "effective", "jurisdiction"],
              ((name, *COUNTY_RATES[county], COUNTIES[county]) for name, county in taxed))
    print(f"{len(towns)} ZIP codes; {len(taxed)} places with a local sales tax")


if __name__ == "__main__":
    main()
