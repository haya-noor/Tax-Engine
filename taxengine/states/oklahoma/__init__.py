"""Oklahoma (OK): product rules and rates by address from Oklahoma's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (40 + these numbers); others show as "City" and the number.
CITY_NAMES = {"55000": "City of Oklahoma City", "75000": "City of Tulsa", "52500": "City of Norman",
              "09050": "City of Broken Arrow", "23200": "City of Edmond", "41850": "City of Lawton",
              "49200": "City of Moore", "48350": "City of Midwest City", "70300": "City of Stillwater",
              "23950": "City of Enid", "50050": "City of Muskogee"}

# Oklahoma's ZIP-level records give a combined local rate without the city tax (Norman's
# 73069 record is the 0.125% county tax only), so a ZIP-only lookup uses the tax area
# covering most of the ZIP.
SETUP = SstState("OK", "Oklahoma", "40", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 zip_level=False)
