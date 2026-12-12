"""Georgia (GA): product rules and rates by address from Georgia's Streamlined Sales
Tax (SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# The rate file names cities by Census place code only; 04000 is Atlanta (Census 1304000),
# the only big city in the file; its 1.9% city tax is the MOST (municipal option sales tax).
SETUP = SstState("GA", "Georgia", "13", Path(__file__).resolve().parent, city_names={"04000": "City of Atlanta"})
