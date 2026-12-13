"""Wisconsin (WI): product rules and rates by address from Wisconsin's Streamlined Sales
Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Milwaukee (Census place 5553000) is the only city with its own sales tax (2%, from 2024).
# Wisconsin's ZIP-level records often leave out the county and Milwaukee's city tax (they
# give the lowest rate in the ZIP, e.g. 5% for all of Eau Claire's 54701), so a ZIP-only
# lookup uses the tax area that covers most of the ZIP instead (zip_level=False).
SETUP = SstState("WI", "Wisconsin", "55", Path(__file__).resolve().parent, city_names={"53000": "City of Milwaukee"},
                 zip_level=False)
