"""Missouri (MO): product rules and rates by address from the Missouri Department of
Revenue's rate and boundary files, which follow the SST layout. See README.md."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (29 + these numbers); others show as "City" and the number.
CITY_NAMES = {"38000": "City of Kansas City", "65000": "City of St. Louis", "70000": "City of Springfield",
              "15670": "City of Columbia", "35000": "City of Independence", "41348": "City of Lee's Summit",
              "54074": "City of O'Fallon", "64082": "City of St. Charles", "64550": "City of St. Joseph",
              "65126": "City of St. Peters", "06652": "City of Blue Springs", "37000": "City of Jefferson City",
              "37592": "City of Joplin"}

# Missouri's ZIP-level records give the lowest rate in the ZIP, so a ZIP-only lookup uses
# the tax area covering most of the ZIP, as in Kansas.
SETUP = SstState("MO", "Missouri", "29", Path(__file__).resolve().parent, city_names=CITY_NAMES, zip_level=False)
