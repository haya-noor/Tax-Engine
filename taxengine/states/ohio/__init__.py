"""Ohio (OH): product rules and rates by address from Ohio's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Ohio's file gives each transit authority's number only, e.g. "Transit authority 25000".
SETUP = SstState("OH", "Ohio", "39", Path(__file__).resolve().parent, special_label="Transit authority")
