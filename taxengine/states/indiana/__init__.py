"""Indiana (IN): product rules, and the state rate from Indiana's Streamlined Sales Tax
(SST) rate file. Indiana has one rate everywhere and no local sales taxes. See README.md."""

from pathlib import Path

from ...shared.sst_state import SstState

SETUP = SstState("IN", "Indiana", "18", Path(__file__).resolve().parent, flat=True)
