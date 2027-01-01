"""New Mexico (NM): the 4.875% state gross receipts tax (NMSA 7-9-4) plus each county's and
city's local option taxes, charged where the goods are delivered (destination sourcing,
7-1-14). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
STATE_RATE = "0.04875"
# The Taxation and Revenue Department's rate schedules, behind the file list on
# https://www.tax.newmexico.gov/all-nm-taxes/gross-receipts-tax-rates/
RATES_SOURCE = "https://www.tax.newmexico.gov/all-nm-taxes/gross-receipts-tax-rates/"

SETUP = FlatState("NM", "New Mexico", STATE_RATE, HERE, zip_prefixes=tuple(str(p) for p in range(870, 885)),
                  source="NMSA 7-9-4",
                  # Texas, Colorado and Arizona ZIPs that reach into New Mexico (Census ZCTAs)
                  extra_zips=("79835", "79837", "79922", "81120", "81137", "86504", "86514", "86515"),
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="city",
                                     label="New Mexico local gross receipts tax"))
