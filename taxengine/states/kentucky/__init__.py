"""Kentucky (KY): product rules, and the state rate from Kentucky's Streamlined Sales Tax
(SST) rate file. Kentucky has one rate everywhere and no local sales taxes. See README.md."""

from pathlib import Path

from ...shared.sst_state import SstState

SETUP = SstState("KY", "Kentucky", "21", Path(__file__).resolve().parent, flat=True)
