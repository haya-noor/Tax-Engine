"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.hawaii.update_local_tax

zip_towns.csv: the counties each ZIP code reaches into, largest land area first, from the
Census Bureau's 2020 ZCTA to county subdivision file.
local_tax.csv: each county's surcharge over the state's pass-on rate, with the day each
rate starts, from COUNTY_SURCHARGES (__init__.py).
"""

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_towns
from ...shared.rate_files import write_csv
from . import COUNTY_SURCHARGES, HERE

COUNTIES = county_names("15")         # 15: Hawaii


def main():
    unknown = set(COUNTY_SURCHARGES).symmetric_difference(n.removesuffix(" County") for n in COUNTIES.values())
    if unknown:
        raise SystemExit(f"COUNTY_SURCHARGES does not match the Census counties: {sorted(unknown)}")
    towns = census_zip_towns("15", lambda name, county: COUNTIES[county])
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in sorted(towns.items())))
    rates = [(f"{county} County", rate, day) for county, changes in COUNTY_SURCHARGES.items() for day, rate in changes]
    write_csv(HERE / "local_tax.csv", ["town", "rate", "effective"], sorted(rates, key=lambda r: (r[0], r[2])))
    print(f"{len(towns)} ZIP codes; {len(COUNTY_SURCHARGES)} counties")


if __name__ == "__main__":
    main()
