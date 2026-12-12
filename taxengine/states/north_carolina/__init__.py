"""North Carolina (NC): product rules and rates by address from North Carolina's
Streamlined Sales Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# The rate file numbers each county's transit tax 99 + the county's FIPS number, and
# Mecklenburg's 1% transportation tax (from July 1, 2026) 98119.
SPECIAL_NAMES = {
    "99063": "Durham County transit",
    "99119": "Mecklenburg County transit",
    "99135": "Orange County transit",
    "99183": "Wake County transit",
    "98119": "Mecklenburg County transportation",
}

SETUP = SstState("NC", "North Carolina", "37", Path(__file__).resolve().parent, special_names=SPECIAL_NAMES)
