"""Rebuild local_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.florida.update_local_tax

zip_towns.csv: the counties each ZIP code reaches into, largest land area first, from the
Census Bureau's 2020 ZCTA to county subdivision file.
local_tax.csv: each county's total surtax from SINCE on, with a row for each day it
changes, from COUNTY_SURTAXES (__init__.py).
"""

from datetime import date, timedelta
from decimal import Decimal

from ...shared.county_names import county_names
from ...shared.local_tax import census_zip_towns
from ...shared.rate_files import write_csv
from . import COUNTY_SURTAXES, HERE

COUNTIES = county_names("12")         # 12: Florida
SINCE = date(2026, 1, 1)              # older changes are left out


def total_on(surtaxes, day):
    return sum((Decimal(rate) for rate, first, last in surtaxes
                if date.fromisoformat(first) <= day and (last is None or day <= date.fromisoformat(last))),
               Decimal(0))


def changes(surtaxes):
    """(effective, total) rows: the total on SINCE (effective left out), then each change."""
    days = sorted({date.fromisoformat(first) for _, first, _ in surtaxes} |
                  {date.fromisoformat(last) + timedelta(days=1) for _, _, last in surtaxes if last})
    rows = [("", total_on(surtaxes, SINCE))]
    for day in (d for d in days if d > SINCE):
        if total_on(surtaxes, day) != rows[-1][1]:
            rows.append((day.isoformat(), total_on(surtaxes, day)))
    return [(day, f"{rate.normalize():f}") for day, rate in rows]


def main():
    unknown = set(COUNTY_SURTAXES).symmetric_difference(name.removesuffix(" County") for name in COUNTIES.values())
    if unknown:
        raise SystemExit(f"COUNTY_SURTAXES does not match the Census counties: {sorted(unknown)}")
    towns = census_zip_towns("12", lambda name, county: COUNTIES[county])
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in towns.items()))
    rows = [(f"{county} County", rate, effective) for county, surtaxes in sorted(COUNTY_SURTAXES.items())
            for effective, rate in changes(surtaxes)]
    write_csv(HERE / "local_tax.csv", ["town", "rate", "effective"], rows)
    print(f"{len(towns)} ZIP codes; {len(rows)} county rates")


if __name__ == "__main__":
    main()
