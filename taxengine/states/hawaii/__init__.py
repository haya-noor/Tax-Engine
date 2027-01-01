"""Hawaii (HI): the 4% general excise tax (HRS 237-13) plus each county's 0.5% surcharge
(HRS 237-8.6), charged at the highest rates the Department of Taxation lets a business
visibly pass on to its customers. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
RATES_SOURCE = "https://tax.hawaii.gov/geninfo/countysurcharge/"

# The tax is on the business's gross receipts, the tax it passes on included, so passing on
# 4% would leave it short; the most it may pass on is 4% / 96% = 4.166% (Tax Facts 37-1).
PASS_ON_RATE = "0.04166"

# Each county's surcharge as the most it adds to the pass-on rate (4.5% / 95.5% = 4.712%
# in all, 0.546% over the state's 4.166%): (effective, rate) pairs. Every surcharge ends
# on December 31, 2030. Kalawao County has none.
COUNTY_SURCHARGES = {
    "Honolulu": (("2007-01-01", "0.00546"), ("2031-01-01", "0")),
    "Hawaii": (("2020-01-01", "0.00546"), ("2031-01-01", "0")),
    "Kauai": (("2019-01-01", "0.00546"), ("2031-01-01", "0")),
    "Maui": (("2024-01-01", "0.00546"), ("2031-01-01", "0")),
    "Kalawao": (("2007-01-01", "0"),),
}

SETUP = FlatState("HI", "Hawaii", PASS_ON_RATE, HERE, zip_prefixes=("967", "968"),
                  source="HRS 237-13; Tax Facts 37-1 (maximum pass-on rate)",
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="county",
                                     label="Hawaii county surcharge"))
