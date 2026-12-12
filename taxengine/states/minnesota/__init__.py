"""Minnesota (MN): product rules and rates by address from Minnesota's Streamlined Sales
Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# The rate file numbers special taxing districts only. 80008 and 80009 cover the seven-county
# Twin Cities metro area from October 1, 2023, and 80004 is Hennepin County's transportation
# tax (from October 1, 2017); the others show as "District 800xx".
SPECIAL_NAMES = {"80004": "Hennepin County transportation", "80008": "Metro area transportation",
                 "80009": "Metro area housing"}

# Cities by Census place code (27 + these numbers); others show as "City" and the number.
CITY_NAMES = {"43000": "City of Minneapolis", "58000": "City of St. Paul", "17000": "City of Duluth",
              "54880": "City of Rochester", "06616": "City of Bloomington"}

# Minnesota's ZIP-level records give the lowest rate in the ZIP, often without the city tax
# (all of Rochester's 55901 at 7.375% instead of 8.125%), and its boundary file has ZIP+4
# ranges but no street ranges, so a 5-digit ZIP uses the area covering most of it.
SETUP = SstState("MN", "Minnesota", "27", Path(__file__).resolve().parent, special_names=SPECIAL_NAMES,
                 city_names=CITY_NAMES, zip_level=False)
