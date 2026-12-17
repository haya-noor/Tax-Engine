"""Kansas (KS): product rules and rates by address from Kansas's Streamlined Sales Tax (SST)
rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (20 + these numbers); others show as "City" and the number.
CITY_NAMES = {"79000": "City of Wichita", "53775": "City of Overland Park", "36000": "City of Kansas City",
              "52575": "City of Olathe", "71000": "City of Topeka", "38900": "City of Lawrence",
              "64500": "City of Shawnee", "44250": "City of Manhattan", "39350": "City of Lenexa",
              "62700": "City of Salina", "33625": "City of Hutchinson"}

# Kansas's ZIP-level records leave out the city taxes (Lawrence's 66044 record is state and
# county only), so a ZIP-only lookup uses the tax area covering most of the ZIP.
SETUP = SstState("KS", "Kansas", "20", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 zip_level=False)
