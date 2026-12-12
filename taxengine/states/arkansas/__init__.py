"""Arkansas (AR): product rules and rates by address from Arkansas's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Cities by Census place code (05 + these numbers); others show as "City" and the number.
CITY_NAMES = {"41000": "City of Little Rock", "23290": "City of Fayetteville", "35710": "City of Jonesboro"}

# Arkansas's ZIP-level records give the lowest rate in the ZIP, usually without the city tax
# (none of Little Rock's 72201 is outside the city, yet its record leaves the city out), so
# a ZIP-only lookup uses the tax area covering most of the ZIP.
SETUP = SstState("AR", "Arkansas", "05", Path(__file__).resolve().parent, city_names=CITY_NAMES, zip_level=False)
