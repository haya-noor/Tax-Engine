"""Iowa (IA): product rules and rates by address from Iowa's Streamlined Sales Tax (SST)
rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.county_names import county_names
from ...shared.sst_state import SstState

# Iowa's 1% local option sales tax is filed as a district per county, numbered 98 + the
# county's FIPS number (98153: Polk County); 98199 covers addresses the file gives no county.
LOCAL_OPTION = {f"98{fips}": f"{name} local option" for fips, name in county_names("19").items()}
LOCAL_OPTION["98199"] = "Local option"

# Iowa's ZIP-level records cover a sliver of each ZIP (Iowa City's 52240 record covers
# 0.01% of it, outside the local option tax), so a ZIP-only lookup uses the tax area
# covering most of the ZIP.
SETUP = SstState("IA", "Iowa", "19", Path(__file__).resolve().parent, special_names=LOCAL_OPTION,
                 zip_level=False)
