"""Rhode Island (RI): product rules, and the state rate from Rhode Island's Streamlined Sales
Tax (SST) rate file. Rhode Island has one rate everywhere and no local sales taxes. See README.md."""

from pathlib import Path

from ...shared.sst_state import SstState

SETUP = SstState("RI", "Rhode Island", "44", Path(__file__).resolve().parent, flat=True)
