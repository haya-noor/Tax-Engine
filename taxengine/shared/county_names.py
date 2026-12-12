"""County names by state and county FIPS code, for readable invoices ("Franklin County"
instead of "County 049").

county_names.csv has one row per county in every state: STATEFP, COUNTYFP, NAME, from the
U.S. Census Bureau's 2020 list of counties (https://www.census.gov/library/reference/code-lists/ansi.html,
as packaged by the addfips project, https://pypi.org/project/addfips/). A county missing
from it falls back to its number.
"""

import csv
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).resolve().parent / "county_names.csv"


@lru_cache(maxsize=None)
def _all():
    out = {}
    if FILE.exists():
        with open(FILE, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                out.setdefault(rec["STATEFP"].zfill(2), {})[rec["COUNTYFP"].zfill(3)] = rec["NAME"]
    return out


def county_names(state_fips):
    """{'049': 'Franklin County', ...} for a state's FIPS number, e.g. '39'."""
    return dict(_all().get(str(state_fips).zfill(2), {}))
