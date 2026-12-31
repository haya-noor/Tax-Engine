"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.virginia.update_local_tax

zip_towns.csv: the counties and independent cities each ZIP code reaches into, largest land
area first, from the Census Bureau's 2020 ZCTA to county subdivision file.
local_tax.csv: every county and city with its local rate, LOCAL_RATE plus its ADDITIONAL
taxes (__init__.py), and its grocery rate, LOCAL_RATE alone (58.1-611.1).
"""

from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_towns
from ...shared.rate_files import write_csv
from . import ADDITIONAL, HERE, LOCAL_RATE

LOCALITIES = county_names("51")         # 51: Virginia


def main():
    unknown = {name for _, _, names in ADDITIONAL.values() for name in names} - set(LOCALITIES.values())
    if unknown:
        raise SystemExit(f"not Census names of Virginia localities: {sorted(unknown)}")
    towns = census_zip_towns("51", lambda name, county: LOCALITIES[county])
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in towns.items()))
    rates = {name: Decimal(LOCAL_RATE) + sum((Decimal(r) for r, _, names in ADDITIONAL.values() if name in names),
                                             Decimal(0))
             for name in {t for places in towns.values() for t in places}}
    write_csv(HERE / "local_tax.csv", ["town", "rate", "reduced"],
              ((town, rate, LOCAL_RATE) for town, rate in sorted(rates.items())))
    print(f"{len(towns)} ZIP codes; {len(rates)} counties and cities")


if __name__ == "__main__":
    main()
