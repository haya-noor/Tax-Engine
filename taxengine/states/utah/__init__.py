"""Utah (UT): product rules and rates by address from Utah's Streamlined Sales Tax (SST)
rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (49 + these numbers); others show as "City" and the number.
CITY_NAMES = {"67000": "Salt Lake City", "62470": "City of Provo", "55980": "City of Ogden"}

# Utah's ZIP-level records give the lowest rate in the ZIP, usually without the city tax
# (all of downtown Salt Lake City's 84101 without Salt Lake City's taxes), and its boundary
# file has ZIP+4 ranges but no street ranges, so a 5-digit ZIP uses the area covering most
# of it.
SETUP = SstState("UT", "Utah", "49", Path(__file__).resolve().parent, city_names=CITY_NAMES, zip_level=False)
