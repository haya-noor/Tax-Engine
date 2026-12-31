"""California (CA): the 7.25% statewide base rate (Cal. Rev. & Tax. Code 6051, 7203.1)
plus the district taxes of each city or county, 0% to 3.5% more. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
RATES_SOURCE = "https://www.cdtfa.ca.gov/taxes-and-fees/sales-use-tax-rates.htm"
STATE_RATE = "0.0725"

SETUP = FlatState("CA", "California", STATE_RATE, HERE,
                  zip_prefixes=tuple(str(p) for p in range(900, 962)),
                  source="Cal. Rev. & Tax. Code 6051, 7203.1",
                  # Nevada and Oregon ZIPs that reach into California (Census ZCTAs)
                  extra_zips=("89010", "89019", "89060", "89061", "89439", "97635"),
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="special",
                                     label="California district tax"))
