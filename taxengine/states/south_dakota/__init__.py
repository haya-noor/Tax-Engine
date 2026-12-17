"""South Dakota (SD): product rules and rates by address from South Dakota's Streamlined
Sales Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (46 + these numbers); others show as "City" and the number.
CITY_NAMES = {"59020": "City of Sioux Falls", "52980": "City of Rapid City", "00100": "City of Aberdeen",
              "07580": "City of Brookings", "69300": "City of Watertown", "43100": "City of Mitchell",
              "73060": "City of Yankton", "49600": "City of Pierre"}

# Indian country under the tribes' tax collection agreements (district type 49): the 4.2%
# tribal tax is collected in place of the state's 4.2%, and city taxes still apply.
TRIBES = {"11860": "Cheyenne River Sioux Tribe", "14860": "Crow Creek Sioux Tribe",
          "49700": "Oglala Sioux Tribe", "55980": "Rosebud Sioux Tribe",
          "61260": "Standing Rock Sioux Tribe"}

SETUP = SstState("SD", "South Dakota", "46", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 special_names=TRIBES, replaces_state={"49"})
