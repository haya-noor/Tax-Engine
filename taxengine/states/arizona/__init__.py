"""Arizona (AZ): the 5.6% state transaction privilege tax (A.R.S. 42-5010) plus each
county's and city's tax on remote retail sales, 0.0% to 5.6% more. Food for home
consumption pays only the city's food rate, where the city has one. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
RATES_SOURCE = "https://azdor.gov/business/transaction-privilege-tax/tax-rate-table"
STATE_RATE = "0.056"

SETUP = FlatState("AZ", "Arizona", STATE_RATE, HERE, zip_prefixes=("85", "86"), source="A.R.S. 42-5010",
                  extra_zips=("84531", "84536", "87328"),     # Utah and New Mexico ZIPs that reach in
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="special",
                                     label="Arizona county and city tax"),
                  reduced_rate="0")     # food for home consumption: no state or county tax (42-5061(A)(15))
