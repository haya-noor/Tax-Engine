"""Pennsylvania (PA): 6% everywhere (72 P.S. 7202), plus a local sales tax of 1% in
Allegheny County and 2% in Philadelphia on deliveries there (destination sourcing from
January 1, 2026, Act 21 of 2026). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
LOCAL_TAX_SOURCE = ("https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/"
                    "sales-use-and-hotel-occupancy-tax/local-sales-tax.html")

# County FIPS -> (local rate, the day it applies to deliveries from outside the county).
COUNTY_RATES = {"003": ("0.01", "2026-01-01"),      # Allegheny County
                "101": ("0.02", "2026-01-01")}      # Philadelphia (city and county)

SETUP = FlatState("PA", "Pennsylvania", "0.06", HERE,
                  zip_prefixes=("15", "16", "17", "18", "190", "191", "192", "193", "194", "195", "196"),
                  source="72 P.S. 7202",
                  local_tax=LocalTax(HERE, LOCAL_TAX_SOURCE, rates="local_tax.csv", level="county",
                                     label="local sales tax"))
