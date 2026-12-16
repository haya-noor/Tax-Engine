"""Wyoming (WY): product rules and rates by address from Wyoming's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

SETUP = SstState("WY", "Wyoming", "56", Path(__file__).resolve().parent)
