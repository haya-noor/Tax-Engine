"""West Virginia (WV): product rules and rates by address from West Virginia's Streamlined
Sales Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (54 + these numbers); others show as "City" and the number.
CITY_NAMES = {"14600": "City of Charleston", "39460": "City of Huntington", "55756": "City of Morgantown",
              "86452": "City of Wheeling", "62140": "City of Parkersburg", "52060": "City of Martinsburg"}

# West Virginia's ZIP-level records leave out the 1% city taxes (all of Charleston's 25301 is in
# the city, yet its record has no city), so a ZIP-only lookup uses the tax area covering
# most of the ZIP.
SETUP = SstState("WV", "West Virginia", "54", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 zip_level=False)
