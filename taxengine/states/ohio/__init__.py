"""Ohio (OH): product rules and rates by address from Ohio's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_files import SstResolver
from .counties import COUNTY_NAMES

STATE = "OH"
NAME = "Ohio"
STATE_FIPS = "39"
HERE = Path(__file__).resolve().parent
TAXABILITY_FILE = HERE / "taxability.csv"
SST_DIR = HERE / "sst-files"       # made by: python -m taxengine.shared.sst_update OH


def address_resolver(use_web_lookup=False):
    """Rates from the files in sst-files/. Ohio's own address web service needs an
    Ohio Business Gateway account, so use_web_lookup has no effect here: the
    boundary files already place street addresses in ZIPs that cross a county line."""
    return SstResolver(STATE, STATE_FIPS, SST_DIR, county_names=COUNTY_NAMES, special_label="Transit authority")


def rates_ready():
    """True once sst-files/ holds a quarter's files; until then Ohio isn't offered."""
    return any(SST_DIR.glob("Zip5_*.csv"))
