"""Nebraska (NE): product rules and rates by address from Nebraska's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (31 + these numbers); others show as "City" and the number.
CITY_NAMES = {"37000": "City of Omaha", "28000": "City of Lincoln", "03950": "City of Bellevue",
              "19595": "City of Grand Island", "25055": "City of Kearney", "17670": "City of Fremont",
              "21415": "City of Hastings", "34615": "City of Norfolk", "10110": "City of Columbus",
              "38295": "City of Papillion", "35000": "City of North Platte", "26385": "City of La Vista",
              "44245": "City of Scottsbluff", "46030": "City of South Sioux City"}

# Nebraska's ZIP-level records often name a city that is not in the ZIP at all (Lincoln's
# 68508 and Papillion's 68046 records name other towns' city codes), so a ZIP-only lookup
# uses the tax area covering most of the ZIP.
SETUP = SstState("NE", "Nebraska", "31", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 zip_level=False)
