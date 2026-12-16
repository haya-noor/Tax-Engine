"""Nevada (NV): product rules and rates by address from Nevada's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from decimal import Decimal
from pathlib import Path

from ...shared.sst_state import SstState

# Nevada's rate file gives the state 0% and each county its whole rate, from 6.85% to
# 8.375%. 6.85% of every county rate is the statewide minimum (the 4.6% state rate and
# the 2.25% local school support and city-county relief taxes every county levies), so
# invoices show that as Nevada's and the rest as the county's.
SETUP = SstState("NV", "Nevada", "32", Path(__file__).resolve().parent, statewide=Decimal("0.0685"))
