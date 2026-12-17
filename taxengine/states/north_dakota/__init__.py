"""North Dakota (ND): product rules and rates by address from North Dakota's Streamlined
Sales Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (38 + these numbers); others show as "City" and the number.
CITY_NAMES = {"25700": "City of Fargo", "07200": "City of Bismarck", "32060": "City of Grand Forks",
              "53380": "City of Minot", "84780": "City of West Fargo", "86220": "City of Williston",
              "19620": "City of Dickinson", "49900": "City of Mandan", "40580": "City of Jamestown"}

# North Dakota's ZIP-level records leave out the city taxes (Fargo's 58102 record is state and
# county only), so a ZIP-only lookup uses the tax area covering most of the ZIP.
SETUP = SstState("ND", "North Dakota", "38", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 zip_level=False)
